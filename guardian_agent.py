import json
import os
import time
from datetime import datetime
from pathlib import Path

import anthropic
from dotenv import load_dotenv

from tool_schemas import TOOL_SCHEMAS
from tools import TOOL_FUNCTIONS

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
        try:
            result = fn(**inputs)
            return json.dumps(result, default=str)
        except Exception as e:
            return json.dumps({"error": str(e)})
    except Exception as e:
        return json.dumps({"error": str(e)})


def run_guardian(
    patient_id: str,
    proposed_drug: str,
    indication: str,
    fhir_token: str = "",
    fhir_base: str = "",
) -> dict:
    """
    Run pre-prescription cascade check.
    Returns dict with sbar, verdict, tool_call_count, runtime_seconds.
    """
    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    system = _load_prompt("guardian_system")

    messages = [
        {
            "role": "user",
            "content": (
                f"Patient ID: {patient_id}\n"
                f"Proposed drug: {proposed_drug}\n"
                f"Proposed indication: {indication}\n\n"
                "Use the available tools to check whether this prescription would start or extend "
                "a prescribing cascade for this patient."
            ),
        }
    ]

    start = time.time()
    tool_call_count = 0

    while True:
        response = client.messages.create(
            model=os.getenv("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001"),
            max_tokens=2048,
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
            messages.append({"role": "assistant", "content": response.content})
            messages.append({"role": "user", "content": tool_results})
        else:
            sbar = _extract_text(response)
            break

    runtime = round(time.time() - start, 1)

    # Extract verdict — primary: look for explicit VERDICT: line
    verdict = "UNKNOWN"
    for line in sbar.splitlines():
        line_up = line.upper()
        if "VERDICT:" in line_up or "VERDICT" in line_up:
            if "REVIEW URGENTLY" in line_up:
                verdict = "REVIEW URGENTLY"
                break
            elif "REVIEW" in line_up:
                verdict = "REVIEW"
                break
            elif "OK" in line_up:
                verdict = "OK"
                break
    # Fallback: scan all lines for standalone verdict words if still UNKNOWN
    if verdict == "UNKNOWN":
        for line in sbar.splitlines():
            line_up = line.upper()
            if len(line.strip()) < 120:
                if "REVIEW URGENTLY" in line_up:
                    verdict = "REVIEW URGENTLY"
                    break
                elif "REVIEW" in line_up:
                    verdict = "REVIEW"
                    break
                elif line_up.strip() == "OK":
                    verdict = "OK"
                    break

    result = {
        "patient_id": patient_id,
        "mode": "guardian",
        "proposed_drug": proposed_drug,
        "indication": indication,
        "verdict": verdict,
        "sbar": sbar,
        "tool_call_count": tool_call_count,
        "runtime_seconds": runtime,
        "timestamp": datetime.now().isoformat(),
    }

    _save_log(result)
    return result


def _save_log(result: dict):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    fname = _LOGS_DIR / f"{result['mode']}_{result['patient_id']}_{timestamp}.json"
    fname.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    latest = _LOGS_DIR / f"latest_{result['mode']}.json"
    latest.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(f"[LOG] Saved to {fname.name}")
