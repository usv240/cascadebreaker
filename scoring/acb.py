import json
from pathlib import Path

_ACB_PATH = Path(__file__).parent.parent / "data" / "acb_scores.json"
_acb_data = None


def _load_acb():
    global _acb_data
    if _acb_data is None:
        raw = json.loads(_ACB_PATH.read_text(encoding="utf-8"))
        _acb_data = raw["scores"]
    return _acb_data


def get_acb_score(drug_name: str) -> int:
    scores = _load_acb()
    name = drug_name.lower().strip()
    if name in scores:
        return scores[name]
    # Try matching by prefix (e.g. "oxybutynin 5mg" → "oxybutynin")
    for key in scores:
        if name.startswith(key) or key in name:
            return scores[key]
    return 0


def calculate_acb_for_med_list(medications: list) -> dict:
    """
    medications: list of dicts with 'drug_name' key (from get_medication_timeline)
    Returns total ACB score, risk level, and per-drug breakdown.
    """
    scores = _load_acb()
    contributing = []
    total = 0
    for med in medications:
        name = med.get("drug_name", "").lower().strip()
        score = get_acb_score(name)
        if score > 0:
            contributing.append({"drug": med.get("drug_name"), "acb_score": score})
            total += score

    if total == 0:
        risk_level = "NONE"
    elif total <= 2:
        risk_level = "LOW"
    elif total == 3:
        risk_level = "MODERATE"
    else:
        risk_level = "HIGH"

    return {
        "total_acb": total,
        "risk_level": risk_level,
        "interpretation": (
            "Clinically significant anticholinergic burden — high risk of cognitive impairment in adults 65+"
            if total >= 3 else
            "Anticholinergic burden present but below high-risk threshold"
            if total > 0 else
            "No significant anticholinergic burden detected"
        ),
        "contributing_drugs": contributing,
    }
