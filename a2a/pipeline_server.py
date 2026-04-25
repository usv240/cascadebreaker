"""
CascadeBreaker A2A Pipeline Server
Exposes 5 A2A-compatible agents on a single FastAPI server (path-based routing):
  /detective   — cascade detection (uses run_detective)
  /validator   — validates confidence of detected cascades
  /planner     — creates deprescribing action plan
  /narrator    — generates patient story
  /pipeline    — orchestrates all 4 in sequence

Each agent follows the Google A2A protocol:
  GET  /{agent}/.well-known/agent.json  — agent card
  POST /{agent}/tasks/send              — task endpoint

Register each agent URL in Prompt Opinion:
  https://<ngrok-url>/detective
  https://<ngrok-url>/validator
  https://<ngrok-url>/planner
  https://<ngrok-url>/narrator
  https://<ngrok-url>/pipeline
"""
import sys
import os
import json
import uuid
import time
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("LOCAL_MODE", "true")

from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import anthropic

app = FastAPI(title="CascadeBreaker A2A Pipeline")

_prompts_dir = ROOT / "prompts"


def _load_prompt(name: str) -> str:
    return (_prompts_dir / f"{name}.txt").read_text(encoding="utf-8")


def _call_claude(system: str, user_message: str, max_tokens: int = 2048) -> str:
    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    response = client.messages.create(
        model=os.getenv("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001"),
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user_message}],
    )
    return "\n".join(b.text for b in response.content if hasattr(b, "text"))


def _a2a_response(task_id: str, text: str) -> dict:
    return {
        "id": task_id,
        "status": {"state": "completed"},
        "artifacts": [{"parts": [{"text": text}]}],
    }


def _extract_patient_id(message_text: str) -> str:
    import re
    m = re.search(r"patient[_\s-]?id[:\s]+([a-zA-Z0-9_-]+)", message_text, re.IGNORECASE)
    if m:
        return m.group(1)
    m = re.search(r"patient[:\s]+([a-zA-Z0-9_-]+)", message_text, re.IGNORECASE)
    if m:
        return m.group(1)
    return os.getenv("DEFAULT_PATIENT_ID", "margaret-001")


def _extract_text_from_task(body: dict) -> str:
    try:
        parts = body.get("message", {}).get("parts", [])
        return " ".join(p.get("text", "") for p in parts if "text" in p)
    except Exception:
        return ""


# ─── Agent Cards ──────────────────────────────────────────────────────────────

AGENT_CARDS = {
    "detective": {
        "name": "CascadeBreaker Detective",
        "description": (
            "Detects prescribing cascades in a patient's FHIR record. "
            "Reads medication timelines, clinical notes, and lab results to identify "
            "chains where each drug was prescribed to treat a side effect of the previous one. "
            "Returns a full SBAR clinical report with evidence grades and population risk statistics."
        ),
        "url": "{base}/detective",
        "version": "1.0.0",
        "capabilities": {"streaming": False, "stateTransitionHistory": False},
        "defaultInputModes": ["text/plain"],
        "defaultOutputModes": ["text/plain"],
    },
    "validator": {
        "name": "CascadeBreaker Validator",
        "description": (
            "Reviews and validates cascade findings from the Detective agent. "
            "Assigns confidence scores (0-100%) to each cascade link, "
            "checks for confounders, evaluates clinical note evidence quality, "
            "and assigns urgency levels (URGENT / REVIEW / MONITOR)."
        ),
        "url": "{base}/validator",
        "version": "1.0.0",
        "capabilities": {"streaming": False, "stateTransitionHistory": False},
        "defaultInputModes": ["text/plain"],
        "defaultOutputModes": ["text/plain"],
    },
    "planner": {
        "name": "CascadeBreaker Planner",
        "description": (
            "Creates a prioritized deprescribing action plan from validated cascade findings. "
            "Suggests specific safer alternatives, monitoring requirements, and expected outcomes. "
            "Frames all actions as clinician questions, never as orders."
        ),
        "url": "{base}/planner",
        "version": "1.0.0",
        "capabilities": {"streaming": False, "stateTransitionHistory": False},
        "defaultInputModes": ["text/plain"],
        "defaultOutputModes": ["text/plain"],
    },
    "narrator": {
        "name": "CascadeBreaker Narrator",
        "description": (
            "Generates a plain-language Patient Story from the cascade analysis. "
            "Translates clinical findings into language a patient and family can understand. "
            "Also generates a care team briefing for handoffs."
        ),
        "url": "{base}/narrator",
        "version": "1.0.0",
        "capabilities": {"streaming": False, "stateTransitionHistory": False},
        "defaultInputModes": ["text/plain"],
        "defaultOutputModes": ["text/plain"],
    },
    "pipeline": {
        "name": "CascadeBreaker Full Pipeline",
        "description": (
            "Runs the complete 4-agent CascadeBreaker pipeline in sequence: "
            "Detective (cascade detection) → Validator (confidence scoring) → "
            "Planner (deprescribing action plan) → Narrator (patient story). "
            "Returns a comprehensive multi-section report covering all four perspectives."
        ),
        "url": "{base}/pipeline",
        "version": "1.0.0",
        "capabilities": {"streaming": False, "stateTransitionHistory": False},
        "defaultInputModes": ["text/plain"],
        "defaultOutputModes": ["text/plain"],
    },
}


# ─── Agent card endpoints ──────────────────────────────────────────────────────

@app.get("/{agent}/.well-known/agent.json")
async def agent_card(agent: str, request: Request):
    if agent not in AGENT_CARDS:
        return JSONResponse({"error": f"Unknown agent: {agent}"}, status_code=404)
    base = str(request.base_url).rstrip("/")
    card = dict(AGENT_CARDS[agent])
    card["url"] = card["url"].format(base=base)
    return JSONResponse(card)


# ─── Detective agent ──────────────────────────────────────────────────────────

@app.post("/detective/tasks/send")
async def detective_task(request: Request):
    body = await request.json()
    task_id = body.get("id", str(uuid.uuid4()))
    text = _extract_text_from_task(body)
    patient_id = _extract_patient_id(text)

    fhir_token = request.headers.get("x-fhir-token", "") or os.getenv("FHIR_TOKEN", "")
    fhir_base = request.headers.get("x-fhir-base-url", "") or os.getenv("FHIR_BASE_URL", "")

    from cascade_agent import run_detective
    result = run_detective(patient_id, fhir_token=fhir_token, fhir_base=fhir_base, generate_story=False)
    sbar = result.get("sbar", "")
    cbs = result.get("cbs", {})

    output = (
        f"# CascadeBreaker Detective Report\n"
        f"Patient: {patient_id} | "
        f"Cascade Burden Score: {cbs.get('score','?')}/10 ({cbs.get('level','?')}) | "
        f"Tool calls: {result.get('tool_call_count','?')} | "
        f"Runtime: {result.get('runtime_seconds','?')}s\n\n"
        f"{sbar}"
    )
    return JSONResponse(_a2a_response(task_id, output))


# ─── Validator agent ──────────────────────────────────────────────────────────

@app.post("/validator/tasks/send")
async def validator_task(request: Request):
    body = await request.json()
    task_id = body.get("id", str(uuid.uuid4()))
    text = _extract_text_from_task(body)
    patient_id = _extract_patient_id(text)

    fhir_token = request.headers.get("x-fhir-token", "") or os.getenv("FHIR_TOKEN", "")
    fhir_base = request.headers.get("x-fhir-base-url", "") or os.getenv("FHIR_BASE_URL", "")

    from cascade_agent import run_validator
    result = run_validator(patient_id, sbar=text, fhir_token=fhir_token, fhir_base=fhir_base)

    matches = result.get("cascade_matches", [])
    match_summary = ""
    if matches:
        match_summary = f"\n\nValidated {len(matches)} cascade pair(s):\n" + "\n".join(
            f"  - {m['trigger']} -> {m['cascade']}: {m['confidence_pct']}% confidence ({m['evidence_grade'].upper()})"
            for m in matches
        ) + "\n\n"

    output = match_summary + result.get("validation_report", "")
    return JSONResponse(_a2a_response(task_id, output))


# ─── Planner agent ────────────────────────────────────────────────────────────

@app.post("/planner/tasks/send")
async def planner_task(request: Request):
    body = await request.json()
    task_id = body.get("id", str(uuid.uuid4()))
    text = _extract_text_from_task(body)

    system = _load_prompt("planner_system")
    output = _call_claude(system, f"Create a deprescribing action plan based on this validated cascade analysis:\n\n{text}", max_tokens=2048)
    return JSONResponse(_a2a_response(task_id, output))


# ─── Narrator agent ───────────────────────────────────────────────────────────

@app.post("/narrator/tasks/send")
async def narrator_task(request: Request):
    body = await request.json()
    task_id = body.get("id", str(uuid.uuid4()))
    text = _extract_text_from_task(body)

    system = _load_prompt("narrator_system")
    output = _call_claude(
        system,
        f"Based on this complete cascade analysis and action plan, write the Patient Story and care team briefing:\n\n{text}",
        max_tokens=1024,
    )
    return JSONResponse(_a2a_response(task_id, output))


# ─── Pipeline orchestrator (all 4 agents in sequence) ─────────────────────────

@app.post("/pipeline/tasks/send")
async def pipeline_task(request: Request):
    body = await request.json()
    task_id = body.get("id", str(uuid.uuid4()))
    text = _extract_text_from_task(body)
    patient_id = _extract_patient_id(text)

    fhir_token = request.headers.get("x-fhir-token", "") or os.getenv("FHIR_TOKEN", "")
    fhir_base = request.headers.get("x-fhir-base-url", "") or os.getenv("FHIR_BASE_URL", "")

    t_start = time.time()
    sections = []

    # Step 1: Detective
    sections.append("# Step 1/4 — Detective Agent: Cascade Detection\n")
    from cascade_agent import run_detective
    det_result = run_detective(patient_id, fhir_token=fhir_token, fhir_base=fhir_base, generate_story=False)
    sbar = det_result.get("sbar", "")
    cbs = det_result.get("cbs", {})
    sections.append(
        f"Cascade Burden Score: {cbs.get('score','?')}/10 ({cbs.get('level','?')}) | "
        f"Tool calls: {det_result.get('tool_call_count','?')}\n\n"
        f"{sbar}\n"
    )

    # Step 2: Validator (multi-step: gathers labs + notes, builds structured context)
    sections.append("\n---\n# Step 2/4 — Validator Agent: Confidence Scoring\n")
    from cascade_agent import run_validator
    val_result = run_validator(patient_id, sbar=sbar, fhir_token=fhir_token, fhir_base=fhir_base)
    val_matches = val_result.get("cascade_matches", [])
    if val_matches:
        sections.append(f"Validated {len(val_matches)} cascade pair(s):\n")
        for m in val_matches:
            sections.append(f"  - {m['trigger']} -> {m['cascade']}: {m['confidence_pct']}% confidence ({m['evidence_grade'].upper()})\n")
        sections.append("\n")
    val_output = val_result.get("validation_report", "")
    sections.append(val_output + "\n")

    # Step 3: Planner
    sections.append("\n---\n# Step 3/4 — Planner Agent: Deprescribing Action Plan\n")
    combined_so_far = sbar + "\n\n" + val_output
    plan_output = _call_claude(
        _load_prompt("planner_system"),
        f"Create a deprescribing plan based on this analysis:\n\n{combined_so_far}",
        max_tokens=2000,
    )
    sections.append(plan_output + "\n")

    # Step 4: Narrator
    sections.append("\n---\n# Step 4/4 — Narrator Agent: Patient Story\n")
    full_analysis = "\n".join(sections)
    narrator_output = _call_claude(
        _load_prompt("narrator_system"),
        f"Write the patient story:\n\n{sbar}\n\nAction plan:\n{plan_output}",
        max_tokens=800,
    )
    sections.append(narrator_output + "\n")

    runtime = round(time.time() - t_start, 1)
    sections.insert(0, f"# CascadeBreaker Full Pipeline — Patient: {patient_id} | Total runtime: {runtime}s\n\n")

    return JSONResponse(_a2a_response(task_id, "\n".join(sections)))


# ─── Health check ─────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok", "agents": list(AGENT_CARDS.keys())}


@app.get("/")
async def root():
    return {
        "service": "CascadeBreaker A2A Pipeline",
        "agents": {
            name: f"/{name}/tasks/send"
            for name in AGENT_CARDS
        },
        "register_in_prompt_opinion": [
            f"/{name}" for name in AGENT_CARDS
        ]
    }
