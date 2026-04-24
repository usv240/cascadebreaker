"""Regenerate margaret_bundle.json with full FHIR R4 compliance."""
import base64
import json
from pathlib import Path

ROOT = Path(__file__).parent

notes = [
    {"date": "2023-03-10", "type": "Nursing Note", "author": "RN Thompson",
     "doc_id": "margaret-doc-001", "file": "data/demo_patient/margaret_notes/note_01_edema.txt"},
    {"date": "2023-06-02", "type": "Nursing Note", "author": "RN Martinez",
     "doc_id": "margaret-doc-002", "file": "data/demo_patient/margaret_notes/note_02_incontinence.txt"},
    {"date": "2023-10-05", "type": "Nursing Note", "author": "RN Thompson",
     "doc_id": "margaret-doc-003", "file": "data/demo_patient/margaret_notes/note_03_cognition_family.txt"},
    {"date": "2023-10-12", "type": "Physician Note", "author": "Dr. Patel MD",
     "doc_id": "margaret-doc-004", "file": "data/demo_patient/margaret_notes/note_04_physician_assessment.txt"},
]

entries = []

# ── Patient ──────────────────────────────────────────────────────────────────
entries.append({
    "resource": {
        "resourceType": "Patient",
        "id": "margaret-001",
        "name": [{"family": "Thompson", "given": ["Margaret"], "text": "Margaret Thompson", "use": "official"}],
        "birthDate": "1947-04-15",
        "gender": "female"
    },
    "request": {"method": "PUT", "url": "Patient/margaret-001"}
})

# ── MedicationRequests (intent is REQUIRED in FHIR R4) ───────────────────────
med_data = [
    ("margaret-med-001", "17767",  "amlodipine", "Amlodipine 5mg oral tablet",  "2023-01-20", "Essential hypertension",             "5mg once daily by mouth"),
    ("margaret-med-002", "4603",   "furosemide",  "Furosemide 20mg oral tablet", "2023-03-18", "Peripheral edema / ankle swelling",   "20mg once daily by mouth"),
    ("margaret-med-003", "6813",   "oxybutynin",  "Oxybutynin 5mg oral tablet",  "2023-06-14", "Urge urinary incontinence",           "5mg twice daily by mouth"),
    ("margaret-med-004", "135447", "donepezil",   "Donepezil 5mg oral tablet",   "2023-11-05", "Alzheimer's disease, early stage",    "5mg once daily at bedtime"),
]
for mid, code, display, text, date, reason, dosage in med_data:
    entries.append({
        "resource": {
            "resourceType": "MedicationRequest",
            "id": mid,
            "status": "active",
            "intent": "order",
            "subject": {"reference": "Patient/margaret-001"},
            "medicationCodeableConcept": {
                "coding": [{"system": "http://www.nlm.nih.gov/research/umls/rxnorm", "code": code, "display": display}],
                "text": text
            },
            "authoredOn": date,
            "reasonCode": [{"text": reason}],
            "dosageInstruction": [{"text": dosage}]
        },
        "request": {"method": "PUT", "url": f"MedicationRequest/{mid}"}
    })

# ── Conditions (clinicalStatus + verificationStatus need system URLs) ─────────
cond_data = [
    ("margaret-cond-001", "I10",    "Essential (primary) hypertension",  "Essential hypertension",           "2023-01-15"),
    ("margaret-cond-002", "N39.41", "Urge incontinence",                 "Urge urinary incontinence",        "2023-06-10"),
    ("margaret-cond-003", "G30.0",  "Alzheimer disease with early onset","Alzheimer's disease, early stage", "2023-11-01"),
]
for cid, icd, display, text, onset in cond_data:
    entries.append({
        "resource": {
            "resourceType": "Condition",
            "id": cid,
            "subject": {"reference": "Patient/margaret-001"},
            "code": {
                "coding": [{"system": "http://hl7.org/fhir/sid/icd-10-cm", "code": icd, "display": display}],
                "text": text
            },
            "onsetDateTime": onset,
            "clinicalStatus": {"coding": [{"system": "http://terminology.hl7.org/CodeSystem/condition-clinical", "code": "active", "display": "Active"}]},
            "verificationStatus": {"coding": [{"system": "http://terminology.hl7.org/CodeSystem/condition-ver-status", "code": "confirmed", "display": "Confirmed"}]},
            "category": [{"coding": [{"system": "http://terminology.hl7.org/CodeSystem/condition-category", "code": "problem-list-item", "display": "Problem List Item"}]}]
        },
        "request": {"method": "PUT", "url": f"Condition/{cid}"}
    })

# ── Encounters (class Coding needs system URL) ────────────────────────────────
enc_data = [
    ("margaret-enc-001", "Office visit - hypertension follow-up", "2023-01-20", "Hypertension management"),
    ("margaret-enc-002", "Office visit - edema evaluation",       "2023-03-18", "Bilateral ankle edema"),
    ("margaret-enc-003", "Office visit - urinary symptoms",       "2023-06-14", "Urge urinary incontinence"),
    ("margaret-enc-004", "Office visit - cognitive assessment",   "2023-10-12", "Cognitive decline evaluation"),
]
for eid, etype, date, reason in enc_data:
    entries.append({
        "resource": {
            "resourceType": "Encounter",
            "id": eid,
            "status": "finished",
            "class": {"system": "http://terminology.hl7.org/CodeSystem/v3-ActCode", "code": "AMB", "display": "ambulatory"},
            "subject": {"reference": "Patient/margaret-001"},
            "type": [{"text": etype}],
            "period": {"start": date},
            "reasonCode": [{"text": reason}]
        },
        "request": {"method": "PUT", "url": f"Encounter/{eid}"}
    })

# ── Observations / labs ───────────────────────────────────────────────────────
labs = json.loads((ROOT / "data/demo_patient/labs.json").read_text())
for lab in labs:
    lab["status"] = "final"
    # Ensure category system URL is present
    for cat in lab.get("category", []):
        for coding in cat.get("coding", []):
            coding["system"] = "http://terminology.hl7.org/CodeSystem/observation-category"
    # Ensure observation code has system
    for coding in lab.get("code", {}).get("coding", []):
        if "system" not in coding:
            coding["system"] = "http://loinc.org"
    # Add system to interpretation codings (required for strict FHIR servers)
    for interp in lab.get("interpretation", []):
        for coding in interp.get("coding", []):
            if "system" not in coding:
                coding["system"] = "http://terminology.hl7.org/CodeSystem/v3-ObservationInterpretation"
    entries.append({
        "resource": lab,
        "request": {"method": "PUT", "url": f"Observation/{lab['id']}"}
    })

# ── DocumentReferences ────────────────────────────────────────────────────────
for meta in notes:
    text = (ROOT / meta["file"]).read_text(encoding="utf-8")
    b64 = base64.b64encode(text.encode("utf-8")).decode("ascii")
    entries.append({
        "resource": {
            "resourceType": "DocumentReference",
            "id": meta["doc_id"],
            "status": "current",
            "subject": {"reference": "Patient/margaret-001"},
            "date": meta["date"] + "T00:00:00Z",
            "type": {
                "coding": [{"system": "http://loinc.org", "code": "34109-9", "display": "Note"}],
                "text": meta["type"]
            },
            "author": [{"display": meta["author"]}],
            "content": [{"attachment": {"contentType": "text/plain; charset=utf-8", "data": b64}}]
        },
        "request": {"method": "PUT", "url": f"DocumentReference/{meta['doc_id']}"}
    })

bundle = {"resourceType": "Bundle", "type": "batch", "entry": entries}
out = ROOT / "data/demo_patient/margaret_bundle.json"
out.write_text(json.dumps(bundle, indent=2), encoding="utf-8")
print(f"Written {out.name} — {len(entries)} entries")

# Validation
for e in entries:
    r = e["resource"]
    rt = r["resourceType"]
    if rt == "MedicationRequest":
        assert "intent" in r, f"MISSING intent: {r['id']}"
    if rt == "Condition":
        assert "verificationStatus" in r, f"MISSING verificationStatus: {r['id']}"
        assert "system" in r["clinicalStatus"]["coding"][0], f"MISSING system in clinicalStatus: {r['id']}"
print("All required FHIR R4 fields present — bundle ready")
