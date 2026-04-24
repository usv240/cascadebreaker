"""
Cascade Burden Score (CBS): measures the cumulative harm of detected cascade chains.

Each cascade link is scored by:
  severity (1-3): how serious the downstream drug's side effects are
  reversibility (1-3): how easy it is to unwind once started

CBS = sum(severity * reversibility) across all links, capped at 10.
"""

SIDE_EFFECT_SEVERITY = {
    "peripheral edema": 1,
    "ankle swelling": 1,
    "dry mouth": 1,
    "constipation": 1,
    "urinary frequency": 2,
    "urge incontinence": 2,
    "nausea": 1,
    "heartburn": 1,
    "cough": 1,
    "muscle pain": 2,
    "myalgia": 2,
    "gout flare": 2,
    "hypertension elevation": 2,
    "depression": 2,
    "sexual dysfunction": 1,
    "cognitive impairment": 3,
    "confusion": 3,
    "memory loss": 3,
    "drug-induced parkinsonism": 3,
    "falls": 3,
    "fracture": 3,
    "hospitalization": 3,
    "c. difficile infection": 3,
    "tendinopathy": 2,
    "weight gain": 2,
    "hyperglycemia": 2,
    "default": 2,
}

REVERSIBILITY = {
    # 1 = resolves quickly on drug removal
    # 2 = takes weeks/requires taper
    # 3 = may be permanent or very hard to unwind
    "peripheral edema": 1,
    "ankle swelling": 1,
    "dry mouth": 1,
    "constipation": 1,
    "urinary frequency": 1,
    "urge incontinence": 1,
    "nausea": 1,
    "cough": 1,
    "heartburn": 1,
    "hypertension elevation": 2,
    "muscle pain": 2,
    "gout flare": 2,
    "depression": 2,
    "sexual dysfunction": 2,
    "weight gain": 2,
    "hyperglycemia": 2,
    "cognitive impairment": 2,
    "confusion": 2,
    "memory loss": 2,
    "drug-induced parkinsonism": 2,
    "falls": 3,
    "fracture": 3,
    "c. difficile infection": 2,
    "tendinopathy": 2,
    "default": 2,
}


def get_severity(side_effect_text: str) -> int:
    text = (side_effect_text or "").lower()
    for key, val in SIDE_EFFECT_SEVERITY.items():
        if key in text:
            return val
    return SIDE_EFFECT_SEVERITY["default"]


def get_reversibility(side_effect_text: str) -> int:
    text = (side_effect_text or "").lower()
    for key, val in REVERSIBILITY.items():
        if key in text:
            return val
    return REVERSIBILITY["default"]


def calculate_cbs(cascade_links: list) -> dict:
    """
    cascade_links: list of dicts with 'side_effect' key
    Returns CBS score (0-10), risk level, and breakdown.
    """
    if not cascade_links:
        return {"score": 0, "level": "NONE", "breakdown": []}

    breakdown = []
    raw = 0
    for link in cascade_links:
        side_effect = link.get("side_effect", "")
        severity = link.get("severity") or get_severity(side_effect)
        reversibility = link.get("reversibility") or get_reversibility(side_effect)
        link_score = severity * reversibility
        raw += link_score
        breakdown.append({
            "side_effect": side_effect,
            "severity": severity,
            "reversibility": reversibility,
            "link_score": link_score,
        })

    score = min(raw, 10)
    if score <= 2:
        level = "LOW"
    elif score <= 5:
        level = "MODERATE"
    else:
        level = "HIGH"

    return {
        "score": score,
        "raw_score": raw,
        "level": level,
        "breakdown": breakdown,
    }
