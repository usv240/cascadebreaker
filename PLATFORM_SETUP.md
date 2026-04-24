# Platform Setup Guide

Step-by-step instructions for connecting CascadeBreaker to Prompt Opinion and getting it ready for a live demo.

---

## Step 1 — Start the MCP server

```bash
cd cascadebreaker
python start_mcp.py
```

The terminal will print a URL like:
```
  MCP URL:  https://xxxx-xxxx.ngrok-free.app/mcp
```

Keep this window open. Copy the URL — you'll need it in the next step.

---

## Step 2 — Register MCP server in Prompt Opinion

1. Go to **Workspace Hub → MCP Servers → Add MCP Server**
2. Fill in:
   - **Name:** `CascadeBreaker`
   - **URL:** `https://<your-ngrok-url>/mcp`
   - **Type:** Streamable HTTP
   - **Auth:** None
3. Enable **"Pass FHIR context"** toggle
4. Enable all 6 FHIR permissions (Patient, MedicationRequest, Condition, DocumentReference, Observation, Encounter)
5. Click **Test** — you should see all 9 tools listed
6. Click **Save**

---

## Step 3 — Import Margaret Thompson (demo patient)

1. In Prompt Opinion, go to **Patient Data → Import**
2. Upload: `cascadebreaker/data/demo_patient/margaret_bundle.json`
3. This imports 24 FHIR resources (patient, 4 meds, 3 conditions, 4 encounters, 8 labs, 4 clinical notes)
4. After import, search for "Margaret Thompson" in the patient list to confirm she appears

---

## Step 4 — Create the CascadeBreaker agent

1. Go to **Agents → New Agent**
2. Settings:
   - **Name:** `CascadeBreaker`
   - **Model:** `claude-sonnet-4-6`
   - **Context:** Patient + Workspace
   - **MCP Servers:** CascadeBreaker (the one you just registered)
3. Paste this as the system prompt:

```
You are CascadeBreaker, a clinical pharmacology AI that detects prescribing cascades in patient medication histories.

When asked to analyze a patient, use the available tools to:
1. get_medication_timeline — build the chronological medication picture
2. get_clinical_notes — read all nursing and physician notes
3. get_problem_list — review all diagnoses and onset dates
4. get_lab_timeline — check for lab abnormalities that corroborate cascade effects
5. check_known_cascade_pairs — for each suspicious consecutive drug pair
6. calculate_anticholinergic_burden — flag high ACB in elderly patients

Return your findings in SBAR format with evidence grades per cascade link.

You can also:
- Run a Guardian check: "Should I prescribe [drug] for [indication]?"
- Run a What-If analysis: "What if we stopped [drug]?"
- Check a specific pair: "Is [drug A] causing [drug B] to be prescribed?"

All output is advisory. Always end with the ADVISORY disclaimer.
```

4. Click **Save**

---

## Step 5 — Test the agent (Guardian mode)

In the agent chat, with Margaret Thompson selected as the patient:

```
Analyze patient margaret-001 for prescribing cascades
```

Expected: Full SBAR output identifying the amlodipine → furosemide → oxybutynin → donepezil chain, CBS HIGH, ACB 4.

Then test Guardian mode:

```
Should I prescribe oxybutynin for urge urinary incontinence for this patient?
```

Expected: VERDICT: STOP or CAUTION — identifying furosemide as the likely trigger for the incontinence.

---

## Step 6 — Start and register A2A agents (optional, for pipeline demo)

In a separate terminal:

```bash
python a2a/start_a2a.py
```

The terminal prints 5 agent URLs. For each one:
1. Go to **Configuration → A2A Agents → Add Agent**
2. Paste the URL (e.g., `https://<ngrok-url>/detective`)
3. The agent card is auto-discovered
4. Save

Test the pipeline agent:
```
Run the full CascadeBreaker pipeline for patient margaret-001
```

Expected: 4-section output (Detection → Validation → Action Plan → Patient Story).

---

## Step 7 — Publish to Marketplace

1. Go to **Marketplace Studio** (bottom of left sidebar)
2. Click **New Listing**
3. Fill in:
   - **Name:** CascadeBreaker
   - **Tagline:** Detects prescribing cascades in patient medication histories
   - **Category:** Clinical Decision Support
   - **MCP Server URL:** your ngrok URL
   - **Description:** (see below)
4. Set visibility to **Public**
5. Click **Publish**

### Marketplace description

```
CascadeBreaker detects prescribing cascades — chains where each medication was 
prescribed to treat the side effect of the one before it.

Given a patient's FHIR record, CascadeBreaker reads the full medication timeline, 
clinical notes, and lab history, then surfaces any cascade chains it finds, with 
evidence grades, confidence scores, and clinician-facing questions.

Modes:
• Detective — full agentic cascade analysis with SBAR output
• Guardian — pre-prescription safety check (PROCEED / CAUTION / STOP)
• What-If — deprescribing simulator with symptom resolution timeline
• Pair Checker — instant cascade pair lookup

Includes 40 evidence-graded cascade pairs from peer-reviewed literature, 
anticholinergic burden scoring, Cascade Burden Score (CBS), and a plain-language 
Patient Story for patient and family communication.

All output is advisory and requires clinician review before any action.
```

---

## Troubleshooting

**"This MCP server does not support PromptOpinion's FHIR extension"** — This is a cosmetic warning. The tools still work. FHIR tokens are injected by the platform and read from headers in local mode automatically.

**ngrok URL changed after restart** — Run `start_mcp.py` again, copy the new URL, and update the MCP server registration in Prompt Opinion (edit the existing entry rather than creating a new one).

**Agent returns "patient not found"** — In local mode, supported patient IDs are `margaret-001` and `robert-chen`. If using platform FHIR, the patient ID comes from the selected patient context automatically.

**A2A server not responding** — Check that `a2a/start_a2a.py` is still running. The A2A server and MCP server run on separate ports (8001 vs 8000) and need separate ngrok tunnels (or a paid ngrok account with multiple tunnels).
