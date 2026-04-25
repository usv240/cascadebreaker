import json
import os
import time
from datetime import datetime
from pathlib import Path

import anthropic
from dotenv import load_dotenv

from tool_schemas import TOOL_SCHEMAS
from tools import TOOL_FUNCTIONS
from scoring.cascade_burden import calculate_cbs

load_dotenv()

_PROMPTS_DIR = Path(__file__).parent / "prompts"
_LOGS_DIR = Path(__file__).parent / "logs"
_LOGS_DIR.mkdir(exist_ok=True)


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
        # Tool doesn't accept fhir_token/fhir_base (e.g. check_known_cascade_pairs)
        try:
            result = fn(**inputs)
            return json.dumps(result, default=str)
        except Exception as e:
            return json.dumps({"error": str(e)})
    except Exception as e:
        return json.dumps({"error": str(e)})


def _build_temporal_context(patient_id: str, fhir_token: str, fhir_base: str) -> str:
    """Pre-compute medication pair timeline to give Claude a head start."""
    try:
        meds = TOOL_FUNCTIONS["get_medication_timeline"](
            patient_id=patient_id, fhir_token=fhir_token, fhir_base=fhir_base
        )
        if not meds:
            return "No medications found."
        lines = [f"  {i+1}. {m['drug_name']} — started {m['start_date']} — indication: {m['indication']}"
                 for i, m in enumerate(meds)]
        pairs = []
        for i in range(len(meds) - 1):
            a, b = meds[i], meds[i + 1]
            try:
                from datetime import date
                da = date.fromisoformat(a["start_date"])
                db = date.fromisoformat(b["start_date"])
                delta = (db - da).days
                pairs.append(
                    f"  {a['drug_name']} → {b['drug_name']} "
                    f"({delta} days later, indication for {b['drug_name']}: \"{b['indication']}\")"
                )
            except Exception:
                pairs.append(f"  {a['drug_name']} → {b['drug_name']}")
        result = "Medication timeline:\n" + "\n".join(lines)
        if pairs:
            result += "\n\nConsecutive medication pairs to investigate:\n" + "\n".join(pairs)
        return result
    except Exception as e:
        return f"Could not pre-compute timeline: {e}"


TOOL_ICONS = {
    "get_medication_timeline": "💊",
    "get_clinical_notes": "📋",
    "get_problem_list": "🏥",
    "get_lab_timeline": "🧪",
    "get_encounter_history": "📅",
    "get_patient_demographics": "👤",
    "calculate_anticholinergic_burden": "⚠️",
    "check_known_cascade_pairs": "🔗",
    "get_cascade_chain_for_drug": "🔄",
}


_DETECTIVE_SECTION_ORDER = [
    "SITUATION",
    "BACKGROUND",
    "ASSESSMENT",
    "RECOMMENDATION",
    "ADVISORY",
    "SPECIALIST HANDOFF NOTE",
]


def _result_summary(tool_name: str, result_json: str) -> str:
    """Generate a human-readable one-liner from a tool result."""
    try:
        r = json.loads(result_json)
        if tool_name == "get_medication_timeline":
            return f"Found **{len(r)} medications**"
        if tool_name == "get_clinical_notes":
            return f"Found **{len(r)} clinical notes** to read"
        if tool_name == "get_problem_list":
            names = ", ".join(c.get("condition_name", "?")[:30] for c in r[:3])
            return f"Found **{len(r)} diagnoses** — {names}"
        if tool_name == "get_patient_demographics":
            return f"**{r.get('name','?')}**, {r.get('age','?')}y/o {r.get('sex','?')}"
        if tool_name == "calculate_anticholinergic_burden":
            return f"ACB score: **{r.get('total_acb',0)}** ({r.get('risk_level','')})"
        if tool_name == "check_known_cascade_pairs":
            if r.get("match_found"):
                grade = r.get("evidence_grade","?").upper()
                effect = r.get("side_effect","")[:50]
                return f"**CASCADE MATCH** ({grade} evidence) — {effect}"
            return "No known cascade pair"
        if tool_name == "get_lab_timeline":
            return f"Found **{len(r)} lab results**"
        if tool_name == "get_encounter_history":
            return f"Found **{len(r)} encounters**"
        return "Done"
    except Exception:
        return "Done"


def run_detective(
    patient_id: str,
    fhir_token: str = "",
    fhir_base: str = "",
    generate_story: bool = True,
    progress_callback=None,
) -> dict:
    """
    Run cascade detection on a patient.
    Returns dict with sbar, cbs, patient_story, tool_call_count, runtime_seconds.
    """
    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    system = _load_prompt("detective_system")
    temporal_context = _build_temporal_context(patient_id, fhir_token, fhir_base)

    messages = [
        {
            "role": "user",
            "content": (
                f"Analyze patient {patient_id} for prescribing cascades using all available tools.\n\n"
                f"Pre-computed context to investigate:\n{temporal_context}\n\n"
                "Work through each medication pair systematically. "
                "Read all clinical notes before drawing conclusions."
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
            sbar = _extract_text(response)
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
                    if progress_callback:
                        icon = TOOL_ICONS.get(block.name, "🔧")
                        summary = _result_summary(block.name, result_json)
                        label = block.name.replace("_", " ").title()
                        progress_callback(icon, label, summary)
            messages.append({"role": "assistant", "content": response.content})
            messages.append({"role": "user", "content": tool_results})
        else:
            sbar = _extract_text(response)
            break

    runtime = round(time.time() - start, 1)

    cascade_matches = _compute_cascade_confidence(patient_id, sbar, fhir_token, fhir_base)
    cbs = calculate_cbs(_build_cbs_links(cascade_matches, sbar))
    sbar = _normalize_detective_sbar(sbar)

    patient_story = None
    if generate_story:
        patient_story = _generate_patient_story(patient_id, sbar, client)

    result = {
        "patient_id": patient_id,
        "mode": "detective",
        "sbar": sbar,
        "cbs": cbs,
        "cascade_matches": cascade_matches,
        "patient_story": patient_story,
        "tool_call_count": tool_call_count,
        "runtime_seconds": runtime,
        "timestamp": datetime.now().isoformat(),
    }

    _save_log(result)
    return result


def _compute_cascade_confidence(patient_id: str, sbar: str, fhir_token: str = "", fhir_base: str = "") -> list:
    """Return per-link confidence scores for all identified cascade pairs."""
    from datetime import date as _date
    meds = TOOL_FUNCTIONS["get_medication_timeline"](patient_id=patient_id, fhir_token=fhir_token, fhir_base=fhir_base)
    sbar_lower = sbar.lower()
    matches = []
    checked = set()

    for i, med_a in enumerate(meds):
        for j in range(i + 1, len(meds)):
            med_b = meds[j]
            key = (med_a["drug_name"].lower()[:20], med_b["drug_name"].lower()[:20])
            if key in checked:
                continue
            checked.add(key)

            pair = TOOL_FUNCTIONS["check_known_cascade_pairs"](
                drug_a=med_a["drug_name"], drug_b=med_b["drug_name"]
            )
            if not pair.get("match_found"):
                continue

            grade = pair.get("evidence_grade", "low").lower()
            confidence = {"high": 85, "moderate": 65, "low": 40}.get(grade, 50)

            days_gap = None
            try:
                da = _date.fromisoformat(med_a["start_date"])
                db = _date.fromisoformat(med_b["start_date"])
                days_gap = (db - da).days
                if 14 <= days_gap <= 365:
                    confidence += 8
            except Exception:
                pass

            side_key = pair.get("side_effect", "")[:25].lower()
            if side_key and side_key[:12] in sbar_lower:
                confidence += 5

            matches.append({
                "trigger": med_a["drug_name"],
                "cascade": med_b["drug_name"],
                "side_effect": pair.get("side_effect", ""),
                "evidence_grade": grade,
                "confidence_pct": min(confidence, 98),
                "days_gap": days_gap,
                "population_risk": pair.get("population_risk", ""),
                "source": pair.get("source", ""),
                "trigger_start": med_a.get("start_date", ""),
                "cascade_start": med_b.get("start_date", ""),
            })

    return matches


def _build_cbs_links(cascade_matches: list, sbar: str) -> list:
    """
    Build CBS inputs from structured cascade matches when available.
    This avoids inflating the score from incidental symptom mentions in the prose.
    """
    links = []
    seen = set()

    for match in cascade_matches or []:
        side_effect = (match.get("side_effect") or "").strip()
        if not side_effect:
            continue
        key = side_effect.lower()
        if key in seen:
            continue
        seen.add(key)
        links.append({"side_effect": side_effect})

    return links or _infer_cascade_links_from_sbar(sbar)


def _normalize_detective_sbar(sbar: str) -> str:
    """
    Normalize section ordering and remove formatting artifacts from Detective output.
    """
    parsed = _parse_sections(sbar, _DETECTIVE_SECTION_ORDER)
    if not parsed:
        return sbar.strip()

    normalized_sections = []
    for header in _DETECTIVE_SECTION_ORDER:
        content = parsed.get(header)
        if not content:
            continue
        lines = content.splitlines()
        if header == "SPECIALIST HANDOFF NOTE":
            lines = [
                "Date: Today" if line.strip().startswith("Date:") else line
                for line in lines
            ]
        block = header + ("\n" + "\n".join(lines).strip() if any(line.strip() for line in lines) else "")
        normalized_sections.append(block.strip())

    return "\n\n".join(normalized_sections).strip()


def _parse_sections(text: str, ordered_headers: list[str]) -> dict:
    """
    Parse a markdown-ish report into named sections, ignoring leading separator noise.
    """
    header_lookup = {header.upper(): header for header in ordered_headers}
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
        matched = None
        for header_upper, original in header_lookup.items():
            if upper.startswith(header_upper):
                matched = original
                break

        if matched:
            current_key = matched
            parsed.setdefault(current_key, [])
            continue

        if current_key:
            parsed.setdefault(current_key, []).append(line)

    return {key: "\n".join(lines).strip() for key, lines in parsed.items() if lines or key in parsed}


def _infer_cascade_links_from_sbar(sbar: str) -> list:
    """Heuristically extract cascade links from SBAR text for CBS scoring."""
    links = []
    sbar_lower = sbar.lower()

    canonical_effects = {
        "peripheral edema": ["peripheral edema", "ankle swelling", "ankle edema"],
        "urinary frequency": ["urinary frequency", "urge incontinence", "incontinence"],
        "cognitive impairment": ["cognitive impairment", "confusion", "memory loss"],
        "constipation": ["constipation"],
        "nausea": ["nausea"],
        "cough": ["cough"],
        "muscle pain": ["muscle pain"],
        "depression": ["depression"],
        "gout flare": ["gout flare", "gout"],
        "hyperglycemia": ["hyperglycemia"],
    }
    for canonical, synonyms in canonical_effects.items():
        if any(effect in sbar_lower for effect in synonyms):
            links.append({"side_effect": canonical})

    if not links:
        # At minimum, if any cascade is mentioned, add a default moderate link
        if "cascade" in sbar_lower and ("→" in sbar or "chain" in sbar_lower):
            links.append({"side_effect": "default"})

    return links


def _generate_patient_story(patient_id: str, sbar: str, client) -> str:
    """Generate a plain-language Patient Story from the SBAR analysis."""
    system = _load_prompt("narrator_system")
    try:
        response = client.messages.create(
            model=os.getenv("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001"),
            max_tokens=512,
            system=system,
            messages=[
                {
                    "role": "user",
                    "content": (
                        f"Based on this CascadeBreaker analysis for patient {patient_id}, "
                        f"write the Patient Story:\n\n{sbar}"
                    ),
                }
            ],
        )
        return _extract_text(response)
    except Exception as e:
        return f"[Patient story generation failed: {e}]"


def run_validator(
    patient_id: str,
    sbar: str = "",
    fhir_token: str = "",
    fhir_base: str = "",
) -> dict:
    """
    Multi-step cascade validation.
    Step 1: Get meds, labs, notes from FHIR.
    Step 2: Identify all cascade pairs + compute confidence scores.
    Step 3: Correlate each pair with supporting lab anomalies and note mentions.
    Step 4: Pass enriched structured context to Claude for final validation.
    Returns dict with validation_report and cascade_matches.
    """
    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

    # Step 1: Gather FHIR data
    meds = TOOL_FUNCTIONS["get_medication_timeline"](patient_id=patient_id, fhir_token=fhir_token, fhir_base=fhir_base)
    labs = TOOL_FUNCTIONS["get_lab_timeline"](patient_id=patient_id, fhir_token=fhir_token, fhir_base=fhir_base)
    notes = TOOL_FUNCTIONS["get_clinical_notes"](patient_id=patient_id, fhir_token=fhir_token, fhir_base=fhir_base)

    # Step 2: Identify cascade pairs with base confidence
    cascade_matches = _compute_cascade_confidence(patient_id, sbar, fhir_token, fhir_base)

    if not cascade_matches:
        return {
            "patient_id": patient_id,
            "cascade_matches": [],
            "validation_report": "No known cascade pairs found in this patient's medication list. Manual review recommended.",
        }

    # Step 3: Enrich each match with lab and note corroboration evidence
    _SIDE_EFFECT_LAB_KEYWORDS = {
        "edema": ["creatinine", "sodium", "bnp"],
        "incontinence": ["sodium", "potassium"],
        "cognitive": ["mmse", "sodium", "creatinine"],
        "hypokalemia": ["potassium"],
        "potassium": ["potassium"],
        "cough": [],
        "hypertension": ["blood pressure"],
        "gastrointestinal": [],
        "hyperglycemia": ["glucose", "hba1c"],
    }

    enriched = []
    for m in cascade_matches:
        side_lower = m["side_effect"].lower()

        # Find abnormal labs that could corroborate this cascade
        relevant_labs = []
        for lab in labs:
            if lab.get("flag") not in ("H", "L"):
                continue
            lab_name_lower = lab.get("test_name", "").lower()
            for keyword, lab_keys in _SIDE_EFFECT_LAB_KEYWORDS.items():
                if keyword in side_lower and any(lk in lab_name_lower for lk in lab_keys):
                    relevant_labs.append(
                        f"{lab['test_name']}: {lab['value']} {lab['unit']} ({lab['flag']}) on {lab['date']}"
                    )

        # Find clinical notes that mention the side effect
        note_evidence = []
        side_key = side_lower[:18]
        for note in notes[:6]:
            note_lower = note.get("text", "").lower()
            if side_key and side_key[:10] in note_lower:
                note_evidence.append(f"Note {note['date']} by {note['author']}: mentions relevant symptom")

        enriched.append({**m, "lab_corroboration": relevant_labs, "note_evidence": note_evidence})

    # Step 4: Build structured validation context and call Claude
    context_parts = []
    for i, m in enumerate(enriched, 1):
        gap_str = f"{m['days_gap']} days" if m.get("days_gap") is not None else "unknown"
        lab_str = "\n    ".join(m["lab_corroboration"]) if m["lab_corroboration"] else "None identified"
        note_str = "\n    ".join(m["note_evidence"]) if m["note_evidence"] else "None identified"
        context_parts.append(
            f"PAIR {i}: {m['trigger']} -> {m['cascade']}\n"
            f"  Side effect: {m['side_effect']}\n"
            f"  Evidence grade: {m['evidence_grade'].upper()} | Confidence: {m['confidence_pct']}%\n"
            f"  Temporal gap (A -> B): {gap_str}\n"
            f"  Corroborating abnormal labs:\n    {lab_str}\n"
            f"  Clinical note evidence:\n    {note_str}"
        )

    system = _load_prompt("validator_system")
    sbar_excerpt = sbar[:1500] if sbar else "[No SBAR provided — validate from structured data only]"

    response = client.messages.create(
        model=os.getenv("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001"),
        max_tokens=2048,
        system=system,
        messages=[{
            "role": "user",
            "content": (
                f"Validate cascade findings for patient {patient_id}.\n\n"
                f"DETECTIVE SBAR (excerpt):\n{sbar_excerpt}\n\n"
                f"STRUCTURED CASCADE EVIDENCE ({len(enriched)} pairs):\n"
                + "\n\n".join(context_parts)
                + "\n\nFor each pair: confirm or dispute the cascade, cite the strongest evidence, "
                "name any confounders, assign confidence (0-100%), and urgency (URGENT/REVIEW/MONITOR)."
            ),
        }],
    )
    validation_report = _extract_text(response)

    result = {
        "patient_id": patient_id,
        "mode": "validator",
        "cascade_matches": enriched,
        "validation_report": validation_report,
        "timestamp": datetime.now().isoformat(),
    }
    _save_log(result)
    return result


def _save_log(result: dict):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    fname = _LOGS_DIR / f"{result['mode']}_{result['patient_id']}_{timestamp}.json"
    fname.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    # Also write as latest for quick review
    latest = _LOGS_DIR / f"latest_{result['mode']}.json"
    latest.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(f"[LOG] Saved to {fname.name}")
