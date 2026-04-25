"""
CascadeBreaker What-If (Deprescribing Analysis) mode.
Given a patient + a drug to consider stopping, traces upstream and downstream cascade effects.
"""
import json
import os
import time
from datetime import datetime
from pathlib import Path

import anthropic
from dotenv import load_dotenv

from scoring.acb import calculate_acb_for_med_list
from scoring.acb import get_acb_score
from tool_schemas import TOOL_SCHEMAS
from tools import TOOL_FUNCTIONS

load_dotenv()

_PROMPTS_DIR = Path(__file__).parent / "prompts"
_LOGS_DIR = Path(__file__).parent / "logs"
_LOGS_DIR.mkdir(exist_ok=True)

_WHATIF_SECTION_ORDER = [
    "UPSTREAM QUESTION",
    "DOWNSTREAM IMPACT",
    "ANTICHOLINERGIC BURDEN CHANGE",
    "EXPECTED SYMPTOM RESOLUTION TIMELINE",
    "CAUTIONS",
    "RECOMMENDATION",
    "ADVISORY",
]


def _load_prompt(name: str) -> str:
    return (_PROMPTS_DIR / f"{name}.txt").read_text(encoding="utf-8")


def _extract_text(response) -> str:
    return "\n".join(b.text for b in response.content if hasattr(b, "text"))


def _execute_tool(name: str, inputs: dict, fhir_token: str, fhir_base: str) -> str:
    fn = TOOL_FUNCTIONS.get(name)
    if fn is None:
        return json.dumps({"error": f"Unknown tool: {name}"})
    try:
        result = fn(**inputs, fhir_token=fhir_token, fhir_base=fhir_base)
        return json.dumps(result, default=str)
    except TypeError:
        try:
            result = fn(**inputs)
            return json.dumps(result, default=str)
        except Exception as e:
            return json.dumps({"error": str(e)})
    except Exception as e:
        return json.dumps({"error": str(e)})


def _acb_level(total_acb: int) -> str:
    if total_acb >= 4:
        return "HIGH"
    if total_acb >= 3:
        return "MODERATE"
    if total_acb > 0:
        return "LOW"
    return "NONE"


def _build_grounded_context(patient_id: str, drug_to_stop: str, fhir_token: str, fhir_base: str) -> str:
    """
    Provide a small set of authoritative computed facts so the narrative stays numerically grounded.
    """
    demo = TOOL_FUNCTIONS["get_patient_demographics"](
        patient_id=patient_id, fhir_token=fhir_token, fhir_base=fhir_base
    )
    meds = TOOL_FUNCTIONS["get_medication_timeline"](
        patient_id=patient_id, fhir_token=fhir_token, fhir_base=fhir_base
    )
    acb_now = TOOL_FUNCTIONS["calculate_anticholinergic_burden"](
        patient_id=patient_id, fhir_token=fhir_token, fhir_base=fhir_base
    )
    chain = TOOL_FUNCTIONS["get_cascade_chain_for_drug"](
        patient_id=patient_id, drug_name=drug_to_stop, fhir_token=fhir_token, fhir_base=fhir_base
    )

    drug_acb = get_acb_score(drug_to_stop)
    acb_after = max(0, acb_now.get("total_acb", 0) - drug_acb)
    downstream_present = []
    for item in chain.get("as_trigger_drug", []):
        downstream_present.extend(item.get("patient_has_downstream_drug", []))
    upstream_present = []
    for item in chain.get("as_cascade_drug", []):
        upstream_present.extend(item.get("patient_has_upstream_drug", []))

    med_names = ", ".join(m.get("drug_name", "?") for m in meds) or "None"
    upstream_text = ", ".join(sorted(set(upstream_present))) or "None identified"
    downstream_text = ", ".join(sorted(set(downstream_present))) or "None identified"

    return (
        "Authoritative computed facts for this scenario. Use these exact values unless a later tool call "
        "directly contradicts them:\n"
        f"- Patient: {demo.get('name', 'Unknown')} | Age: {demo.get('age', '?')} | Sex: {demo.get('sex', '?')}\n"
        f"- Active medications: {med_names}\n"
        f"- Current ACB total: {acb_now.get('total_acb', 0)} ({acb_now.get('risk_level', _acb_level(acb_now.get('total_acb', 0)))})\n"
        f"- Selected drug ACB contribution: {drug_acb}\n"
        f"- Estimated ACB after removing {drug_to_stop}: {acb_after} ({_acb_level(acb_after)})\n"
        f"- Known upstream cascade drugs currently present for {drug_to_stop}: {upstream_text}\n"
        f"- Known downstream cascade drugs currently present for {drug_to_stop}: {downstream_text}\n"
        f"- Chain summary: {chain.get('summary', '')}"
    )


def _build_acb_snapshot(patient_id: str, drug_to_stop: str, fhir_token: str, fhir_base: str) -> dict:
    meds = TOOL_FUNCTIONS["get_medication_timeline"](
        patient_id=patient_id, fhir_token=fhir_token, fhir_base=fhir_base
    )
    current = TOOL_FUNCTIONS["calculate_anticholinergic_burden"](
        patient_id=patient_id, fhir_token=fhir_token, fhir_base=fhir_base
    )

    drug_lower = drug_to_stop.lower().strip()
    remaining_meds = [
        med for med in meds
        if drug_lower not in med.get("drug_name", "").lower()
    ]
    after = calculate_acb_for_med_list(remaining_meds)
    return {"current": current, "after": after}


def _format_acb_section(drug_to_stop: str, acb_snapshot: dict) -> str:
    current = acb_snapshot["current"]
    after = acb_snapshot["after"]

    def _lines(label: str, payload: dict) -> list[str]:
        lines = [f"{label}: {payload.get('total_acb', 0)} ({payload.get('risk_level', 'NONE')})"]
        contributors = payload.get("contributing_drugs", [])
        if contributors:
            for item in contributors:
                lines.append(f"- {item.get('drug', '?')}: ACB {item.get('acb_score', 0)}")
        else:
            lines.append("- No anticholinergic contributors identified")
        return lines

    clinical_significance = (
        f"Clinical significance: Removing {drug_to_stop} changes the verified ACB burden from "
        f"{current.get('total_acb', 0)} ({current.get('risk_level', 'NONE')}) to "
        f"{after.get('total_acb', 0)} ({after.get('risk_level', 'NONE')}). "
        "The broader clinical value may still come from downstream cascade resolution beyond this direct ACB change."
    )

    return "\n".join(
        _lines("Current ACB", current)
        + [""]
        + _lines(f"Estimated ACB after stopping {drug_to_stop}", after)
        + [""]
        + [clinical_significance]
    )


def _parse_sections(text: str, ordered_headers: list[str]) -> tuple[str, dict]:
    title = ""
    current_key = None
    parsed = {}

    for raw_line in text.splitlines():
        line = raw_line.rstrip()
        stripped = line.strip()
        if not stripped or set(stripped) <= {"-", "—"}:
            if current_key:
                parsed.setdefault(current_key, []).append("")
            continue

        upper = stripped.upper()
        if not title and upper.startswith("WHAT-IF ANALYSIS:"):
            title = stripped
            continue

        matched = None
        for header in ordered_headers:
            if upper.startswith(header):
                matched = header
                break

        if matched:
            current_key = matched
            parsed.setdefault(current_key, [])
            continue

        if current_key:
            parsed.setdefault(current_key, []).append(line)

    return title, {key: "\n".join(lines).strip() for key, lines in parsed.items()}


def _normalize_whatif_analysis(analysis: str, drug_to_stop: str, acb_snapshot: dict) -> str:
    title, parsed = _parse_sections(analysis, _WHATIF_SECTION_ORDER)
    if not parsed:
        return analysis.strip()

    parsed["ANTICHOLINERGIC BURDEN CHANGE"] = _format_acb_section(drug_to_stop, acb_snapshot)

    blocks = [title or f"WHAT-IF ANALYSIS: Stopping {drug_to_stop}"]
    for header in _WHATIF_SECTION_ORDER:
        content = parsed.get(header)
        if not content:
            continue
        if header == "RECOMMENDATION" and not content.upper().startswith("(ADVISORY"):
            blocks.append("RECOMMENDATION (ADVISORY — clinician decision required)")
        else:
            blocks.append(header)
        blocks.append(content.strip())

    return "\n\n".join(block.strip() for block in blocks if block and block.strip())


def run_whatif(
    patient_id: str,
    drug_to_stop: str,
    fhir_token: str = "",
    fhir_base: str = "",
) -> dict:
    """
    Deprescribing analysis: what happens if drug_to_stop is removed?
    Returns dict with analysis, upstream/downstream findings, ACB delta.
    """
    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    system = _load_prompt("whatif_system")

    messages = [
        {
            "role": "user",
            "content": (
                f"Patient ID: {patient_id}\n"
                f"Drug being considered for stopping: {drug_to_stop}\n\n"
                f"{_build_grounded_context(patient_id, drug_to_stop, fhir_token, fhir_base)}\n\n"
                f"Please analyze: if {drug_to_stop} were stopped for this patient, "
                f"what would happen? Which cascade links might resolve? "
                f"Which downstream drugs might become unnecessary? "
                f"What symptoms might return?"
            ),
        }
    ]

    start = time.time()
    tool_call_count = 0

    while True:
        response = client.messages.create(
            model=os.getenv("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001"),
            max_tokens=4096,
            system=system,
            tools=TOOL_SCHEMAS,
            messages=messages,
        )

        if response.stop_reason == "end_turn":
            analysis = _extract_text(response)
            break

        if response.stop_reason == "tool_use":
            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    tool_call_count += 1
                    result_json = _execute_tool(block.name, block.input, fhir_token, fhir_base)
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result_json,
                    })
            messages.append({"role": "assistant", "content": response.content})
            messages.append({"role": "user", "content": tool_results})
        else:
            analysis = _extract_text(response)
            break

    runtime = round(time.time() - start, 1)
    acb_snapshot = _build_acb_snapshot(patient_id, drug_to_stop, fhir_token, fhir_base)
    analysis = _normalize_whatif_analysis(analysis, drug_to_stop, acb_snapshot)

    result = {
        "patient_id": patient_id,
        "mode": "whatif",
        "drug_to_stop": drug_to_stop,
        "analysis": analysis,
        "acb_snapshot": acb_snapshot,
        "tool_call_count": tool_call_count,
        "runtime_seconds": runtime,
        "timestamp": datetime.now().isoformat(),
    }

    _save_log(result)
    return result


def _save_log(result: dict):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    fname = _LOGS_DIR / f"whatif_{result['patient_id']}_{timestamp}.json"
    fname.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    latest = _LOGS_DIR / "latest_whatif.json"
    latest.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(f"[LOG] Saved to {fname.name}")
