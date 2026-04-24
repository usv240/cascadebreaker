"""
CascadeBreaker MCP Server.
Exposes 9 FHIR tools to Prompt Opinion (or any MCP client).
FHIR credentials come from SHARP headers (X-FHIR-Token) when called from Prompt Opinion,
or from environment variables for local testing.
"""
import contextvars
import os
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from tools import (
    get_medication_timeline,
    get_clinical_notes,
    get_problem_list,
    get_lab_timeline,
    get_encounter_history,
    calculate_anticholinergic_burden,
    check_known_cascade_pairs,
    get_patient_demographics,
    get_cascade_chain_for_drug,
)

load_dotenv()

mcp = FastMCP(
    "CascadeBreaker",
    instructions=(
        "CascadeBreaker is a clinical AI that detects prescribing cascades — chains of drugs where "
        "each new medication was prescribed to treat a side effect of the previous one. "
        "It uses live FHIR patient data to reason across medication timelines, clinical notes, "
        "lab results, and diagnoses.\n\n"
        "DEMO PATIENT: Patient ID 'margaret-001' — Margaret Thompson, 79F, on 4 medications "
        "(amlodipine → furosemide → oxybutynin → donepezil). A 3-link prescribing cascade "
        "that ended in a potential misdiagnosis of early Alzheimer's disease.\n\n"
        "TRY THESE EXAMPLE PROMPTS:\n"
        "1. Cascade Detective: 'Analyze patient margaret-001 for prescribing cascades. "
        "Look for any chains where one drug's side effect led to the next drug being prescribed.'\n"
        "2. Guardian Mode: 'I am considering prescribing oxybutynin for urinary urgency to "
        "patient margaret-001. Is this safe? Could this be a prescribing cascade?'\n"
        "3. What-If Deprescribing: 'What would happen if we stopped oxybutynin for patient "
        "margaret-001? Trace the upstream and downstream cascade effects.'\n"
        "4. ACB Check: 'Calculate the anticholinergic burden for patient margaret-001 and "
        "flag any cognitive risk.'\n"
        "5. Specific Pair Check: 'Does amlodipine cause furosemide to be prescribed? "
        "Check whether this is a known prescribing cascade pair.'\n\n"
        "MODES:\n"
        "- Detective: full cascade analysis of existing medications\n"
        "- Guardian: pre-prescription safety check for a proposed new drug\n"
        "- What-If: deprescribing analysis — what becomes unnecessary if a drug is stopped?\n"
        "- ACB: anticholinergic cognitive burden scoring (critical for adults 65+)"
    ),
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)

# Declare PromptOpinion FHIR extension so the platform injects FHIR context headers
# Key: ai.promptopinion/fhir-context under capabilities.extensions (not experimental)
_orig_init_options = mcp._mcp_server.create_initialization_options
def _init_options_with_fhir(*args, **kwargs):
    opts = _orig_init_options(*args, **kwargs)
    opts.capabilities.extensions = {
        "ai.promptopinion/fhir-context": {
            "scopes": [
                {"name": "patient/Patient.rs", "required": True},
                {"name": "patient/MedicationRequest.rs", "required": True},
                {"name": "patient/Condition.rs"},
                {"name": "patient/Observation.rs"},
                {"name": "patient/DocumentReference.rs"},
                {"name": "patient/Encounter.rs"},
            ]
        }
    }
    return opts
mcp._mcp_server.create_initialization_options = _init_options_with_fhir

# Context vars for SHARP header injection (set by middleware)
_fhir_token_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("fhir_token", default="")
_fhir_base_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("fhir_base", default="")


def _token() -> str:
    return _fhir_token_ctx.get() or os.getenv("FHIR_TOKEN", "")


def _base() -> str:
    return _fhir_base_ctx.get() or os.getenv("FHIR_BASE_URL", "")


# ─── Tool registrations ────────────────────────────────────────────────────

@mcp.tool()
def tool_get_medication_timeline(patient_id: str) -> list:
    """Get all medications for a patient sorted chronologically with start dates and indications."""
    return get_medication_timeline(patient_id, fhir_token=_token(), fhir_base=_base())


@mcp.tool()
def tool_get_clinical_notes(patient_id: str) -> list:
    """Get all clinical notes (nursing + physician) for a patient sorted by date. Read the note text carefully — it contains the clinical observations needed for cascade detection."""
    return get_clinical_notes(patient_id, fhir_token=_token(), fhir_base=_base())


@mcp.tool()
def tool_get_problem_list(patient_id: str) -> list:
    """Get all diagnoses and conditions for a patient with onset dates."""
    return get_problem_list(patient_id, fhir_token=_token(), fhir_base=_base())


@mcp.tool()
def tool_get_lab_timeline(patient_id: str) -> list:
    """Get recent lab results for a patient. Useful for detecting biochemical cascade effects."""
    return get_lab_timeline(patient_id, fhir_token=_token(), fhir_base=_base())


@mcp.tool()
def tool_get_encounter_history(patient_id: str) -> list:
    """Get recent encounter/visit history for a patient."""
    return get_encounter_history(patient_id, fhir_token=_token(), fhir_base=_base())


@mcp.tool()
def tool_calculate_anticholinergic_burden(patient_id: str) -> dict:
    """Calculate the Anticholinergic Cognitive Burden (ACB) score. ACB >= 3 is HIGH RISK for cognitive impairment in adults 65+."""
    return calculate_anticholinergic_burden(patient_id, fhir_token=_token(), fhir_base=_base())


@mcp.tool()
def tool_check_known_cascade_pairs(drug_a: str, drug_b: str) -> dict:
    """Check whether two drugs form a known prescribing cascade pair from published literature. drug_a = trigger drug, drug_b = cascade drug."""
    return check_known_cascade_pairs(drug_a, drug_b)


@mcp.tool()
def tool_get_patient_demographics(patient_id: str) -> dict:
    """Get patient demographics: name, age, sex, date of birth."""
    return get_patient_demographics(patient_id, fhir_token=_token(), fhir_base=_base())


@mcp.tool()
def tool_get_cascade_chain_for_drug(patient_id: str, drug_name: str) -> dict:
    """For a given drug, find all known cascade pairs where it appears as trigger or cascade result — relative to the patient's current medication list. Use this for deprescribing (what-if) analysis."""
    return get_cascade_chain_for_drug(patient_id, drug_name, fhir_token=_token(), fhir_base=_base())


# ─── SHARP header middleware ───────────────────────────────────────────────

def create_app_with_sharp_middleware():
    """
    Wraps the FastMCP ASGI app with middleware that reads SHARP headers
    (X-FHIR-Token, X-FHIR-Base-URL) from Prompt Opinion and injects them
    into context vars so tool functions can use them.
    """
    from starlette.middleware.base import BaseHTTPMiddleware

    class SHARPMiddleware(BaseHTTPMiddleware):
        async def dispatch(self, request, call_next):
            token = (
                request.headers.get("x-fhir-token")
                or request.headers.get("X-FHIR-Token")
                or ""
            )
            base = (
                request.headers.get("x-fhir-base-url")
                or request.headers.get("X-FHIR-Base-URL")
                or ""
            )
            _fhir_token_ctx.set(token)
            _fhir_base_ctx.set(base)
            response = await call_next(request)
            # Bypass ngrok browser warning interstitial for programmatic clients
            response.headers["ngrok-skip-browser-warning"] = "true"
            return response

    app = mcp.streamable_http_app()
    app.add_middleware(SHARPMiddleware)
    return app


if __name__ == "__main__":
    import uvicorn
    app = create_app_with_sharp_middleware()
    port = int(os.getenv("MCP_PORT", "8000"))
    print(f"CascadeBreaker MCP Server starting on http://0.0.0.0:{port}/mcp")
    print("Register in Prompt Opinion: <ngrok-url>/mcp (Streamable HTTP)")
    uvicorn.run(app, host="0.0.0.0", port=port, forwarded_allow_ips="*")
