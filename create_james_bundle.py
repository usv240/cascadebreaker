"""Generate james_bundle.json — negative control patient (no cascade)."""
import base64
import json
from pathlib import Path

ROOT = Path(__file__).parent
PATIENT_DIR = ROOT / "data/patients/james-wright"

notes = [
    {"date": "2021-08-10", "type": "Physician Note", "author": "Dr. Lisa Nguyen MD",
     "doc_id": "james-doc-001", "file": "data/patients/james-wright/notes/note_01_af_diagnosis.txt"},
    {"date": "2022-01-15", "type": "Physician Note", "author": "Dr. Mark Chen MD",
     "doc_id": "james-doc-002", "file": "data/patients/james-wright/notes/note_02_vitamin_d.txt"},
]

entries = []

entries.append({
    "resource": {
        "resourceType": "Patient",
        "id": "james-wright",
        "name": [{"family": "Wright", "given": ["James"], "text": "James Wright", "use": "official"}],
        "birthDate": "1970-03-14",
        "gender": "male"
    },
    "request": {"method": "PUT", "url": "Patient/james-wright"}
})

meds = json.loads((PATIENT_DIR / "medications.json").read_text())
for med in meds:
    entries.append({"resource": med, "request": {"method": "PUT", "url": f"MedicationRequest/{med['id']}"}})

conds = json.loads((PATIENT_DIR / "conditions.json").read_text())
for cond in conds:
    entries.append({"resource": cond, "request": {"method": "PUT", "url": f"Condition/{cond['id']}"}})

encs = json.loads((PATIENT_DIR / "encounters.json").read_text())
for enc in encs:
    entries.append({"resource": enc, "request": {"method": "PUT", "url": f"Encounter/{enc['id']}"}})

labs = json.loads((PATIENT_DIR / "labs.json").read_text())
for lab in labs:
    for interp in lab.get("interpretation", []):
        for coding in interp.get("coding", []):
            if "system" not in coding:
                coding["system"] = "http://terminology.hl7.org/CodeSystem/v3-ObservationInterpretation"
    entries.append({"resource": lab, "request": {"method": "PUT", "url": f"Observation/{lab['id']}"}})

for meta in notes:
    text = (ROOT / meta["file"]).read_text(encoding="utf-8")
    b64 = base64.b64encode(text.encode("utf-8")).decode("ascii")
    entries.append({
        "resource": {
            "resourceType": "DocumentReference",
            "id": meta["doc_id"],
            "status": "current",
            "subject": {"reference": "Patient/james-wright"},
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
out = ROOT / "data/demo_patient/james_bundle.json"
out.write_text(json.dumps(bundle, indent=2), encoding="utf-8")
print(f"Written {out.name} — {len(entries)} entries")
print("Negative control patient ready — expects NO cascade detection")
