"""
All 9 CascadeBreaker tool functions.
Shared between mcp_server.py (FastMCP registration) and cascade_agent.py (direct calls).
"""
import json
from pathlib import Path
from fhir.client import get_fhir_client, extract_note_text
from scoring.acb import calculate_acb_for_med_list

_CASCADE_PAIRS_PATH = Path(__file__).parent / "data" / "cascade_pairs.json"
_cascade_pairs = None


def _load_cascade_pairs():
    global _cascade_pairs
    if _cascade_pairs is None:
        _cascade_pairs = json.loads(_CASCADE_PAIRS_PATH.read_text(encoding="utf-8"))
    return _cascade_pairs


# ─────────────────────────────────────────────
# Tool 1
# ─────────────────────────────────────────────

def get_medication_timeline(patient_id: str, fhir_token: str = "", fhir_base: str = "") -> list:
    """Get all medications for a patient sorted chronologically with start dates and indications."""
    client = get_fhir_client(fhir_token, fhir_base)
    resources = client.get_resources(
        "MedicationRequest",
        {"subject": f"Patient/{patient_id}", "_sort": "authoredon"},
    )
    meds = []
    for r in resources:
        med_concept = r.get("medicationCodeableConcept") or {}
        codings = med_concept.get("coding") or [{}]
        drug_name = med_concept.get("text") or codings[0].get("display", "Unknown drug")
        reason_codes = r.get("reasonCode") or [{}]
        indication = reason_codes[0].get("text", "Not specified")
        meds.append({
            "drug_name": drug_name,
            "start_date": r.get("authoredOn", "Unknown"),
            "indication": indication,
            "status": r.get("status", "unknown"),
            "resource_id": r.get("id", ""),
        })
    meds.sort(key=lambda x: x["start_date"])
    return meds


# ─────────────────────────────────────────────
# Tool 2
# ─────────────────────────────────────────────

def get_clinical_notes(patient_id: str, fhir_token: str = "", fhir_base: str = "") -> list:
    """Get all clinical notes (nursing and physician) for a patient, sorted by date."""
    client = get_fhir_client(fhir_token, fhir_base)
    resources = client.get_resources(
        "DocumentReference",
        {"subject": f"Patient/{patient_id}", "_sort": "-date", "_count": "50"},
    )
    notes = []
    for r in resources:
        text = extract_note_text(r)
        if not text:
            continue
        author_list = r.get("author") or [{}]
        note_type = (r.get("type") or {}).get("text", "Clinical Note")
        notes.append({
            "date": (r.get("date") or "Unknown")[:10],
            "type": note_type,
            "author": author_list[0].get("display", "Unknown"),
            "text": text,
        })
    notes.sort(key=lambda x: x["date"], reverse=True)
    return notes


# ─────────────────────────────────────────────
# Tool 3
# ─────────────────────────────────────────────

def get_problem_list(patient_id: str, fhir_token: str = "", fhir_base: str = "") -> list:
    """Get all diagnoses / problem list items for a patient with onset dates."""
    client = get_fhir_client(fhir_token, fhir_base)
    resources = client.get_resources(
        "Condition",
        {"subject": f"Patient/{patient_id}", "_sort": "onset-date"},
    )
    conditions = []
    for r in resources:
        code_obj = r.get("code") or {}
        codings = code_obj.get("coding") or [{}]
        condition_name = code_obj.get("text") or codings[0].get("display", "Unknown condition")
        icd_code = codings[0].get("code", "") if codings else ""
        onset = r.get("onsetDateTime") or (r.get("onsetPeriod") or {}).get("start", "Unknown")
        status_obj = r.get("clinicalStatus") or {}
        status_codings = status_obj.get("coding") or [{}]
        status = status_codings[0].get("code", "unknown")
        conditions.append({
            "condition_name": condition_name,
            "icd_code": icd_code,
            "onset_date": onset[:10] if onset and onset != "Unknown" else "Unknown",
            "status": status,
        })
    return conditions


# ─────────────────────────────────────────────
# Tool 4
# ─────────────────────────────────────────────

def get_lab_timeline(patient_id: str, fhir_token: str = "", fhir_base: str = "") -> list:
    """Get recent lab results for a patient."""
    client = get_fhir_client(fhir_token, fhir_base)
    resources = client.get_resources(
        "Observation",
        {"subject": f"Patient/{patient_id}", "category": "laboratory", "_sort": "-date", "_count": "30"},
    )
    labs = []
    for r in resources:
        code_obj = r.get("code") or {}
        test_name = (code_obj.get("coding") or [{}])[0].get("display") or code_obj.get("text", "Unknown test")
        value_qty = r.get("valueQuantity") or {}
        value = value_qty.get("value")
        unit = value_qty.get("unit", "")
        interp = (r.get("interpretation") or [{}])[0]
        interp_codings = interp.get("coding") or [{}]
        flag = interp_codings[0].get("code", "")
        effective = r.get("effectiveDateTime") or r.get("effectivePeriod", {}).get("start", "Unknown")
        labs.append({
            "test_name": test_name,
            "value": value,
            "unit": unit,
            "date": effective[:10] if effective and effective != "Unknown" else "Unknown",
            "flag": flag,
        })
    return labs


# ─────────────────────────────────────────────
# Tool 5
# ─────────────────────────────────────────────

def get_encounter_history(patient_id: str, fhir_token: str = "", fhir_base: str = "") -> list:
    """Get recent encounter history for a patient."""
    client = get_fhir_client(fhir_token, fhir_base)
    resources = client.get_resources(
        "Encounter",
        {"subject": f"Patient/{patient_id}", "_sort": "-date", "_count": "20"},
    )
    encounters = []
    for r in resources:
        type_list = r.get("type") or [{}]
        enc_type = type_list[0].get("text", "Encounter")
        period = r.get("period") or {}
        date = period.get("start", "Unknown")
        reason_list = r.get("reasonCode") or [{}]
        reason = reason_list[0].get("text", "")
        encounters.append({
            "date": date[:10] if date and date != "Unknown" else "Unknown",
            "type": enc_type,
            "reason": reason,
            "status": r.get("status", "unknown"),
        })
    return encounters


# ─────────────────────────────────────────────
# Tool 6
# ─────────────────────────────────────────────

def calculate_anticholinergic_burden(patient_id: str, fhir_token: str = "", fhir_base: str = "") -> dict:
    """Calculate the Anticholinergic Cognitive Burden (ACB) score for a patient's current medications."""
    meds = get_medication_timeline(patient_id, fhir_token, fhir_base)
    active_meds = [m for m in meds if m.get("status") in ("active", "unknown")]
    return calculate_acb_for_med_list(active_meds)


# ─────────────────────────────────────────────
# Tool 7
# ─────────────────────────────────────────────

def check_known_cascade_pairs(drug_a: str, drug_b: str) -> dict:
    """
    Check whether two drugs form a known prescribing cascade pair.
    drug_a is the suspected trigger drug; drug_b is the suspected cascade drug.
    """
    pairs = _load_cascade_pairs()
    a_lower = drug_a.lower().strip()
    b_lower = drug_b.lower().strip()

    for pair in pairs:
        trigger_drugs = [d.lower() for d in pair.get("trigger_drugs", [])]
        trigger_class = pair.get("trigger_class", "").lower()
        cascade_drugs = [d.lower() for d in pair.get("cascade_drugs", [])]
        cascade_class = pair.get("cascade_class", "").lower()

        a_match = (a_lower in trigger_drugs or any(t in a_lower for t in trigger_drugs)
                   or trigger_class in a_lower or (len(a_lower) >= 3 and a_lower in trigger_class))
        b_match = (b_lower in cascade_drugs or any(c in b_lower for c in cascade_drugs)
                   or cascade_class in b_lower or (len(b_lower) >= 3 and b_lower in cascade_class))

        if a_match and b_match:
            return {
                "match_found": True,
                "trigger_drug": drug_a,
                "cascade_drug": drug_b,
                "side_effect": pair.get("side_effect", ""),
                "evidence_grade": pair.get("evidence_grade", ""),
                "source": pair.get("source", ""),
                "note": pair.get("note", ""),
                "population_risk": pair.get("population_risk", ""),
            }

    return {
        "match_found": False,
        "trigger_drug": drug_a,
        "cascade_drug": drug_b,
        "note": "No documented cascade pair found in database. Does not rule out a novel cascade — use pharmacological reasoning.",
    }


# ─────────────────────────────────────────────
# Tool 8
# ─────────────────────────────────────────────

def get_patient_demographics(patient_id: str, fhir_token: str = "", fhir_base: str = "") -> dict:
    """Get patient demographics including name, age, sex, and date of birth."""
    from datetime import date
    client = get_fhir_client(fhir_token, fhir_base)
    patient = client.get_resource("Patient", patient_id)
    if not patient:
        resources = client.get_resources("Patient", {"_id": patient_id})
        patient = resources[0] if resources else {}

    names = patient.get("name") or [{}]
    name_obj = names[0]
    full_name = name_obj.get("text") or (
        " ".join(name_obj.get("given", [])) + " " + name_obj.get("family", "")
    ).strip()

    dob_str = patient.get("birthDate", "")
    age = None
    if dob_str:
        try:
            dob = date.fromisoformat(dob_str)
            today = date.today()
            age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
        except ValueError:
            pass

    return {
        "patient_id": patient_id,
        "name": full_name or "Unknown",
        "date_of_birth": dob_str,
        "age": age,
        "sex": patient.get("gender", "unknown"),
    }


# ─────────────────────────────────────────────
# Tool 9 — Deprescribing: list cascade-related drugs
# ─────────────────────────────────────────────

def get_cascade_chain_for_drug(patient_id: str, drug_name: str, fhir_token: str = "", fhir_base: str = "") -> dict:
    """
    Given a drug name, returns all known cascade pairs where this drug appears
    (as trigger or as cascade drug) relative to the patient's current medication list.
    Useful for What-If deprescribing analysis.
    """
    meds = get_medication_timeline(patient_id, fhir_token=fhir_token, fhir_base=fhir_base)
    med_names = [m.get("drug_name", "").lower() for m in meds]
    pairs = _load_cascade_pairs()
    drug_lower = drug_name.lower()

    as_trigger = []
    as_cascade = []

    for pair in pairs:
        t_drugs = [d.lower() for d in pair.get("trigger_drugs", [])]
        t_class = pair.get("trigger_class", "").lower()
        c_drugs = [d.lower() for d in pair.get("cascade_drugs", [])]
        c_class = pair.get("cascade_class", "").lower()

        is_trigger = drug_lower in t_drugs or drug_lower in t_class
        is_cascade = drug_lower in c_drugs or drug_lower in c_class

        if is_trigger:
            # Check if any cascade drug is in patient's med list
            downstream = [m for m in med_names if any(cd in m or m in cd for cd in c_drugs)]
            as_trigger.append({
                "side_effect": pair["side_effect"],
                "cascade_class": pair["cascade_class"],
                "evidence_grade": pair["evidence_grade"],
                "patient_has_downstream_drug": downstream,
                "note": pair.get("note", ""),
            })
        if is_cascade:
            # Check if trigger drug is in patient's med list
            upstream = [m for m in med_names if any(td in m or m in td for td in t_drugs)]
            as_cascade.append({
                "upstream_trigger_class": pair["trigger_class"],
                "side_effect_it_treated": pair["side_effect"],
                "evidence_grade": pair["evidence_grade"],
                "patient_has_upstream_drug": upstream,
            })

    return {
        "drug": drug_name,
        "patient_id": patient_id,
        "as_trigger_drug": as_trigger,
        "as_cascade_drug": as_cascade,
        "summary": (
            f"{drug_name} appears as a CASCADE TRIGGER in {len(as_trigger)} known pair(s) "
            f"and as a CASCADE RESULT in {len(as_cascade)} known pair(s) relative to this patient."
        ),
    }


# ─────────────────────────────────────────────
# Tool registry (used by cascade_agent dispatcher)
# ─────────────────────────────────────────────

TOOL_FUNCTIONS = {
    "get_medication_timeline": get_medication_timeline,
    "get_clinical_notes": get_clinical_notes,
    "get_problem_list": get_problem_list,
    "get_lab_timeline": get_lab_timeline,
    "get_encounter_history": get_encounter_history,
    "calculate_anticholinergic_burden": calculate_anticholinergic_burden,
    "check_known_cascade_pairs": check_known_cascade_pairs,
    "get_patient_demographics": get_patient_demographics,
    "get_cascade_chain_for_drug": get_cascade_chain_for_drug,
}
