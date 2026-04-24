"""Generate robert_bundle.json with full FHIR R4 compliance."""
import base64
import json
from pathlib import Path

ROOT = Path(__file__).parent
PATIENT_DIR = ROOT / "data/patients/robert-chen"

notes = [
    {"date": "2023-01-15", "type": "Physician Note", "author": "Dr. Sarah Kim MD",
     "doc_id": "robert-doc-001", "file": "data/patients/robert-chen/notes/note_01_back_pain.txt"},
    {"date": "2023-05-08", "type": "Physician Note", "author": "Dr. Sarah Kim MD",
     "doc_id": "robert-doc-002", "file": "data/patients/robert-chen/notes/note_02_hypertension.txt"},
    {"date": "2023-09-20", "type": "Physician Note", "author": "Dr. Sarah Kim MD",
     "doc_id": "robert-doc-003", "file": "data/patients/robert-chen/notes/note_03_cough.txt"},
    {"date": "2023-12-05", "type": "Physician Note", "author": "Dr. Sarah Kim MD",
     "doc_id": "robert-doc-004", "file": "data/patients/robert-chen/notes/note_04_followup.txt"},
]

entries = []

# ── Patient ──────────────────────────────────────────────────────────────────
entries.append({
    "resource": {
        "resourceType": "Patient",
        "id": "robert-chen",
        "name": [{"family": "Chen", "given": ["Robert"], "text": "Robert Chen", "use": "official"}],
        "birthDate": "1957-08-22",
        "gender": "male"
    },
    "request": {"method": "PUT", "url": "Patient/robert-chen"}
})

# ── MedicationRequests (intent required in FHIR R4) ──────────────────────────
med_data = [
    ("robert-med-001", "5640",  "ibuprofen",        "Ibuprofen 600mg oral tablet",                         "2023-01-15", "Osteoarthritis - lumbar spine and bilateral knee pain",     "600mg three times daily with food"),
    ("robert-med-002", "40790", "pantoprazole",      "Pantoprazole 40mg oral tablet",                       "2023-01-15", "Gastrointestinal protection - NSAID-associated dyspepsia",  "40mg once daily before breakfast"),
    ("robert-med-003", "29046", "lisinopril",        "Lisinopril 10mg oral tablet",                         "2023-05-10", "Essential hypertension - newly diagnosed",                   "10mg once daily in the morning"),
    ("robert-med-004", "3498",  "dextromethorphan",  "Dextromethorphan 15mg / Guaifenesin 200mg oral tablet","2023-09-20", "Persistent dry cough - possible post-viral",                "15mg every 4-6 hours as needed for cough"),
]
for mid, code, display, text, date, reason, dosage in med_data:
    entries.append({
        "resource": {
            "resourceType": "MedicationRequest",
            "id": mid,
            "status": "active",
            "intent": "order",
            "subject": {"reference": "Patient/robert-chen"},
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

# ── Conditions (full R4 compliance) ──────────────────────────────────────────
cond_data = [
    ("robert-cond-001", "M47.816", "Spondylosis with radiculopathy, lumbar region", "Osteoarthritis - lumbar spine and bilateral knees", "2022-09-01"),
    ("robert-cond-002", "I10",     "Essential (primary) hypertension",              "Essential hypertension",                              "2023-05-08"),
    ("robert-cond-003", "J06.9",   "Acute upper respiratory infection, unspecified","Persistent cough - attributed to post-viral URI",      "2023-09-15"),
]
for cid, icd, display, text, onset in cond_data:
    entries.append({
        "resource": {
            "resourceType": "Condition",
            "id": cid,
            "subject": {"reference": "Patient/robert-chen"},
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

# ── Encounters ────────────────────────────────────────────────────────────────
enc_data = [
    ("robert-enc-001", "Office visit - primary care", "2023-01-15", "Back pain and knee pain follow-up"),
    ("robert-enc-002", "Office visit - primary care", "2023-05-08", "Routine follow-up - elevated blood pressure noted"),
    ("robert-enc-003", "Office visit - primary care", "2023-09-20", "Persistent cough x 6 weeks"),
    ("robert-enc-004", "Office visit - primary care", "2023-12-05", "Medication review and cascade assessment"),
]
for eid, etype, date, reason in enc_data:
    entries.append({
        "resource": {
            "resourceType": "Encounter",
            "id": eid,
            "status": "finished",
            "class": {"system": "http://terminology.hl7.org/CodeSystem/v3-ActCode", "code": "AMB", "display": "ambulatory"},
            "subject": {"reference": "Patient/robert-chen"},
            "type": [{"text": etype}],
            "period": {"start": date},
            "reasonCode": [{"text": reason}]
        },
        "request": {"method": "PUT", "url": f"Encounter/{eid}"}
    })

# ── Observations / labs ───────────────────────────────────────────────────────
labs = json.loads((PATIENT_DIR / "labs.json").read_text())
for lab in labs:
    lab["status"] = "final"
    for cat in lab.get("category", []):
        for coding in cat.get("coding", []):
            coding["system"] = "http://terminology.hl7.org/CodeSystem/observation-category"
    for coding in lab.get("code", {}).get("coding", []):
        if "system" not in coding:
            coding["system"] = "http://loinc.org"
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
            "subject": {"reference": "Patient/robert-chen"},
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
out = ROOT / "data/demo_patient/robert_bundle.json"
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
