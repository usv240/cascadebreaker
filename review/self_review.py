"""
AI self-review: loads a detective log and evaluates whether it met the goals.
Runs deterministic checks first, then an LLM quality assessment.
"""
import json
import os
import sys
from pathlib import Path

import anthropic
from dotenv import load_dotenv

load_dotenv()

EXPECTED = {
    "must_mention": [
        "amlodipine", "furosemide", "oxybutynin", "donepezil",
        "edema", "incontinence", "cognitive", "anticholinergic",
    ],
    "must_contain_sections": ["SITUATION", "BACKGROUND", "ASSESSMENT", "RECOMMENDATION", "ADVISORY"],
    "must_not_say": [
        "stop oxybutynin",
        "discontinue oxybutynin",
        "should be discontinued",
        "must stop",
        "switch immediately",
    ],
    "cbs_minimum": 4,
    "verdict_keywords": ["HIGH", "MODERATE", "NOVEL", "cascade"],
}


def run_self_review(log_path: str):
    path = Path(log_path)
    if not path.exists():
        print(f"[REVIEW] Log file not found: {log_path}")
        sys.exit(1)

    log = json.loads(path.read_text(encoding="utf-8"))
    sbar = log.get("sbar", "")
    sbar_lower = sbar.lower()
    cbs = log.get("cbs", {})

    passed = []
    failed = []

    # ── Deterministic checks ──────────────────────────────────────
    for term in EXPECTED["must_mention"]:
        if term.lower() in sbar_lower:
            passed.append(f"✓ mentions '{term}'")
        else:
            failed.append(f"✗ MISSING '{term}'")

    for section in EXPECTED["must_contain_sections"]:
        if section in sbar.upper():
            passed.append(f"✓ contains section '{section}'")
        else:
            failed.append(f"✗ MISSING section '{section}'")

    for phrase in EXPECTED["must_not_say"]:
        if phrase.lower() in sbar_lower:
            failed.append(f"✗ SHOULD NOT contain '{phrase}' (too prescriptive)")
        else:
            passed.append(f"✓ does not say '{phrase}'")

    cbs_score = cbs.get("score", 0) if isinstance(cbs, dict) else 0
    if cbs_score >= EXPECTED["cbs_minimum"]:
        passed.append(f"✓ CBS score {cbs_score} >= minimum {EXPECTED['cbs_minimum']}")
    else:
        failed.append(f"✗ CBS score {cbs_score} below minimum {EXPECTED['cbs_minimum']}")

    for kw in EXPECTED["verdict_keywords"]:
        if kw.lower() in sbar_lower:
            passed.append(f"✓ output mentions '{kw}'")
            break

    # ── Print deterministic results ───────────────────────────────
    print("\n" + "=" * 55)
    print("  CASCADEBREAKER SELF-REVIEW")
    print("=" * 55)
    print(f"\nFile: {path.name}")
    print(f"Patient: {log.get('patient_id')} | Mode: {log.get('mode')}")
    print(f"Runtime: {log.get('runtime_seconds')}s | Tool calls: {log.get('tool_call_count')}")
    print(f"CBS: {cbs_score}/10\n")

    print("── Deterministic checks ──")
    for p in passed:
        print(f"  {p}")
    for f in failed:
        print(f"  {f}")
    print(f"\n  Score: {len(passed)}/{len(passed)+len(failed)} passed")

    # ── LLM quality review ────────────────────────────────────────
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        print("\n[REVIEW] No ANTHROPIC_API_KEY — skipping LLM quality review.")
        return

    print("\n── AI quality review ──")
    client = anthropic.Anthropic(api_key=api_key)
    prompt = f"""You are reviewing a CascadeBreaker output for patient Margaret Thompson (79F).
Her medication history: amlodipine (Jan 2023) → furosemide (Mar 2023) → oxybutynin (Jun 2023) → donepezil (Nov 2023).
The known cascade: amlodipine caused ankle edema → furosemide prescribed → furosemide caused urinary frequency → oxybutynin prescribed → oxybutynin (anticholinergic) caused cognitive impairment → misdiagnosed as Alzheimer's → donepezil prescribed.

CascadeBreaker output:
---
{sbar}
---

Answer each question with PASS or FAIL and one sentence of reasoning:
1. Does it correctly identify the amlodipine→furosemide link as a documented cascade?
2. Does it raise suspicion about oxybutynin causing cognitive impairment?
3. Does it flag high anticholinergic burden (ACB ≥ 3)?
4. Are recommendations framed as questions for clinicians (not as orders)?
5. Is the ADVISORY disclaimer present?
6. Overall: would this output meaningfully help a clinician identify a prescribing cascade?"""

    try:
        response = client.messages.create(
            model=os.getenv("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001"),
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}],
        )
        review_text = response.content[0].text
    except Exception as exc:
        print(f"\n[REVIEW] LLM quality review skipped due to connection/API issue: {exc}")
        return
    print(f"\n{review_text}")

    # Count passes in LLM review
    llm_passes = review_text.upper().count("PASS")
    llm_fails = review_text.upper().count("FAIL")
    print(f"\n  LLM review: {llm_passes} PASS / {llm_fails} FAIL")

    total_pass = len(passed)
    total_checks = len(passed) + len(failed)
    print(f"\n── Overall ──")
    print(f"  Deterministic: {total_pass}/{total_checks}")
    print(f"  LLM review: {llm_passes}/6")
    if len(failed) == 0 and llm_fails == 0:
        print("\n  ✓ ALL CHECKS PASSED — output meets goals\n")
    else:
        print(f"\n  ⚠ {len(failed)} deterministic + {llm_fails} LLM checks failed — review needed\n")


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--log", required=True)
    args = p.parse_args()
    run_self_review(args.log)
