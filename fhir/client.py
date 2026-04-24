import os
import json
import base64
import requests
from pathlib import Path

LOCAL_DATA_DIR = Path(__file__).parent.parent / "data" / "demo_patient"
PATIENTS_DIR = Path(__file__).parent.parent / "data" / "patients"


class FHIRClient:
    """FHIR R4 client. Uses local demo data when no token/base_url provided."""

    def __init__(self, base_url: str = "", token: str = ""):
        self.base_url = base_url.rstrip("/") if base_url else ""
        self.token = token
        self.local_mode = not token or not base_url
        self._cache: dict[str, list] = {}
        if self.local_mode:
            self._load_local_data()

    def _load_patient_dir(self, patient_dir: Path, patient_id: str, notes_subdir: str = "notes"):
        """Load all FHIR resources from a patient directory into the cache."""
        for fname in ["medications.json", "conditions.json", "patient.json", "encounters.json", "labs.json"]:
            path = patient_dir / fname
            if path.exists():
                data = json.loads(path.read_text(encoding="utf-8"))
                resources = data if isinstance(data, list) else [data]
                for r in resources:
                    rt = r.get("resourceType", "")
                    if rt not in self._cache:
                        self._cache[rt] = []
                    self._cache[rt].append(r)

        notes_dir = patient_dir / notes_subdir
        if notes_dir.exists():
            self._cache.setdefault("DocumentReference", [])
            for note_file in sorted(notes_dir.glob("*.txt")):
                meta_file = note_file.with_suffix(".json")
                text = note_file.read_text(encoding="utf-8")
                if meta_file.exists():
                    meta = json.loads(meta_file.read_text(encoding="utf-8"))
                else:
                    meta = {"date": "2023-01-01", "type": "Clinical Note", "author": "Unknown"}
                self._cache["DocumentReference"].append({
                    "resourceType": "DocumentReference",
                    "id": note_file.stem,
                    "subject": {"reference": f"Patient/{patient_id}"},
                    "date": meta.get("date", "2023-01-01"),
                    "type": {"text": meta.get("type", "Clinical Note")},
                    "author": [{"display": meta.get("author", "Unknown")}],
                    "content": [{"attachment": {"contentType": "text/plain", "_text": text}}]
                })

    def _load_local_data(self):
        # Legacy margaret-001 from demo_patient/
        self._load_patient_dir(LOCAL_DATA_DIR, "margaret-001", "margaret_notes")
        # Multi-patient support: data/patients/{patient-id}/
        if PATIENTS_DIR.exists():
            for patient_dir in sorted(PATIENTS_DIR.iterdir()):
                if patient_dir.is_dir():
                    self._load_patient_dir(patient_dir, patient_dir.name, "notes")

    def get_resources(self, resource_type: str, params: dict) -> list:
        if self.local_mode:
            resources = list(self._cache.get(resource_type, []))
            subject_param = params.get("subject", "")
            if subject_param:
                patient_id = subject_param.split("/")[-1]
                resources = [
                    r for r in resources
                    if r.get("subject", {}).get("reference", "").endswith(patient_id)
                    or r.get("resourceType") == "Patient"
                ]
            return resources

        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/fhir+json",
        }
        url = f"{self.base_url}/{resource_type}"
        all_resources = []
        while url:
            try:
                r = requests.get(url, headers=headers, params=params, timeout=20)
                if r.status_code != 200:
                    print(f"[FHIR] {resource_type} returned {r.status_code}")
                    return all_resources
                bundle = r.json()
                for entry in bundle.get("entry", []):
                    all_resources.append(entry.get("resource", {}))
                url = next(
                    (lnk["url"] for lnk in bundle.get("link", []) if lnk.get("relation") == "next"),
                    None,
                )
                params = {}
            except Exception as e:
                print(f"[FHIR] Error fetching {resource_type}: {e}")
                return all_resources
        return all_resources

    def get_resource(self, resource_type: str, resource_id: str) -> dict:
        if self.local_mode:
            for r in self._cache.get(resource_type, []):
                if r.get("id") == resource_id:
                    return r
            return {}

        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/fhir+json",
        }
        try:
            r = requests.get(
                f"{self.base_url}/{resource_type}/{resource_id}",
                headers=headers,
                timeout=20,
            )
            return r.json() if r.status_code == 200 else {}
        except Exception as e:
            print(f"[FHIR] Error fetching {resource_type}/{resource_id}: {e}")
            return {}


def get_fhir_client(token: str = None, base_url: str = None) -> FHIRClient:
    token = token or os.getenv("FHIR_TOKEN", "")
    base_url = base_url or os.getenv("FHIR_BASE_URL", "")
    if os.getenv("LOCAL_MODE", "true").lower() == "true":
        return FHIRClient()
    return FHIRClient(base_url=base_url, token=token)


def extract_note_text(doc_ref: dict) -> str:
    """Extract plain text from a DocumentReference resource."""
    for content_item in doc_ref.get("content", []):
        attachment = content_item.get("attachment", {})
        # Our local mode stores text directly
        if "_text" in attachment:
            return attachment["_text"]
        # FHIR standard: base64-encoded data
        if "data" in attachment:
            try:
                return base64.b64decode(attachment["data"]).decode("utf-8")
            except Exception:
                pass
        # URL reference (would need another request)
        if "url" in attachment:
            return f"[Note at URL: {attachment['url']}]"
    return ""
