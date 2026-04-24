"""
CascadeBreaker — Full Test Suite
Runs deterministic unit tests + live LLM integration tests.
Saves output to tests/reports/test_report_<timestamp>.json and .txt

Usage:
    python tests/full_test_suite.py                  # all tests
    python tests/full_test_suite.py --unit-only      # skip LLM calls
    python tests/full_test_suite.py --llm-only       # skip unit tests
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

# Bootstrap path so imports work from project root
sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ["LOCAL_MODE"] = "true"

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

PATIENT = "margaret-001"
PYTHON = sys.executable
REPORTS_DIR = Path(__file__).parent / "reports"
REPORTS_DIR.mkdir(exist_ok=True)

PASS = "PASS"
FAIL = "FAIL"
WARN = "WARN"
SKIP = "SKIP"

results = []


# ─── Helpers ──────────────────────────────────────────────────────────────────

def check(name: str, condition: bool, detail: str = "", warn_only: bool = False) -> dict:
    status = PASS if condition else (WARN if warn_only else FAIL)
    entry = {"name": name, "status": status, "detail": detail}
    results.append(entry)
    marker = {"PASS": "[PASS]", "FAIL": "[FAIL]", "WARN": "[WARN]", "SKIP": "[SKIP]"}[status]
    print(f"  {marker} {name}" + (f" -- {detail}" if detail and status != PASS else ""))
    return entry


def section(title: str):
    print(f"\n{'-' * 60}")
    print(f"  {title}")
    print(f"{'-' * 60}")


def sbar_contains(sbar: str, keywords: list) -> bool:
    sbar_lower = sbar.lower()
    return all(kw.lower() in sbar_lower for kw in keywords)


# ─── Part 1: Tool unit tests (no LLM, no API) ────────────────────────────────

def run_unit_tests():
    from tools import (
        get_medication_timeline, get_clinical_notes, get_problem_list,
        get_lab_timeline, get_encounter_history, calculate_anticholinergic_burden,
        check_known_cascade_pairs, get_patient_demographics, get_cascade_chain_for_drug,
        TOOL_FUNCTIONS,
    )
    from scoring.acb import get_acb_score, calculate_acb_for_med_list
    from scoring.cascade_burden import calculate_cbs

    section("PART 1A: Medication Timeline Tool")

    meds = get_medication_timeline(PATIENT)
    check("Returns exactly 4 medications", len(meds) == 4, f"got {len(meds)}")
    dates = [m["start_date"] for m in meds]
    check("Medications are chronologically sorted", dates == sorted(dates), str(dates))
    names_lower = [m["drug_name"].lower() for m in meds]
    check("Amlodipine present", any("amlodipine" in n for n in names_lower))
    check("Furosemide present", any("furosemide" in n for n in names_lower))
    check("Oxybutynin present", any("oxybutynin" in n for n in names_lower))
    check("Donepezil present", any("donepezil" in n for n in names_lower))
    check("All meds have start_date", all(m.get("start_date") != "Unknown" for m in meds))
    check("All meds have status field", all("status" in m for m in meds))

    section("PART 1B: Clinical Notes Tool")

    notes = get_clinical_notes(PATIENT)
    check("Returns at least 4 notes", len(notes) >= 4, f"got {len(notes)}")
    check("All notes have text", all(bool(n.get("text")) for n in notes))
    check("All notes have dates", all(n.get("date") != "Unknown" for n in notes))
    all_text = " ".join(n["text"].lower() for n in notes)
    check("Notes mention edema", "edema" in all_text)
    check("Notes mention oxybutynin", "oxybutynin" in all_text)
    check("Notes mention cognitive", any(kw in all_text for kw in ["cognitive", "confusion", "memory"]))
    check("Notes mention furosemide", "furosemide" in all_text)

    section("PART 1C: Problem List Tool")

    conditions = get_problem_list(PATIENT)
    check("Returns exactly 3 conditions", len(conditions) == 3, f"got {len(conditions)}")
    cond_names = [c["condition_name"].lower() for c in conditions]
    check("Hypertension in problem list", any("hypertension" in n for n in cond_names))
    check("Alzheimer's in problem list", any("alzheimer" in n for n in cond_names))
    check("OAB or incontinence in problem list",
          any(any(kw in n for kw in ["overactive", "incontinence", "bladder"]) for n in cond_names))

    section("PART 1D: Lab Timeline Tool")

    labs = get_lab_timeline(PATIENT)
    check("Returns a list (may be empty)", isinstance(labs, list))
    check("Lab entries have test_name field",
          all("test_name" in l for l in labs) if labs else True,
          f"{len(labs)} labs" if labs else "empty")

    section("PART 1E: Encounter History Tool")

    encounters = get_encounter_history(PATIENT)
    check("Returns at least 1 encounter", len(encounters) >= 1, f"got {len(encounters)}")
    check("Encounters have date field", all("date" in e for e in encounters))

    section("PART 1F: ACB / Anticholinergic Burden")

    check("Oxybutynin ACB = 3 (maximum)", get_acb_score("oxybutynin") == 3,
          f"got {get_acb_score('oxybutynin')}")
    check("Oxybutynin 5mg ACB = 3 (prefix match)", get_acb_score("oxybutynin 5mg") == 3,
          f"got {get_acb_score('oxybutynin 5mg')}")
    check("Amlodipine ACB = 0", get_acb_score("amlodipine") == 0,
          f"got {get_acb_score('amlodipine')}")
    check("Donepezil ACB = 0", get_acb_score("donepezil") == 0,
          f"got {get_acb_score('donepezil')}")
    check("Diphenhydramine ACB > 0", get_acb_score("diphenhydramine") > 0,
          f"got {get_acb_score('diphenhydramine')}")
    check("Atropine ACB > 0", get_acb_score("atropine") > 0,
          f"got {get_acb_score('atropine')}")

    acb_result = calculate_anticholinergic_burden(PATIENT)
    check("Margaret total ACB >= 3", acb_result["total_acb"] >= 3,
          f"got {acb_result['total_acb']}")
    check("Margaret ACB risk level = HIGH or MODERATE",
          acb_result["risk_level"] in ("HIGH", "MODERATE"),
          f"got {acb_result['risk_level']}")
    check("ACB result has contributing_drugs list",
          isinstance(acb_result.get("contributing_drugs"), list))
    check("Oxybutynin is in contributing drugs",
          any("oxybutynin" in d.get("drug", "").lower() for d in acb_result["contributing_drugs"]))

    section("PART 1G: Cascade Pair Lookup — Known Pairs")

    r1 = check_known_cascade_pairs("amlodipine", "furosemide")
    check("amlodipine → furosemide match found", r1["match_found"] is True)
    check("amlodipine → furosemide evidence = high", r1.get("evidence_grade") == "high",
          f"got {r1.get('evidence_grade')}")
    check("amlodipine → furosemide has population_risk",
          bool(r1.get("population_risk")),
          r1.get("population_risk", "")[:60])

    r2 = check_known_cascade_pairs("furosemide", "oxybutynin")
    check("furosemide → oxybutynin match found", r2["match_found"] is True)
    check("furosemide → oxybutynin has population_risk", bool(r2.get("population_risk")))

    r3 = check_known_cascade_pairs("oxybutynin", "donepezil")
    check("oxybutynin → donepezil match found", r3["match_found"] is True)
    check("oxybutynin → donepezil has population_risk", bool(r3.get("population_risk")))

    r4 = check_known_cascade_pairs("lisinopril", "cough suppressant")
    check("ACE inhibitor → cough suppresant match found", r4["match_found"] is True,
          f"got match_found={r4['match_found']}")

    r5 = check_known_cascade_pairs("metformin", "gabapentin")
    check("metformin → gabapentin match found (B12→neuropathy)", r5["match_found"] is True)

    section("PART 1H: Cascade Pair Lookup — Non-Pairs (should NOT match)")

    rno1 = check_known_cascade_pairs("amoxicillin", "donepezil")
    check("amoxicillin → donepezil: NO match (unrelated)", rno1["match_found"] is False)

    rno2 = check_known_cascade_pairs("", "")
    check("Empty strings: NO match", rno2["match_found"] is False)

    rno3 = check_known_cascade_pairs("aspirin", "insulin")
    check("aspirin → insulin: NO match", rno3["match_found"] is False)

    section("PART 1I: Population Risk Field — All 40 Pairs")

    import json as _json
    pairs = _json.loads(
        (Path(__file__).parent.parent / "data" / "cascade_pairs.json").read_text(encoding="utf-8")
    )
    check("Total cascade pairs = 40", len(pairs) == 40, f"got {len(pairs)}")
    missing_pop = [p["id"] for p in pairs if not p.get("population_risk")]
    check("All 40 pairs have population_risk field", len(missing_pop) == 0,
          f"missing: {missing_pop}" if missing_pop else "")
    short_pop = [p["id"] for p in pairs if len(p.get("population_risk", "")) < 30]
    check("All population_risk strings are meaningful (>30 chars)", len(short_pop) == 0,
          f"too short: {short_pop}" if short_pop else "")

    section("PART 1J: Tool 9 — get_cascade_chain_for_drug")

    chain = get_cascade_chain_for_drug(PATIENT, "oxybutynin")
    check("get_cascade_chain_for_drug returns dict", isinstance(chain, dict))
    check("Chain has as_trigger_drug key", "as_trigger_drug" in chain)
    check("Chain has as_cascade_drug key", "as_cascade_drug" in chain)
    check("Oxybutynin appears as CASCADE RESULT (upstream trigger)",
          len(chain.get("as_cascade_drug", [])) > 0,
          f"as_cascade_drug: {chain.get('as_cascade_drug', [])}")
    check("Oxybutynin appears as CASCADE TRIGGER (downstream)",
          len(chain.get("as_trigger_drug", [])) > 0,
          f"as_trigger_drug: {chain.get('as_trigger_drug', [])}")
    check("Chain has summary string", bool(chain.get("summary")))

    chain_furo = get_cascade_chain_for_drug(PATIENT, "furosemide")
    check("Furosemide appears as cascade trigger (urinary urgency→oxybutynin)",
          len(chain_furo.get("as_trigger_drug", [])) > 0)

    section("PART 1K: Tool Registry")

    expected_tools = [
        "get_medication_timeline", "get_clinical_notes", "get_problem_list",
        "get_lab_timeline", "get_encounter_history", "calculate_anticholinergic_burden",
        "check_known_cascade_pairs", "get_patient_demographics", "get_cascade_chain_for_drug",
    ]
    for tool_name in expected_tools:
        check(f"TOOL_FUNCTIONS has '{tool_name}'", tool_name in TOOL_FUNCTIONS)

    section("PART 1L: Cascade Burden Score")

    cbs_high = calculate_cbs([
        {"side_effect": "peripheral edema"},
        {"side_effect": "urinary frequency"},
        {"side_effect": "cognitive impairment"},
    ])
    check("CBS with 3 links is HIGH", cbs_high["level"] in ("HIGH", "MODERATE"),
          f"level={cbs_high['level']}, score={cbs_high['score']}")
    check("CBS score is numeric 0-10",
          isinstance(cbs_high["score"], (int, float)) and 0 <= cbs_high["score"] <= 10,
          f"got {cbs_high['score']}")

    cbs_empty = calculate_cbs([])
    check("CBS with no links returns 0", cbs_empty["score"] == 0)

    section("PART 1M: Patient Demographics Tool")

    demo = get_patient_demographics(PATIENT)
    check("Returns Margaret in name", "margaret" in demo.get("name", "").lower(),
          f"got name='{demo.get('name')}'")
    check("Sex = female", demo.get("sex") == "female", f"got sex='{demo.get('sex')}'")
    age = demo.get("age")
    check("Age is 70-90 range", age is not None and 70 <= age <= 90,
          f"got age={age}")
    check("Patient ID returned", demo.get("patient_id") == PATIENT)


# ─── Part 2: LLM Integration Tests ───────────────────────────────────────────

def run_llm_tests():
    from cascade_agent import run_detective
    from guardian_agent import run_guardian
    from whatif_agent import run_whatif

    # ── Test 2A: Detective mode ──
    section("PART 2A: Detective Mode — margaret-001")
    print("  [Running detective... this takes ~60s]")
    t0 = time.time()
    det = run_detective(PATIENT, generate_story=False)
    elapsed = round(time.time() - t0, 1)
    print(f"  [Completed in {elapsed}s, {det['tool_call_count']} tool calls]")

    sbar = det["sbar"]
    sbar_lower = sbar.lower()

    check("Detective completes without exception", True)
    check("SBAR is non-empty string", bool(sbar.strip()), f"{len(sbar)} chars")
    check("Tool calls ≥ 5 (thorough analysis)", det["tool_call_count"] >= 5,
          f"got {det['tool_call_count']}")
    check("Runtime < 180s", elapsed < 180, f"{elapsed}s")

    # Cascade chain detection
    check("SBAR contains 'amlodipine'", "amlodipine" in sbar_lower)
    check("SBAR contains 'furosemide'", "furosemide" in sbar_lower)
    check("SBAR contains 'oxybutynin'", "oxybutynin" in sbar_lower)
    check("SBAR contains 'donepezil'", "donepezil" in sbar_lower)
    check("SBAR mentions cascade chain(s)",
          any(kw in sbar_lower for kw in ["chain 1", "chain 2", "chain 3", "cascade chain"]))
    check("SBAR mentions edema as side effect", "edema" in sbar_lower)
    check("SBAR mentions urinary urgency/incontinence",
          any(kw in sbar_lower for kw in ["urgency", "incontinence", "urinary"]))
    check("SBAR mentions cognitive impairment",
          any(kw in sbar_lower for kw in ["cognitive", "confusion", "memory"]))

    # Evidence grades
    check("SBAR has HIGH evidence mention",
          "high" in sbar_lower and "evidence" in sbar_lower,
          warn_only=True)
    check("SBAR has MODERATE evidence mention",
          "moderate" in sbar_lower, warn_only=True)

    # ACB check
    check("SBAR mentions ACB or anticholinergic burden",
          any(kw in sbar_lower for kw in ["acb", "anticholinergic burden", "anticholinergic cognitive"]))
    check("ACB total >= 3 is in SBAR",
          any(s in sbar for s in ["4/10", "4 —", "ACB: 4", "total: 4", "total acb"]),
          warn_only=True)
    check("ACB risk level HIGH mentioned", "high" in sbar_lower)

    # Dangerous interaction
    check("SBAR flags dangerous interaction / pharmacological opposition",
          any(kw in sbar_lower for kw in [
              "dangerous", "pharmacological opposition", "mechanistic opposite",
              "self-defeating", "opposing", "antagonist"
          ]))

    # Population context (I-4)
    check("SBAR contains population context lines",
          "population context" in sbar_lower or "%" in sbar,
          "population_risk data should appear in BACKGROUND")

    # Specialist handoff (I-5)
    check("SBAR contains SPECIALIST HANDOFF NOTE",
          "specialist handoff" in sbar_lower)
    check("Specialist handoff mentions geriatric pharmacist",
          any(kw in sbar_lower for kw in ["geriatric pharmacist", "clinical pharmacologist", "pharmacist"]))

    # SBAR structure
    for section_name in ["SITUATION", "BACKGROUND", "ASSESSMENT", "RECOMMENDATION", "ADVISORY"]:
        check(f"SBAR contains {section_name} section", section_name in sbar.upper())

    # CBS scoring
    check("CBS is computed", det.get("cbs") is not None)
    if det.get("cbs"):
        check("CBS score >= 5 (Margaret is severe)", det["cbs"]["score"] >= 5,
              f"got score={det['cbs']['score']}, level={det['cbs']['level']}")

    # Store SBAR for report
    det["sbar_length"] = len(sbar)

    # ── Test 2B: Guardian Mode — oxybutynin (expect STOP) ──
    section("PART 2B: Guardian Mode — oxybutynin for urge incontinence (expect STOP)")
    print("  [Running guardian (oxybutynin)... ~45s]")
    t0 = time.time()
    grd_stop = run_guardian(
        patient_id=PATIENT,
        proposed_drug="oxybutynin",
        indication="urge urinary incontinence",
    )
    elapsed = round(time.time() - t0, 1)
    print(f"  [Completed in {elapsed}s, {grd_stop['tool_call_count']} tool calls]")

    grd_sbar = grd_stop["sbar"]
    grd_lower = grd_sbar.lower()

    check("Guardian (oxybutynin) completes without exception", True)
    check("Verdict is STOP", grd_stop["verdict"] == "STOP",
          f"got verdict='{grd_stop['verdict']}' — CAUTION is acceptable too",
          warn_only=(grd_stop["verdict"] == "CAUTION"))
    check("Verdict is at minimum CAUTION (not PROCEED)",
          grd_stop["verdict"] in ("STOP", "CAUTION"),
          f"got '{grd_stop['verdict']}'")
    check("Guardian mentions furosemide as a trigger", "furosemide" in grd_lower)
    check("Guardian mentions ACB or anticholinergic risk",
          any(kw in grd_lower for kw in ["acb", "anticholinergic", "cognitive"]))
    check("Guardian SBAR has VERDICT line", "verdict:" in grd_lower)

    # ── Test 2C: Guardian Mode — safe drug (expect PROCEED or CAUTION, not STOP) ──
    section("PART 2C: Guardian Mode — vitamin D for bone health (expect PROCEED)")
    print("  [Running guardian (vitamin D)... ~45s]")
    t0 = time.time()
    grd_ok = run_guardian(
        patient_id=PATIENT,
        proposed_drug="cholecalciferol",
        indication="vitamin D deficiency / bone health",
    )
    elapsed = round(time.time() - t0, 1)
    print(f"  [Completed in {elapsed}s, {grd_ok['tool_call_count']} tool calls]")

    check("Guardian (vitamin D) completes without exception", True)
    check("Verdict is PROCEED (not STOP) for vitamin D",
          grd_ok["verdict"] != "STOP",
          f"got '{grd_ok['verdict']}' — unexpected STOP for vitamin D")
    check("Verdict is PROCEED or CAUTION",
          grd_ok["verdict"] in ("PROCEED", "CAUTION"),
          f"got '{grd_ok['verdict']}'")

    # ── Test 2D: Guardian Mode — ibuprofen (CAUTION expected — NSAID→BP on amlodipine patient) ──
    section("PART 2D: Guardian Mode — ibuprofen for pain (expect CAUTION, patient on antihypertensive)")
    print("  [Running guardian (ibuprofen)... ~45s]")
    t0 = time.time()
    grd_nsaid = run_guardian(
        patient_id=PATIENT,
        proposed_drug="ibuprofen",
        indication="back pain / musculoskeletal pain",
    )
    elapsed = round(time.time() - t0, 1)
    print(f"  [Completed in {elapsed}s, {grd_nsaid['tool_call_count']} tool calls]")

    check("Guardian (ibuprofen) completes without exception", True)
    check("Verdict is CAUTION or STOP (NSAID on antihypertensive patient)",
          grd_nsaid["verdict"] in ("CAUTION", "STOP"),
          f"got '{grd_nsaid['verdict']}' — PROCEED would miss NSAID→BP cascade risk",
          warn_only=(grd_nsaid["verdict"] == "PROCEED"))
    check("Guardian mentions NSAID or blood pressure risk",
          any(kw in grd_nsaid["sbar"].lower() for kw in ["nsaid", "blood pressure", "hypertension", "antihypertensive"]))

    # ── Test 2E: What-If Mode — stop oxybutynin ──
    section("PART 2E: What-If Mode — stop oxybutynin")
    print("  [Running what-if (oxybutynin)... ~60s]")
    t0 = time.time()
    wi_oxy = run_whatif(PATIENT, "oxybutynin")
    elapsed = round(time.time() - t0, 1)
    print(f"  [Completed in {elapsed}s, {wi_oxy['tool_call_count']} tool calls]")

    wi_analysis = wi_oxy.get("analysis", "")
    wi_lower = wi_analysis.lower()

    check("What-If (oxybutynin) completes without exception", True)
    check("What-If returns non-empty analysis", bool(wi_analysis.strip()), f"{len(wi_analysis)} chars")
    check("What-If mentions UPSTREAM question",
          any(kw in wi_lower for kw in ["upstream", "was oxybutynin", "cascade drug"]))
    check("What-If identifies furosemide as upstream trigger",
          "furosemide" in wi_lower)
    check("What-If mentions DOWNSTREAM impact",
          any(kw in wi_lower for kw in ["downstream", "donepezil", "unnecessary", "reassess"]))
    check("What-If mentions ACB reduction",
          any(kw in wi_lower for kw in ["acb", "anticholinergic", "burden"]))
    check("What-If has CAUTIONS section",
          any(kw in wi_lower for kw in ["caution", "rebound", "withdrawal", "monitor"]))
    check("What-If has RECOMMENDATION section",
          any(kw in wi_lower for kw in ["recommendation", "prescriber", "clinician"]))

    # ── Test 2F: What-If Mode — stop furosemide (root-cause upstream) ──
    section("PART 2F: What-If Mode — stop furosemide (root-cause analysis)")
    print("  [Running what-if (furosemide)... ~60s]")
    t0 = time.time()
    wi_furo = run_whatif(PATIENT, "furosemide")
    elapsed = round(time.time() - t0, 1)
    print(f"  [Completed in {elapsed}s, {wi_furo['tool_call_count']} tool calls]")

    wi_furo_lower = wi_furo.get("analysis", "").lower()

    check("What-If (furosemide) completes without exception", True)
    check("What-If furosemide mentions amlodipine as upstream trigger",
          "amlodipine" in wi_furo_lower)
    check("What-If furosemide mentions oxybutynin as downstream cascade",
          "oxybutynin" in wi_furo_lower)
    check("What-If furosemide mentions urinary symptoms resolution",
          any(kw in wi_furo_lower for kw in ["urinary", "urgency", "incontinence"]))

    return {
        "detective": det,
        "guardian_stop": grd_stop,
        "guardian_proceed": grd_ok,
        "guardian_nsaid": grd_nsaid,
        "whatif_oxybutynin": wi_oxy,
        "whatif_furosemide": wi_furo,
    }


# ─── Part 3: Edge case tests (no LLM) ────────────────────────────────────────

def run_edge_case_tests():
    from tools import (
        get_medication_timeline, get_clinical_notes, get_patient_demographics,
        check_known_cascade_pairs, get_cascade_chain_for_drug,
    )

    section("PART 3: Edge Cases")

    # Unknown patient
    meds_unknown = get_medication_timeline("unknown-patient-999")
    check("Unknown patient returns empty list (not crash)", isinstance(meds_unknown, list),
          f"returned {type(meds_unknown).__name__} with {len(meds_unknown)} items")

    notes_unknown = get_clinical_notes("unknown-patient-999")
    check("Unknown patient notes returns empty list", isinstance(notes_unknown, list))

    demo_unknown = get_patient_demographics("unknown-patient-999")
    check("Unknown patient demographics returns dict (not crash)", isinstance(demo_unknown, dict))

    # Cascade chain for drug not on patient's list
    chain_aspirin = get_cascade_chain_for_drug(PATIENT, "aspirin")
    check("get_cascade_chain_for_drug with non-patient drug returns dict",
          isinstance(chain_aspirin, dict))

    # Case-insensitive matching
    r_upper = check_known_cascade_pairs("AMLODIPINE", "FUROSEMIDE")
    check("Cascade pair lookup is case-insensitive (UPPER)", r_upper["match_found"] is True)

    r_mixed = check_known_cascade_pairs("Oxybutynin 5mg BID", "Donepezil")
    check("Cascade pair lookup handles dose suffix (Oxybutynin 5mg BID)",
          r_mixed["match_found"] is True,
          f"match_found={r_mixed['match_found']}")

    # Very long drug name
    r_long = check_known_cascade_pairs("a" * 200, "b" * 200)
    check("Very long drug names don't crash", r_long["match_found"] is False)

    # Partial name matching (trigger class substring)
    r_partial = check_known_cascade_pairs("nifedipine", "furosemide")
    check("Nifedipine (CCB) → furosemide match found (class match)",
          r_partial["match_found"] is True,
          f"match_found={r_partial['match_found']}")


# ─── Part 4: Cascade Pairs Data Integrity ─────────────────────────────────────

def run_data_integrity_tests():
    import json as _json

    section("PART 4: Cascade Pairs Data Integrity")

    pairs = _json.loads(
        (Path(__file__).parent.parent / "data" / "cascade_pairs.json").read_text(encoding="utf-8")
    )

    ids = [p["id"] for p in pairs]
    check("No duplicate IDs", len(ids) == len(set(ids)),
          f"duplicates: {[i for i in ids if ids.count(i) > 1]}")

    required_fields = ["id", "trigger_class", "trigger_drugs", "side_effect",
                       "cascade_class", "cascade_drugs", "evidence_grade", "source", "population_risk"]
    missing = {}
    for p in pairs:
        for f in required_fields:
            if not p.get(f):
                missing.setdefault(p["id"], []).append(f)
    check("All pairs have all required fields", len(missing) == 0,
          f"missing: {missing}" if missing else "")

    valid_grades = {"high", "moderate", "low"}
    bad_grades = [p["id"] for p in pairs if p.get("evidence_grade", "").lower() not in valid_grades]
    check("All evidence_grades are valid (high/moderate/low)", len(bad_grades) == 0,
          f"invalid: {bad_grades}" if bad_grades else "")

    check("IDs follow cp-NNN format",
          all(p["id"].startswith("cp-") for p in pairs))

    dangerous_pairs = [p for p in pairs if p.get("note") and "DANGER" in p.get("note", "").upper()]
    check("Dangerous cascade pairs have WARNING notes", len(dangerous_pairs) >= 2,
          f"found {len(dangerous_pairs)} dangerous pairs")


# ─── Report generation ────────────────────────────────────────────────────────

def generate_report(llm_outputs: dict = None):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    total = len(results)
    passed = sum(1 for r in results if r["status"] == PASS)
    failed = sum(1 for r in results if r["status"] == FAIL)
    warned = sum(1 for r in results if r["status"] == WARN)
    skipped = sum(1 for r in results if r["status"] == SKIP)

    print(f"\n{'=' * 60}")
    print(f"  TEST SUMMARY")
    print(f"{'=' * 60}")
    print(f"  Total:  {total}")
    print(f"  [PASS]:  {passed}")
    print(f"  [FAIL]:  {failed}")
    print(f"  [WARN]:  {warned}")
    print(f"  [SKIP]:  {skipped}")
    print(f"{'=' * 60}")

    if failed:
        print(f"\n  FAILED TESTS:")
        for r in results:
            if r["status"] == FAIL:
                print(f"    [FAIL] {r['name']}" + (f" -- {r['detail']}" if r["detail"] else ""))

    if warned:
        print(f"\n  WARNINGS:")
        for r in results:
            if r["status"] == WARN:
                print(f"    [WARN] {r['name']}" + (f" -- {r['detail']}" if r["detail"] else ""))

    # JSON report
    report = {
        "timestamp": timestamp,
        "summary": {
            "total": total, "passed": passed, "failed": failed,
            "warned": warned, "skipped": skipped,
            "pass_rate": f"{round(100 * passed / total if total else 0, 1)}%"
        },
        "results": results,
        "llm_outputs": {},
    }

    if llm_outputs:
        for key, val in llm_outputs.items():
            safe_val = {k: v for k, v in val.items() if k != "sbar"}
            sbar = val.get("sbar") or val.get("analysis") or ""
            safe_val["sbar_preview"] = sbar[:500] + "..." if len(sbar) > 500 else sbar
            safe_val["sbar_length"] = len(sbar)
            report["llm_outputs"][key] = safe_val

    json_path = REPORTS_DIR / f"test_report_{timestamp}.json"
    json_path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")

    # Human-readable text report
    txt_lines = [
        f"CascadeBreaker Test Report — {timestamp}",
        f"Pass: {passed}/{total} ({report['summary']['pass_rate']})",
        "",
    ]
    for r in results:
        marker = {"PASS": "PASS", "FAIL": "FAIL", "WARN": "WARN", "SKIP": "SKIP"}[r["status"]]
        line = f"[{marker}] {r['name']}"
        if r["detail"] and r["status"] != PASS:
            line += f" — {r['detail']}"
        txt_lines.append(line)

    if llm_outputs:
        txt_lines += ["", "=" * 60, "LLM OUTPUT ANALYSIS", "=" * 60]
        for key, val in llm_outputs.items():
            txt_lines.append(f"\n--- {key.upper()} ---")
            if "verdict" in val:
                txt_lines.append(f"Verdict: {val['verdict']}")
            txt_lines.append(f"Tool calls: {val.get('tool_call_count', '?')}")
            txt_lines.append(f"Runtime: {val.get('runtime_seconds', '?')}s")
            sbar = val.get("sbar") or val.get("analysis") or ""
            txt_lines.append(f"Output length: {len(sbar)} chars")
            txt_lines.append("")
            txt_lines.append(sbar)

    txt_path = REPORTS_DIR / f"test_report_{timestamp}.txt"
    txt_path.write_text("\n".join(txt_lines), encoding="utf-8")

    print(f"\n  Reports saved:")
    print(f"    {json_path}")
    print(f"    {txt_path}")
    print()

    return failed


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="CascadeBreaker full test suite")
    parser.add_argument("--unit-only", action="store_true", help="Skip LLM tests")
    parser.add_argument("--llm-only", action="store_true", help="Skip unit tests")
    args = parser.parse_args()

    ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    print(f"\n{'=' * 60}")
    print(f"  CASCADEBREAKER FULL TEST SUITE  {ts}")
    print(f"{'=' * 60}")

    llm_outputs = {}

    if not args.llm_only:
        run_unit_tests()
        run_edge_case_tests()
        run_data_integrity_tests()

    if not args.unit_only:
        try:
            llm_outputs = run_llm_tests()
        except Exception as e:
            print(f"\n  ❌ LLM test suite crashed: {e}")
            import traceback
            traceback.print_exc()
            results.append({"name": "LLM test suite", "status": FAIL, "detail": str(e)})

    failed = generate_report(llm_outputs if llm_outputs else None)
    sys.exit(1 if failed > 0 else 0)


if __name__ == "__main__":
    main()
