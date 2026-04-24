"""Unit tests for all 8 tool functions using local demo data."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ["LOCAL_MODE"] = "true"

from tools import (
    get_medication_timeline,
    get_clinical_notes,
    get_problem_list,
    get_lab_timeline,
    get_encounter_history,
    calculate_anticholinergic_burden,
    check_known_cascade_pairs,
    get_patient_demographics,
)

PATIENT = "margaret-001"


def test_medication_timeline_returns_four_drugs():
    meds = get_medication_timeline(PATIENT)
    assert len(meds) == 4, f"Expected 4 medications, got {len(meds)}"


def test_medication_timeline_chronological_order():
    meds = get_medication_timeline(PATIENT)
    dates = [m["start_date"] for m in meds]
    assert dates == sorted(dates), f"Not in order: {dates}"


def test_medication_timeline_contains_amlodipine():
    meds = get_medication_timeline(PATIENT)
    names = [m["drug_name"].lower() for m in meds]
    assert any("amlodipine" in n for n in names), f"amlodipine not found in {names}"


def test_medication_timeline_contains_oxybutynin():
    meds = get_medication_timeline(PATIENT)
    names = [m["drug_name"].lower() for m in meds]
    assert any("oxybutynin" in n for n in names), f"oxybutynin not found in {names}"


def test_clinical_notes_returns_four_notes():
    notes = get_clinical_notes(PATIENT)
    assert len(notes) == 4, f"Expected 4 notes, got {len(notes)}"


def test_clinical_notes_have_text():
    notes = get_clinical_notes(PATIENT)
    for note in notes:
        assert note.get("text"), f"Note on {note.get('date')} has no text"


def test_clinical_notes_mention_edema():
    notes = get_clinical_notes(PATIENT)
    all_text = " ".join(n["text"].lower() for n in notes)
    assert "edema" in all_text, "Expected 'edema' in clinical notes"


def test_clinical_notes_mention_oxybutynin():
    notes = get_clinical_notes(PATIENT)
    all_text = " ".join(n["text"].lower() for n in notes)
    assert "oxybutynin" in all_text, "Expected 'oxybutynin' in clinical notes"


def test_problem_list_returns_three_conditions():
    conditions = get_problem_list(PATIENT)
    assert len(conditions) == 3, f"Expected 3 conditions, got {len(conditions)}"


def test_problem_list_contains_alzheimers():
    conditions = get_problem_list(PATIENT)
    names = [c["condition_name"].lower() for c in conditions]
    assert any("alzheimer" in n for n in names), f"Alzheimer's not found in {names}"


def test_acb_oxybutynin_scores_3():
    from scoring.acb import get_acb_score
    assert get_acb_score("oxybutynin") == 3


def test_acb_amlodipine_scores_0():
    from scoring.acb import get_acb_score
    assert get_acb_score("amlodipine") == 0


def test_acb_margaret_is_high_risk():
    result = calculate_anticholinergic_burden(PATIENT)
    assert result["total_acb"] >= 3, f"Expected ACB >= 3, got {result['total_acb']}"
    assert result["risk_level"] in ("MODERATE", "HIGH"), f"Expected high risk, got {result['risk_level']}"


def test_cascade_pair_amlodipine_furosemide_found():
    result = check_known_cascade_pairs("amlodipine", "furosemide")
    assert result["match_found"] is True, "Expected amlodipine→furosemide pair to be found"
    assert result["evidence_grade"] == "high"


def test_cascade_pair_oxybutynin_donepezil_found():
    result = check_known_cascade_pairs("oxybutynin", "donepezil")
    assert result["match_found"] is True, "Expected oxybutynin→donepezil pair to be found"


def test_cascade_pair_unrelated_drugs_not_found():
    result = check_known_cascade_pairs("amoxicillin", "donepezil")
    assert result["match_found"] is False, "amoxicillin→donepezil should not be a cascade pair"


def test_patient_demographics_returns_margaret():
    demo = get_patient_demographics(PATIENT)
    assert "margaret" in demo.get("name", "").lower(), f"Expected Margaret, got {demo}"
    assert demo.get("sex") == "female"


def test_patient_demographics_age_reasonable():
    demo = get_patient_demographics(PATIENT)
    age = demo.get("age")
    assert age is not None and 70 <= age <= 90, f"Expected age 70-90, got {age}"


def test_lab_timeline_no_crash():
    labs = get_lab_timeline(PATIENT)
    assert isinstance(labs, list)


def test_encounter_history_returns_encounters():
    encounters = get_encounter_history(PATIENT)
    assert len(encounters) >= 1, "Expected at least 1 encounter"


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
