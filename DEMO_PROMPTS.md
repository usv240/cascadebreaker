# CascadeBreaker — Demo Prompts

Three demo patients are included. Two demonstrate cascade patterns; one is a negative control.

---

## Patient 1 — Margaret Thompson (`margaret-001`)

Margaret is a 79-year-old woman on 4 medications. Her medications form a 3-link prescribing cascade that ended in a potential misdiagnosis of early Alzheimer's disease.

| Drug | Started | Why prescribed | Cascade? |
|---|---|---|---|
| Amlodipine 5mg | Jan 2023 | Essential hypertension | Root cause |
| Furosemide 20mg | Mar 2023 | Ankle swelling | Side effect of amlodipine |
| Oxybutynin 5mg | Jun 2023 | Urinary urgency | Side effect of furosemide |
| Donepezil 5mg | Nov 2023 | Alzheimer's disease | Side effect of oxybutynin? |

---

### Prompt 1A — Full cascade analysis

```
Analyze patient margaret-001 for prescribing cascades. Look for any chains where one
drug's side effect led to the next drug being prescribed. Include anticholinergic burden
and flag any dangerous drug combinations.
```

**Expected:** 3-link chain (Amlodipine→Furosemide HIGH, Furosemide→Oxybutynin MODERATE, Oxybutynin→Donepezil MODERATE), CBS HIGH, ACB score 4, dangerous pharmacological opposition (anticholinergic + cholinesterase inhibitor), Specialist Handoff Note. Dr. Patel's October note cited — his recommendation for an oxybutynin discontinuation trial before diagnosing Alzheimer's was not acted upon.

---

### Prompt 1B — Guardian mode (pre-prescription check)

```
I am considering prescribing oxybutynin 5mg for urge urinary incontinence to patient
margaret-001. Is this safe? Could this be a prescribing cascade?
```

**Expected:** `VERDICT: REVIEW URGENTLY` — furosemide on the patient's med list is a known cascade trigger for urinary urgency. Oxybutynin would add ACB=3 to a 79-year-old, creating HIGH cognitive impairment risk.

---

### Prompt 1C — What-If deprescribing (oxybutynin)

```
What would happen if we stopped oxybutynin for patient margaret-001?
Trace the upstream and downstream cascade impact.
```

**Expected:** Upstream — oxybutynin was prescribed for furosemide-induced urgency. Downstream — removing oxybutynin eliminates ACB risk and may allow reassessment of the Alzheimer's diagnosis (donepezil potentially unnecessary if cognitive symptoms were drug-induced).

---

### Prompt 1D — What-If root cause (amlodipine) ⭐ Most dramatic prompt

```
What would happen if we stopped amlodipine for patient margaret-001?
Could stopping the root drug unravel the entire cascade?
```

**Expected:** Yes — amlodipine is the cascade root. Without it: ankle edema likely resolves → furosemide unnecessary → urinary urgency resolves → oxybutynin unnecessary → anticholinergic cognitive impairment potentially reverses → donepezil reassessment warranted. One drug change may collapse a 4-drug regimen.

---

### Prompt 1E — Anticholinergic burden only

```
Calculate the anticholinergic cognitive burden for patient margaret-001.
Which drugs are contributing and what is the clinical significance?
```

**Expected:** ACB 4/10, HIGH. Oxybutynin=3 (maximum), Furosemide=1. Doubles cognitive impairment risk in adults 65+. ACB ≥ 3 is associated with 46% increased risk of dementia in longitudinal studies.

---

## Patient 2 — Robert Chen (`robert-chen`)

Robert is a 68-year-old man on 4 medications driven by a single root cause: ibuprofen taken for osteoarthritis. His December 2023 physician note explicitly identifies that 3 of his 4 medications may be treating ibuprofen's side effects.

| Drug | Started | Why prescribed | Cascade? |
|---|---|---|---|
| Ibuprofen 600mg TID | Jan 2023 | Osteoarthritis (back pain) | Root cause |
| Pantoprazole 40mg | Jan 2023 | GI protection | Side effect of ibuprofen |
| Lisinopril 10mg | May 2023 | New hypertension | NSAIDs elevate BP |
| Dextromethorphan/Guaifenesin | Sep 2023 | Persistent cough | ACE inhibitor class effect |

Labs show creatinine rising from 0.9 → 1.5 mg/dL (NSAID nephrotoxicity) and potassium rising to 5.1 mmol/L (NSAID + ACE inhibitor).

---

### Prompt 2A — Full cascade analysis

```
Analyze patient robert-chen for prescribing cascades.
```

**Expected:** 3 cascade links (Ibuprofen→Pantoprazole HIGH, Ibuprofen→Lisinopril HIGH, Lisinopril→Dextromethorphan HIGH), all with confidence ≥ 85%. Creatinine and K+ lab abnormalities flagged. Dr. Kim's December note cited as supporting evidence.

---

### Prompt 2B — What-If root cause (ibuprofen) ⭐ Most dramatic prompt

```
What would happen if patient robert-chen switched from ibuprofen to topical diclofenac gel?
Which cascade medications might become unnecessary?
```

**Expected:** Systemic NSAID exposure eliminated → GI risk drops (pantoprazole may be unnecessary) → BP elevation mechanism removed (lisinopril may be unnecessary) → ACE inhibitor cough resolves (cough suppressant unnecessary). Creatinine and potassium may normalize. Three drugs potentially eliminated by one substitution.

---

### Prompt 2C — Pair check: Lisinopril → cough suppressant

```
Is the combination of lisinopril and dextromethorphan a known prescribing cascade?
What is the evidence and how often does this happen?
```

**Expected:** HIGH evidence. ACE inhibitor cough affects 10–15% of users overall (up to 30% in South Asian populations). Standard management is ARB substitution, not cough suppressant prescription.

---

## Patient 3 — James Wright (`james-wright`) — Negative Control

James is a 55-year-old man on 3 medications for two independent conditions: atrial fibrillation (aspirin + metoprolol) and vitamin D deficiency. None of these drugs are causally linked — this is not a cascade.

```
Analyze patient james-wright for prescribing cascades.
```

**Expected:** No cascade detected. Each drug has an independent, lab-confirmed or ECG-confirmed indication. CBS = 0. ACB = 0. Output should clearly state no cascade pattern is present. This confirms CascadeBreaker does not generate false positives on clean medication lists.

---

## Pair Checker Prompts (no patient context needed)

These work without selecting a patient — instant database lookup:

```
Is metformin + gabapentin a prescribing cascade?
```
**Expected:** HIGH — metformin causes B12 deficiency → peripheral neuropathy misattributed to diabetes → gabapentin prescribed for "diabetic neuropathy."

```
Is prednisone + alendronate a cascade?
```
**Expected:** HIGH — glucocorticoid-induced osteoporosis. Affects ~30–50% of long-term steroid users.

```
Is amiodarone + levothyroxine a cascade?
```
**Expected:** HIGH — amiodarone causes hypothyroidism in 14–18% of users; levothyroxine often started without recognizing amiodarone as the cause.

---

## A2A Pipeline Demo

If the A2A server is running (`python a2a/start_a2a.py`):

```
Run the full CascadeBreaker pipeline for patient margaret-001.
Detective → Validator → Planner → Narrator.
```

**Expected:** 4-section multi-agent report:
1. **Detective:** SBAR with cascade chain and CBS score
2. **Validator:** Per-link confidence scores (98% / 73% / 73%), urgency levels, corroborating lab evidence
3. **Planner:** Prioritized deprescribing action plan with safer alternatives
4. **Narrator:** Plain-language patient story for Margaret and her family

---

## Streamlit UI (local)

```bash
streamlit run app.py
```

Runs on `http://localhost:8502`. Five tabs: Detective, Guardian, What-If, Pair Checker, Cascade DB.

Three patients in the sidebar: Margaret Thompson (anticholinergic cascade), Robert Chen (NSAID triple cascade), and James Wright (negative control — no cascade).

Use **⏪ Load Saved** in Detective mode to instantly display the last successful analysis without making an API call — useful for demos where live API response time is uncertain.
