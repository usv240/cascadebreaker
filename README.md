# CascadeBreaker

Every year, millions of older adults end up on medications they never needed — not because of misdiagnosis, but because of a chain reaction that nobody noticed.

A blood pressure medication causes ankle swelling. A doctor sees the swelling and prescribes a diuretic. The diuretic causes urinary urgency. Another doctor prescribes a bladder control pill. The bladder pill has anticholinergic side effects. A third doctor sees the confusion and prescribes a dementia drug. Nobody connects the dots because each prescription, looked at in isolation, is completely reasonable.

This is called a **prescribing cascade**. It affects roughly 1 in 4 older hospital patients. Standard medication review software doesn't detect it because it only looks at individual drugs, not the timeline.

CascadeBreaker reads the timeline.

It works by combining a patient's FHIR clinical record — medications, labs, clinical notes, problem list — with a curated evidence database and AI reasoning. It traces cause-and-effect chains across the full medication history, assigns confidence scores to each link, and surfaces the findings to the clinician in plain, structured language. Everything it produces is framed as questions for the treating physician, never as instructions.

> **Important:** CascadeBreaker is a clinical decision support tool. All output requires review by a qualified clinician. It does not prescribe, deprescribe, or diagnose.

---

## Who is this for?

- **Pharmacists and physicians** reviewing complex polypharmacy patients, particularly older adults
- **Geriatric care teams** assessing whether cognitive decline might have a drug-induced cause
- **Hospital pharmacology departments** looking to systematically screen for cascade patterns at admission or discharge
- **Healthcare AI developers** building on Prompt Opinion who want to add cascade detection to their workflows

---

## What it does

CascadeBreaker has five modes. You can use them through the Prompt Opinion platform, the Streamlit UI, or the command line.

| Mode | Purpose |
|---|---|
| **Detective** | Full analysis — reads all medications, clinical notes, labs, and diagnoses; traces cascade chains end-to-end; returns a structured clinical report |
| **Guardian** | Pre-prescription check — before prescribing a new drug, ask whether it would start or extend a cascade (returns PROCEED / CAUTION / STOP) |
| **What-If** | Deprescribing simulator — pick any drug and see what would happen if it were stopped: what symptoms might improve, which downstream drugs might become unnecessary |
| **Pair Checker** | Instant lookup — check any two drug names directly against the evidence database; no patient context needed |
| **Cascade Database** | Browse all 40 evidence-graded cascade pairs with literature sources and population risk statistics |

### What a Detective report contains

- **Cascade chain** — each link shown as Drug A → side effect → Drug B, with evidence grade and days between prescriptions
- **Cascade Burden Score (CBS)** — 0–10 composite score reflecting chain length, side effect severity, and reversibility
- **Anticholinergic Burden (ACB)** — summed from the Boustani scale; flags HIGH risk for patients 65+ when score ≥ 3
- **Confidence % per link** — computed from evidence grade, temporal gap, and lab/note corroboration
- **Specialist Handoff Note** — auto-generated when ACB ≥ 3 in an older adult, a dangerous drug interaction is present, or 3+ cascade links are found
- **Patient Story** — plain-language explanation written at an 8th-grade reading level, no drug Latin, for sharing with patients and families
- **Population impact** — scales the finding to a 500-bed hospital using published prevalence data

---

## Quickstart

### Requirements

- Python 3.11 or higher
- Anthropic API key

```bash
git clone https://github.com/usv240/cascadebreaker.git
cd cascadebreaker
pip install -r requirements.txt
cp .env.example .env
# Add ANTHROPIC_API_KEY to .env
```

### Try it immediately — no FHIR server needed

Two demo patients are included. Everything runs locally.

```bash
# Visual UI — recommended starting point
streamlit run app.py
# Opens at http://localhost:8502

# Command line — full cascade analysis on Margaret Thompson
python main.py detective --patient margaret-001

# Pre-prescription check: should I prescribe this?
python main.py guardian --patient margaret-001 --drug oxybutynin --indication "urge urinary incontinence"

# What would happen if we stopped a drug?
python main.py whatif --patient margaret-001 --drug oxybutynin

# Run all three in sequence
bash demo.sh
```

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     Prompt Opinion Platform                      │
│  ┌─────────────┐    ┌──────────────────────────────────────┐   │
│  │ FHIR Server │    │   AI Agent (Claude)                   │   │
│  │  (R4/SMART) │◄───┤   Reads FHIR token from HTTP headers │   │
│  │             │    │   Calls MCP tools to gather data      │   │
│  └─────────────┘    └──────────┬───────────────────────────┘   │
└─────────────────────────────────│───────────────────────────────┘
                                  │ MCP (Streamable HTTP over ngrok)
                    ┌─────────────▼───────────────────────┐
                    │       CascadeBreaker MCP Server       │
                    │       (start_mcp.py + ngrok)          │
                    │                                        │
                    │  9 tools via FastMCP:                  │
                    │  get_medication_timeline               │
                    │  get_clinical_notes                    │
                    │  get_problem_list                      │
                    │  get_lab_timeline                      │
                    │  get_encounter_history                 │
                    │  get_patient_demographics              │
                    │  calculate_anticholinergic_burden      │
                    │  check_known_cascade_pairs             │
                    │  get_cascade_chain_for_drug            │
                    └───────────┬────────────────────────────┘
                                │
                    ┌───────────▼──────────────────────────┐
                    │      CascadeBreaker Engine            │
                    │                                        │
                    │  cascade_agent.py  — Detective        │
                    │  guardian_agent.py — Guardian         │
                    │  whatif_agent.py   — What-If          │
                    │  scoring/          — CBS + ACB        │
                    │  fhir/client.py    — FHIR R4 client   │
                    │  data/             — 40 cascade pairs │
                    └───────────┬────────────────────────────┘
                                │
                    ┌───────────▼──────────────────────────┐
                    │      A2A Pipeline (optional)          │
                    │   Detective → Validator → Planner     │
                    │            → Narrator                 │
                    │   (a2a/pipeline_server.py + ngrok)    │
                    └──────────────────────────────────────┘
```

---

## Connecting to Prompt Opinion

CascadeBreaker runs as an MCP server that connects to the Prompt Opinion platform. Once registered, the platform's AI agent can call all 9 tools directly from any conversation.

```bash
# Requires NGROK_AUTHTOKEN in .env
python start_mcp.py
```

This starts the MCP server locally and opens an ngrok tunnel. The terminal prints the URL to register. Then in Prompt Opinion:

1. Workspace → Configuration → MCP Servers → Add MCP Server
2. Name: `CascadeBreaker`
3. URL: `https://<ngrok-url>/mcp`
4. Transport: Streamable HTTP
5. Toggle on **Pass FHIR context**
6. Click Test → Save

All 9 tools will appear in the platform's tool list. You can then create a BYO Agent that uses these tools, or invoke them directly in any agent conversation.

### FHIR data modes

**Local mode** (default) — uses the bundled demo patients in `data/`. No FHIR server required. Set `LOCAL_MODE=true` in `.env` or leave FHIR credentials blank.

**Platform mode** — when called from Prompt Opinion, the platform injects FHIR credentials as HTTP headers automatically:

```
X-FHIR-Token:    <OAuth bearer token>
X-FHIR-Base-URL: https://app.promptopinion.ai/fhir/<workspace>
```

The MCP server reads these headers and uses them for all FHIR queries. No credentials are hardcoded anywhere.

---

## A2A Pipeline

For more complex workflows, CascadeBreaker exposes 5 specialized agents via the Google A2A protocol on a single FastAPI server:

| Agent | Endpoint | What it does |
|---|---|---|
| **Detective** | `/detective` | Full cascade analysis — FHIR fetch, chain detection, SBAR + CBS |
| **Validator** | `/validator` | Multi-step confidence scoring — corroborates each link with labs and note evidence |
| **Planner** | `/planner` | Deprescribing action plan with safer alternatives and monitoring requirements |
| **Narrator** | `/narrator` | Plain-language patient story for the care team to share with the family |
| **Pipeline** | `/pipeline` | Runs all four in sequence — returns a comprehensive multi-section report |

```bash
# Requires pyngrok: pip install pyngrok
python a2a/start_a2a.py
```

The Validator is worth calling out specifically. It does more than recheck the SBAR. For each detected cascade pair, it fetches the medication timeline, labs, and clinical notes from FHIR, measures the temporal gap between Drug A and Drug B, finds corroborating lab abnormalities (low potassium after a diuretic, rising creatinine after NSAIDs), checks whether the side effect was documented in nursing notes before the cascade drug was prescribed, and then passes all of that structured evidence to Claude to produce a final confidence score and urgency level. The output is per-link: confidence 0–100%, urgency URGENT / REVIEW / MONITOR, with explicit reasoning for each.

---

## Demo Patients

Three patients are fully loaded in `data/` and can be used immediately without any setup.

### Margaret Thompson — 79F

A classic anticholinergic cascade that ends in a possible dementia misdiagnosis:

```
Amlodipine 5mg (Jan 2023)   — prescribed for hypertension
  │
  │ Side effect: peripheral edema (documented by RN Thompson, March 2023)
  ▼
Furosemide 20mg (Mar 2023)  — prescribed for "ankle swelling"
  │
  │ Side effect: urinary urgency (documented by RN Martinez, June 2023)
  ▼
Oxybutynin 5mg (Jun 2023)   — prescribed for "urge incontinence" [ACB: 3]
  │
  │ Side effect: cognitive impairment (family reports confusion, Oct 2023)
  ▼
Donepezil 5mg (Nov 2023)    — prescribed for "early Alzheimer's disease"
```

What makes Margaret's case striking is what's in Dr. Patel's October note. He documented the temporal correlation with oxybutynin, included drug-induced cognitive impairment in his differential, and recommended a discontinuation trial before committing to an Alzheimer's diagnosis. That recommendation was not acted on before donepezil was prescribed.

CascadeBreaker finds that note and cites it.

CBS: 10/10 HIGH. ACB: 4 (oxybutynin=3, furosemide=1). Three of four medications are potentially treating side effects of the preceding drug. The cognitive decline may be reversible.

### Robert Chen — 68M

An NSAID-driven triple cascade where one root drug caused three downstream prescriptions:

```
Ibuprofen 600mg TID (Jan 2023)  — prescribed for osteoarthritis
  ├── GI upset (same day) → Pantoprazole 40mg (Jan 2023, "GI protection")
  ├── BP elevation (+115 days) → Lisinopril 10mg (May 2023, "new hypertension")
  └── ACE inhibitor cough (+133 days) → Dextromethorphan/Guaifenesin (Sep 2023, "persistent cough")
```

Labs tell the story: creatinine rose from 0.9 to 1.5 mg/dL (67% increase) over 11 months. Potassium reached 5.1 mmol/L. Both are consistent with NSAID nephrotoxicity compounded by ACE inhibitor use — a well-documented nephrotoxic combination. The labs were in the record; nobody connected them to the ibuprofen.

Dr. Kim's December 2023 note explicitly identifies that three of Robert's four medications may be treating ibuprofen's side effects. CascadeBreaker finds that too.

### James Wright — 55M — Negative Control

A clean patient: atrial fibrillation managed with aspirin and metoprolol, plus vitamin D supplementation for a lab-confirmed deficiency. Three drugs, two independent conditions, no cascade relationship between them.

```
Aspirin 81mg (Aug 2021)     — cardiovascular risk reduction (AF)
Metoprolol 50mg (Aug 2021)  — rate control (AF)
Cholecalciferol 2000IU (Jan 2022) — vitamin D deficiency (25-OH-D: 18 ng/mL on labs)
```

CascadeBreaker returns CBS 0, ACB 0, and no cascade links detected. This patient exists specifically to demonstrate specificity — the system does not manufacture cascades when none are present. Use him in a demo to answer the question "but does it always find a cascade?"

---

## Cascade Evidence Database

`data/cascade_pairs.json` contains 40 prescribing cascade pairs drawn from peer-reviewed literature. Each entry includes:

- Evidence grade: HIGH (confirmed in systematic reviews) or MODERATE (class-effect, case series)
- Literature citation (BMJ, JAMA Internal Medicine, Annals of Internal Medicine, etc.)
- Population risk statistics (e.g., "affects 10–15% of ACE inhibitor users")
- Trigger drug list and cascade drug list, matched by both name and drug class

The AI uses this database as ground truth and reasons beyond it through pharmacological mechanism for patterns not yet documented in the literature. It always distinguishes clearly between HIGH (database-matched), MODERATE (class-effect reasoning), and NOVEL (AI pharmacological reasoning) findings.

A selection of what's covered: calcium channel blocker → loop diuretic, loop diuretic → anticholinergic bladder agent, anticholinergic → cholinesterase inhibitor, NSAID → antihypertensive, NSAID → PPI, ACE inhibitor → cough suppressant, metformin → B12 deficiency → gabapentin, amiodarone → hypothyroidism, opioid → laxative, glucocorticoid → bisphosphonate, antipsychotic → antiparkinsonian, SSRI → hyponatremia, and 28 more.

---

## Project Structure

```
cascadebreaker/
├── app.py                    # Streamlit UI (5 modes, dark theme)
├── main.py                   # CLI entry point
├── cascade_agent.py          # Detective mode + confidence scoring
├── guardian_agent.py         # Guardian mode (PROCEED / CAUTION / STOP)
├── whatif_agent.py           # What-If deprescribing simulation
├── mcp_server.py             # FastMCP server — 9 FHIR tools
├── start_mcp.py              # MCP server launcher with ngrok tunnel
├── tool_schemas.py           # Tool schemas for Claude tool use
├── tools.py                  # Tool implementations (shared by CLI + MCP)
│
├── a2a/
│   ├── pipeline_server.py    # 5 A2A agents on a single FastAPI server
│   └── start_a2a.py          # A2A launcher with ngrok
│
├── prompts/
│   ├── detective_system.txt  # Cascade detection reasoning prompt
│   ├── guardian_system.txt   # Pre-prescription check prompt
│   ├── narrator_system.txt   # Patient Story generation prompt
│   ├── validator_system.txt  # Multi-step confidence scoring prompt
│   ├── planner_system.txt    # Deprescribing action plan prompt
│   └── whatif_system.txt     # What-If analysis prompt
│
├── fhir/client.py            # FHIR R4 REST client (platform + local mode)
│
├── scoring/
│   ├── cascade_burden.py     # Cascade Burden Score (CBS 0–10)
│   └── acb.py                # Anticholinergic Cognitive Burden Score
│
├── data/
│   ├── cascade_pairs.json    # 40 evidence-graded cascade pairs
│   ├── acb_scores.json       # ACB scores for ~90 drugs (Boustani scale)
│   ├── demo_patient/         # FHIR bundles for Prompt Opinion import
│   └── patients/             # Local patient data (Margaret + Robert Chen)
│
├── tests/full_test_suite.py  # 136 tests (84 unit + 52 LLM integration)
├── review/self_review.py     # AI self-review against expected outputs
├── demo.sh                   # One-command full demo (both patients)
├── DEMO_PROMPTS.md           # Ready-to-use prompts for both patients
├── .env.example              # Environment variable template
└── requirements.txt
```

---

## Configuration

```env
# Required
ANTHROPIC_API_KEY=sk-ant-...

# Optional — leave blank to use local demo data
FHIR_TOKEN=
FHIR_BASE_URL=

# Optional — needed for public MCP/A2A exposure
NGROK_AUTHTOKEN=

# Ports
MCP_PORT=8000
A2A_PORT=8001

# Use bundled demo patients (default: true)
LOCAL_MODE=true
```

---

## Running the servers

For the full demo, three servers are available:

```bash
# MCP server — powers the Prompt Opinion Launchpad integration
python start_mcp.py

# Streamlit UI — local visual interface on http://localhost:8502
streamlit run app.py

# A2A pipeline server — optional multi-agent pipeline on http://localhost:8001
python a2a/start_a2a.py
```

The MCP server must be running for the Prompt Opinion integration to work. The Streamlit and A2A servers are independent.

---

## Testing

```bash
# Full test suite (includes LLM calls — takes ~8 minutes)
python tests/full_test_suite.py

# Fast deterministic tests only
pytest tests/ -k "not llm"

# Verify the latest Detective output met quality goals
python review/self_review.py --log logs/latest_detective.json
```

Last recorded result: **136/136 PASS** — 84 unit tests + 52 LLM integration tests.

---

## Clinical grounding

The detection logic is grounded in published prescribing cascade research:

- Rochon PA, Gurwitz JH. *Optimising drug treatment for elderly people: the prescribing cascade.* BMJ 1997
- Gill SS et al. *Syncope and its consequences in patients with dementia receiving cholinesterase inhibitors.* Annals of Internal Medicine 2005
- Molist-Brunet N et al. *Prevalence and associated factors of prescribing cascades in older inpatients.* Drugs & Aging 2023
- Boustani M et al. *Impact of anticholinergics on the aging brain.* Journal of the American Geriatrics Society 2008
- Choi HK et al. *Diuretics, beta blockers, and the risk of gout.* Annals of Internal Medicine 2004

All 40 cascade pairs in the database cite their source literature. The AI is instructed to clearly distinguish between database-matched findings, class-effect reasoning, and novel pharmacological inference — and to present all of them as questions for the clinician, not conclusions.

---

## Limitations

- **Advisory only.** CascadeBreaker has not been validated in clinical settings and should not be used as the sole basis for prescribing or deprescribing decisions.
- **Data quality dependency.** Detection accuracy depends on the completeness and accuracy of the FHIR record. Missing medications, undated notes, or incomplete problem lists will limit what the system can find.
- **Novel cascade detection.** When the AI reasons beyond the known-pair database, it can produce false positives. These are labeled NOVEL and should be treated with additional skepticism.
- **ACB coverage.** The anticholinergic burden scoring covers approximately 90 drugs from the Boustani 2008 scale. Newer drugs may not be scored.
- **CBS is heuristic.** The Cascade Burden Score is a composite heuristic, not a validated clinical instrument.
