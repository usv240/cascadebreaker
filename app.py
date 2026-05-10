"""
CascadeBreaker -- Streamlit Frontend
Full-stack demo UI: calls cascade_agent, guardian_agent, whatif_agent directly.
"""
import sys
import os
import json
import time
from pathlib import Path

# Bootstrap
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("LOCAL_MODE", "true")

from dotenv import load_dotenv
load_dotenv()

import streamlit as st

st.set_page_config(
    page_title="CascadeBreaker",
    page_icon="💊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── CSS ──────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@400;500;600;700&family=Inter:wght@400;500;600&display=swap');

/* Global SaaS/Jira Style */
html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    color: #172b4d;
}
h1, h2, h3, h4, h5, h6 {
    font-family: 'Outfit', sans-serif !important;
    color: #172b4d !important;
    font-weight: 600 !important;
}

[data-testid="stAppViewContainer"] {
    background-color: #f4f5f7;
    color: #172b4d;
}
[data-testid="stSidebar"] {
    background-color: #ffffff;
    border-right: 1px solid #dfe1e6;
}
[data-testid="stSidebar"] * {
    color: #172b4d !important;
}

/* Drug pill cards - Jira tag style */
.drug-pill {
    display: inline-block;
    padding: 6px 12px;
    border-radius: 4px;
    font-weight: 600;
    font-size: 13px;
    font-family: 'Inter', sans-serif;
    text-align: center;
    min-width: auto;
    border: 1px solid rgba(0,0,0,0.1);
    box-shadow: 0 1px 2px rgba(9, 30, 66, 0.05);
    transition: background 0.2s, box-shadow 0.2s;
}
.drug-pill:hover {
    box-shadow: 0 2px 4px rgba(9, 30, 66, 0.1);
}
.drug-pill-sub { font-size: 11px; opacity: 0.7; font-weight: 400; margin-top: 2px; }

/* Chain arrow */
.chain-arrow {
    display: flex; flex-direction: column;
    align-items: center; justify-content: center;
    padding: 0 8px;
    font-size: 11px;
    color: #5e6c84;
    min-width: 70px;
    text-align: center;
}
.chain-arrow .effect { margin-bottom: 2px; font-size: 11px; color: #5e6c84; max-width: 90px; line-height: 1.2; }
.chain-arrow .grade-high  { color: #de350b; font-weight: 700; font-size: 10px; background: #ffebe6; padding: 2px 6px; border-radius: 3px; }
.chain-arrow .grade-mod   { color: #ff991f; font-weight: 700; font-size: 10px; background: #fff0b3; padding: 2px 6px; border-radius: 3px; }
.chain-arrow .arrow-sym   { font-size: 18px; line-height: 1; color: #8993a4; margin: 2px 0; }

/* Verdict badges - SaaS Status Labels */
.verdict-review-urgently { background: #ffebe6; color: #de350b; padding: 12px 24px; border-radius: 4px; font-size: 18px; font-weight: 700; text-align: center; border: 1px solid #ffbdad; }
.verdict-review  { background: #fff0b3; color: #ff8b00; padding: 12px 24px; border-radius: 4px; font-size: 18px; font-weight: 700; text-align: center; border: 1px solid #ffe380; }
.verdict-ok      { background: #e3fcef; color: #006644; padding: 12px 24px; border-radius: 4px; font-size: 18px; font-weight: 700; text-align: center; border: 1px solid #abf5d1; }

/* Metric cards - Trello/Jira board card style */
.metric-card {
    background: #ffffff;
    border: 1px solid #dfe1e6;
    border-radius: 4px;
    padding: 12px 16px;
    text-align: left;
    transition: box-shadow 0.2s, border-color 0.2s;
    box-shadow: 0 1px 1px rgba(9, 30, 66, 0.1);
}
.metric-card:hover {
    box-shadow: 0 4px 8px rgba(9, 30, 66, 0.08);
    border-color: #c1c7d0;
}
.metric-label { font-size: 11px; font-weight: 600; color: #5e6c84; text-transform: uppercase; margin-bottom: 4px; }
.metric-value { font-size: 24px; font-weight: 700; font-family: 'Inter', sans-serif; color: #172b4d; }
.metric-sub   { font-size: 12px; color: #6b778c; margin-top: 2px; font-weight: 400; }

/* SBAR section headers */
.sbar-section {
    background: #ebecf0;
    border-left: 3px solid;
    padding: 8px 12px;
    margin: 12px 0 8px 0;
    border-radius: 0 4px 4px 0;
    font-weight: 600;
    font-size: 13px;
    letter-spacing: 0.5px;
    text-transform: uppercase;
    color: #172b4d;
}
.sbar-situation    { border-color: #0052cc; }
.sbar-background   { border-color: #ff991f; }
.sbar-assessment   { border-color: #00b8d9; }
.sbar-recommendation { border-color: #36b37e; }
.sbar-advisory     { border-color: #5e6c84; }
.sbar-handoff      { border-color: #6554c0; }

/* Chain container */
.chain-container {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
    padding: 16px;
    background: #ffffff;
    border-radius: 4px;
    border: 1px solid #dfe1e6;
    margin: 8px 0;
    box-shadow: 0 1px 1px rgba(9, 30, 66, 0.1);
}

/* ACB bar */
.acb-bar { height: 8px; border-radius: 4px; background: #ebecf0; overflow: hidden; margin: 8px 0; }
.acb-fill-high { height: 100%; background: #de350b; border-radius: 4px; transition: width 0.4s; }
.acb-fill-mod  { height: 100%; background: #ff991f; border-radius: 4px; transition: width 0.4s; }
.acb-fill-low  { height: 100%; background: #36b37e; border-radius: 4px; transition: width 0.4s; }

.handoff-box {
    background: #eae6ff;
    border: 1px solid #c0b6f2;
    border-radius: 4px;
    padding: 16px;
    margin: 12px 0;
    color: #403294;
}

/* Streamlit specific overrides to make it feel premium */
div[data-testid="stButton"] > button {
    border-radius: 4px;
    font-weight: 500;
    background-color: #0052cc;
    color: #ffffff;
    border: none;
    padding: 6px 12px;
    transition: background-color 0.2s, box-shadow 0.2s;
}
div[data-testid="stButton"] > button:hover {
    background-color: #0065ff;
    color: #ffffff;
    box-shadow: 0 2px 4px rgba(0, 82, 204, 0.2);
}
div[data-testid="stButton"] > button:active {
    background-color: #0747a6;
}

/* Text inputs & selects */
div[data-baseweb="input"] > div, div[data-baseweb="select"] > div {
    border-radius: 4px;
    border: 2px solid #dfe1e6;
    background-color: #fafbfc;
    transition: border-color 0.2s;
}
div[data-baseweb="input"] > div:hover, div[data-baseweb="select"] > div:hover {
    background-color: #ebecf0;
}
div[data-baseweb="input"]:focus-within > div, div[data-baseweb="select"]:focus-within > div {
    border-color: #4c9aff;
    background-color: #ffffff;
}
</style>
""", unsafe_allow_html=True)


# ─── Helpers ──────────────────────────────────────────────────────────────────

DRUG_COLORS = {
    "amlodipine":  ("#e9f2ff", "#0052cc"), # Blue tag
    "furosemide":  ("#eae6ff", "#403294"), # Purple tag
    "oxybutynin":  ("#ffebe6", "#bf2600"), # Red tag
    "donepezil":   ("#fff0b3", "#ff8b00"), # Orange/Yellow tag
}
DEFAULT_COLOR = ("#e3fcef", "#006644")     # Green tag

EVIDENCE_CSS = {"high": "grade-high", "moderate": "grade-mod", "low": "grade-mod"}
EVIDENCE_LABEL = {"high": "HIGH", "moderate": "MOD", "low": "LOW"}


def drug_color(name: str):
    for k, v in DRUG_COLORS.items():
        if k in name.lower():
            return v
    return DEFAULT_COLOR


def render_chain(meds: list, pairs: list):
    """Render the cascade chain as connected drug pills."""
    if not meds:
        return ""
    parts = []
    parts.append('<div class="chain-container">')
    for i, med in enumerate(meds):
        bg, fg = drug_color(med["drug_name"])
        parts.append(f"""
        <div class="drug-pill" style="background:{bg};color:{fg};">
            {med["drug_name"]}
            <div class="drug-pill-sub">{med["start_date"][:7]}</div>
        </div>""")
        if i < len(meds) - 1 and i < len(pairs):
            p = pairs[i]
            effect = p.get("side_effect", "")[:35] if p.get("match_found") else "?"
            grade = p.get("evidence_grade", "").lower()
            grade_css = EVIDENCE_CSS.get(grade, "grade-mod")
            grade_lbl = EVIDENCE_LABEL.get(grade, "?")
            color = "#bf2600" if grade == "high" else "#ff8b00"
            parts.append(f"""
            <div class="chain-arrow">
                <div class="effect">{effect}</div>
                <div class="arrow-sym" style="color:{color};">&#8594;</div>
                <div class="{grade_css}">{grade_lbl if p.get("match_found") else "NOVEL"}</div>
            </div>""")
    parts.append("</div>")
    return "".join(parts)


def render_acb(score: int, level: str):
    pct = min(score / 10 * 100, 100)
    fill_cls = "acb-fill-high" if level == "HIGH" else "acb-fill-mod" if level == "MODERATE" else "acb-fill-low"
    color = "#bf2600" if level == "HIGH" else "#ff8b00" if level == "MODERATE" else "#006644"
    return f"""
    <div class="metric-card">
        <div class="metric-label">Anticholinergic Burden (ACB)</div>
        <div class="metric-value" style="color:{color};">{score}/10</div>
        <div class="metric-sub" style="color:{color};">{level} RISK</div>
        <div class="acb-bar"><div class="{fill_cls}" style="width:{pct}%;"></div></div>
    </div>"""


def render_verdict(verdict: str):
    css = {
        "REVIEW URGENTLY": "verdict-review-urgently",
        "REVIEW": "verdict-review",
        "OK": "verdict-ok",
    }.get(verdict, "verdict-ok")
    icon = {
        "REVIEW URGENTLY": "🔴",
        "REVIEW": "🟡",
        "OK": "🟢",
    }.get(verdict, "❓")
    return f'<div class="{css}">{icon} {verdict}</div>'


_TIMELINES = {
    "anticholinergic": [
        {"week": 1,  "milestone": "Anticholinergic effects begin to clear — dry mouth, blurred vision may ease"},
        {"week": 2,  "milestone": "Bowel/bladder symptoms often improve — reassess incontinence independently"},
        {"week": 4,  "milestone": "Cognitive reassessment recommended (MMSE/MoCA) — anticholinergic fog lifting"},
        {"week": 6,  "milestone": "Full cognitive benefit expected — consider formal dementia reassessment"},
        {"week": 12, "milestone": "Reassess need for downstream drugs (e.g. cholinesterase inhibitor, laxative)"},
    ],
    "nsaid": [
        {"week": 1,  "milestone": "GI symptoms (dyspepsia, heartburn) begin to resolve"},
        {"week": 2,  "milestone": "Blood pressure monitoring — NSAID-induced hypertension starts clearing"},
        {"week": 3,  "milestone": "BP typically normalizes — reassess whether antihypertensive is still needed"},
        {"week": 6,  "milestone": "Consider stepping down antihypertensive if BP well-controlled"},
        {"week": 8,  "milestone": "GI protection (PPI/H2 blocker) may no longer be required — review"},
    ],
    "ace inhibitor": [
        {"week": 1,  "milestone": "Dry cough typically resolves within days to 1 week after stopping"},
        {"week": 2,  "milestone": "Cough suppressant (if prescribed) may no longer be needed"},
        {"week": 4,  "milestone": "BP reassessment — switch to ARB (e.g. losartan) for equivalent coverage without cough"},
    ],
    "loop diuretic": [
        {"week": 1,  "milestone": "Urinary frequency and urgency begin to decrease"},
        {"week": 2,  "milestone": "Electrolytes reassessment (potassium, magnesium)"},
        {"week": 3,  "milestone": "Anticholinergic bladder drugs (if prescribed for cascade) may no longer be needed"},
        {"week": 4,  "milestone": "Reassess root cause — if edema was CCB-induced, address CCB instead"},
    ],
    "calcium channel blocker": [
        {"week": 2,  "milestone": "Peripheral edema begins to resolve — ankle swelling decreases"},
        {"week": 3,  "milestone": "Diuretic (if prescribed for cascade edema) may no longer be needed"},
        {"week": 4,  "milestone": "Switch to ARB or ACE inhibitor for BP coverage without edema side effect"},
        {"week": 6,  "milestone": "Full cascade unwind possible — reassess all downstream medications"},
    ],
    "ppi": [
        {"week": 2,  "milestone": "Magnesium levels begin to recover (if hypomagnesemia was present)"},
        {"week": 4,  "milestone": "Electrolyte panel — check Mg, Ca, K levels"},
        {"week": 8,  "milestone": "Consider H2 blocker as less potent alternative if acid suppression still needed"},
    ],
    "default": [
        {"week": 1,  "milestone": "Monitor for withdrawal symptoms or rebound effects"},
        {"week": 2,  "milestone": "Reassess the indication for downstream cascade medications"},
        {"week": 4,  "milestone": "Clinical review — evaluate which cascade drugs can now be stopped"},
        {"week": 8,  "milestone": "Full medication reconciliation — aim to resolve the entire cascade chain"},
    ],
}


def _get_deprescribing_timeline(drug_lower: str, chain: dict) -> list:
    """Return deprescribing milestone timeline based on drug class."""
    for key, steps in _TIMELINES.items():
        if key in drug_lower:
            return steps
    # Try to infer from cascade chain
    for item in chain.get("as_trigger_drug", []):
        effect = item.get("side_effect", "").lower()
        if "edema" in effect or "swelling" in effect:
            return _TIMELINES["calcium channel blocker"]
        if "cough" in effect:
            return _TIMELINES["ace inhibitor"]
        if "cognitive" in effect or "confusion" in effect:
            return _TIMELINES["anticholinergic"]
        if "urinary" in effect or "incontinence" in effect:
            return _TIMELINES["loop diuretic"]
        if "blood pressure" in effect or "hypertension" in effect:
            return _TIMELINES["nsaid"]
    return _TIMELINES["default"]


def render_sbar_sections(sbar: str):
    """Split SBAR text into labelled sections and render with color headers."""
    section_map = {
        "SITUATION": ("sbar-situation", "SITUATION"),
        "BACKGROUND": ("sbar-background", "BACKGROUND"),
        "ASSESSMENT": ("sbar-assessment", "ASSESSMENT"),
        "RECOMMENDATION": ("sbar-recommendation", "RECOMMENDATION"),
        "ADVISORY": ("sbar-advisory", "ADVISORY"),
        "SPECIALIST HANDOFF": ("sbar-handoff", "SPECIALIST HANDOFF NOTE"),
    }
    lines = sbar.splitlines()
    sections = []
    current_key = None
    current_lines = []

    def flush():
        if current_key:
            sections.append((current_key, "\n".join(current_lines).strip()))

    for line in lines:
        upper = line.strip().upper()
        matched = False
        for key in section_map:
            if upper.startswith(key):
                flush()
                current_key = key
                current_lines = []
                matched = True
                break
        if not matched and current_key:
            current_lines.append(line)

    flush()
    return sections, section_map


@st.cache_data(show_spinner=False)
def load_patient_data(patient_id: str):
    from tools import get_medication_timeline, get_patient_demographics, get_problem_list
    meds = get_medication_timeline(patient_id)
    demo = get_patient_demographics(patient_id)
    problems = get_problem_list(patient_id)
    return meds, demo, problems


@st.cache_data(show_spinner=False)
def load_cascade_pairs_for_meds(patient_id: str):
    from tools import get_medication_timeline, check_known_cascade_pairs
    meds = get_medication_timeline(patient_id)
    pairs = []
    for i in range(len(meds) - 1):
        r = check_known_cascade_pairs(meds[i]["drug_name"], meds[i+1]["drug_name"])
        pairs.append(r)
    return pairs


# ─── Sidebar ──────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("## 💊 CascadeBreaker")
    st.markdown("*AI-Powered Prescribing Cascade Detection*")
    st.divider()

    patient_id = st.selectbox(
        "Patient",
        ["margaret-001", "robert-chen", "james-wright"],
        format_func=lambda x: {
            "margaret-001":  "Margaret Thompson, 79F — Anticholinergic Cascade",
            "robert-chen":   "Robert Chen, 68M — NSAID / ACE Inhibitor Cascade",
            "james-wright":  "James Wright, 55M — Negative Control (no cascade)",
        }.get(x, x),
        help="Select a demo patient or type a custom ID below"
    )
    custom_id = st.text_input("Custom patient ID", placeholder="or type any FHIR patient ID", label_visibility="collapsed")
    if custom_id.strip():
        patient_id = custom_id.strip()

    st.divider()
    st.markdown("**Mode**")
    mode = st.radio(
        "mode_selector",
        ["🔍 Detective", "🛡️ Guardian", "🔄 What-If", "🔬 Pair Checker", "📊 Cascade Database"],
        label_visibility="collapsed"
    )

    st.divider()

    # Patient card
    try:
        meds, demo, problems = load_patient_data(patient_id)
        st.markdown(f"""
        **{demo.get('name', 'Unknown')}**
        {demo.get('age', '?')} y/o · {demo.get('sex', '?').title()}

        - {len(meds)} active medications
        - {len(problems)} diagnoses
        """)
    except Exception:
        st.caption(f"Patient `{patient_id}` — no local FHIR data")

    st.divider()
    st.caption("Powered by Claude claude-haiku-4-5-20251001 · Anthropic")
    st.caption("Advisory only — not a clinical tool")


# ─── Load base data (graceful fallback for unknown patients) ──────────────────

_patient_load_error = None
try:
    meds, demo, problems = load_patient_data(patient_id)
    cascade_pairs = load_cascade_pairs_for_meds(patient_id)
except Exception as e:
    meds, demo, problems, cascade_pairs = [], {}, [], []
    _patient_load_error = str(e)


# ─── Header ───────────────────────────────────────────────────────────────────

# Pair Checker mode has its own full-page layout — skip the patient header
if mode != "🔬 Pair Checker":
    col_title, col_meta = st.columns([3, 1])
    with col_title:
        st.markdown(f"## 💊 CascadeBreaker — {demo.get('name', patient_id)}")
        st.markdown(
            f"*{demo.get('age','?')}y/o {demo.get('sex','').title()} · "
            f"{len(meds)} medications · {len(problems)} diagnoses · Patient ID: `{patient_id}`*"
        )

    if _patient_load_error:
        st.warning(f"Patient `{patient_id}` not found in local FHIR data. Using margaret-001 demo data is recommended.")
    elif meds:
        with st.expander("Medication Cascade Chain", expanded=True):
            st.markdown(render_chain(meds, cascade_pairs), unsafe_allow_html=True)
            cols = st.columns(len(meds))
            for i, (med, col) in enumerate(zip(meds, cols)):
                with col:
                    st.caption(f"**{med['drug_name']}**")
                    st.caption(f"Since {med['start_date'][:7]}")
                    if med.get('indication') and med['indication'] != 'Not specified':
                        st.caption(f"For: {med['indication'][:50]}")

    st.divider()


# ─── DETECTIVE MODE ───────────────────────────────────────────────────────────

if mode == "🔍 Detective":
    st.markdown("### 🔍 Cascade Detective")
    st.markdown("Full agentic analysis — reads medications, clinical notes, and problem list to detect cascade chains.")

    det_col1, det_col2, det_col3 = st.columns([4, 1, 1])
    with det_col1:
        run_clicked = st.button("▶ Run Cascade Analysis", type="primary", use_container_width=True, key="det_run_btn")
    with det_col2:
        replay_clicked = st.button("⏪ Load Saved", use_container_width=True, key="det_replay_btn",
                                   help="Load the last saved analysis instantly (no API call)")
    with det_col3:
        if st.button("Clear", use_container_width=True, key="det_clear_btn"):
            st.session_state.pop("detective_result", None)
            st.rerun()

    if replay_clicked:
        import json as _json
        _log_path = ROOT / "logs" / "latest_detective.json"
        if _log_path.exists():
            _saved = _json.loads(_log_path.read_text(encoding="utf-8"))
            if _saved.get("patient_id") == patient_id:
                st.session_state["detective_result"] = _saved
                st.success(f"Loaded saved analysis from {_saved.get('timestamp','')[:16]}")
                st.rerun()
            else:
                st.warning(f"Saved analysis is for patient `{_saved.get('patient_id')}`, not `{patient_id}`. Run a fresh analysis first.")
        else:
            st.warning("No saved analysis found. Run the analysis once to create one.")

    if run_clicked:
        with st.status("CascadeBreaker is analyzing patient records...", expanded=True) as det_status:
            log_area = st.empty()
            log_lines = []

            def on_progress(icon, label, summary):
                log_lines.append(f"{icon} **{label}** — {summary}")
                log_area.markdown("\n\n".join(log_lines))

            from cascade_agent import run_detective
            result = run_detective(patient_id, generate_story=True, progress_callback=on_progress)
            st.session_state["detective_result"] = result
            det_status.update(
                label=f"Analysis complete — {result.get('tool_call_count','?')} tool calls in {result.get('runtime_seconds','?')}s",
                state="complete",
                expanded=False,
            )
        st.rerun()

    if "detective_result" not in st.session_state:
        st.info("Click **Run Cascade Analysis** above to start the AI analysis. This takes ~60-90 seconds.")
    else:
        result = st.session_state["detective_result"]

        # Compute cascade drug ratio and economic impact
        from tools import calculate_anticholinergic_burden
        acb = calculate_anticholinergic_burden(patient_id)
        cascade_drug_count = sum(1 for p in cascade_pairs if p.get("match_found"))
        total_drug_count = len(meds)
        cascade_pct = round(cascade_drug_count / total_drug_count * 100) if total_drug_count else 0

        # Economic impact: ~$800/yr per unnecessary cascade drug (prescriptions + visits)
        # Source: polypharmacy cost studies; conservative estimate
        est_annual_cost = cascade_drug_count * 800
        est_visit_cost = cascade_drug_count * 350
        est_total = est_annual_cost + est_visit_cost

        # Metrics row 1
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            cbs = result.get("cbs", {})
            score = cbs.get("score", 0)
            level = cbs.get("level", "UNKNOWN")
            color = "#bf2600" if level == "HIGH" else "#ff8b00" if level == "MODERATE" else "#006644"
            st.markdown(f"""<div class="metric-card">
                <div class="metric-label">Cascade Burden Score</div>
                <div class="metric-value" style="color:{color};">{score}/10</div>
                <div class="metric-sub" style="color:{color};">{level}</div>
            </div>""", unsafe_allow_html=True)
        with c2:
            st.markdown(render_acb(acb["total_acb"], acb["risk_level"]), unsafe_allow_html=True)
        with c3:
            st.markdown(f"""<div class="metric-card">
                <div class="metric-label">Cascade-Suspected Meds</div>
                <div class="metric-value" style="color:#bf2600;">{cascade_drug_count}<span style="font-size:16px;color:#5e6c84;"> / {total_drug_count}</span></div>
                <div class="metric-sub" style="color:#bf2600;">{cascade_pct}% of medications</div>
            </div>""", unsafe_allow_html=True)
        with c4:
            st.markdown(f"""<div class="metric-card">
                <div class="metric-label">Est. Annual Waste</div>
                <div class="metric-value" style="color:#ff8b00;">${est_total:,}</div>
                <div class="metric-sub">unnecessary Rx + visits/yr</div>
            </div>""", unsafe_allow_html=True)

        # CBS breakdown (per-link scoring)
        cbs_breakdown = cbs.get("breakdown", [])
        if cbs_breakdown:
            with st.expander("CBS breakdown — per-link scores", expanded=False):
                sev_labels = {1: "Minor", 2: "Moderate", 3: "Major"}
                rev_labels = {1: "Fully reversible", 2: "Weeks to resolve", 3: "May be permanent"}
                for link in cbs_breakdown:
                    se = link.get("side_effect", "unknown side effect")
                    sev = link.get("severity", 1)
                    rev = link.get("reversibility", 1)
                    ls = link.get("link_score", sev * rev)
                    color = "#bf2600" if ls >= 4 else "#ff8b00" if ls >= 2 else "#006644"
                    st.markdown(
                        f'<div style="background:#f4f5f7;border:1px solid #dfe1e6;border-radius:4px;padding:8px 12px;margin:4px 0;display:flex;justify-content:space-between;align-items:center;">'
                        f'<div><span style="color:#172b4d;font-size:13px;font-weight:500;">{se}</span>'
                        f'<br><span style="color:#5e6c84;font-size:11px;">Severity: {sev_labels.get(sev,sev)} · Reversibility: {rev_labels.get(rev,rev)}</span></div>'
                        f'<span style="color:{color};font-weight:700;font-size:18px;min-width:40px;text-align:right;">{ls}pt</span>'
                        f'</div>',
                        unsafe_allow_html=True
                    )
                st.caption(f"Total: {cbs.get('score',0)}/10 {cbs.get('level','')} — sum of (severity × reversibility) per cascade link")

        # Metrics row 2
        c5, c6 = st.columns(2)
        with c5:
            st.markdown(f"""<div class="metric-card">
                <div class="metric-label">Tool Calls</div>
                <div class="metric-value" style="color:#0052cc;">{result.get("tool_call_count","?")}</div>
                <div class="metric-sub">FHIR queries executed</div>
            </div>""", unsafe_allow_html=True)
        with c6:
            st.markdown(f"""<div class="metric-card">
                <div class="metric-label">Analysis Runtime</div>
                <div class="metric-value" style="color:#0052cc;">{result.get("runtime_seconds","?")}s</div>
                <div class="metric-sub">end-to-end</div>
            </div>""", unsafe_allow_html=True)

        st.divider()

        # SBAR sections
        sbar = result.get("sbar", "")
        sections, section_map = render_sbar_sections(sbar)

        for key, content in sections:
            css_cls, label = section_map[key]
            st.markdown(f'<div class="sbar-section {css_cls}">{label}</div>', unsafe_allow_html=True)
            if key == "SPECIALIST HANDOFF":
                st.markdown('<div class="handoff-box">', unsafe_allow_html=True)
                st.markdown(content)
                st.markdown("</div>", unsafe_allow_html=True)
            else:
                st.markdown(content)

        # Evidence cards per cascade link
        cascade_matches = result.get("cascade_matches", [])
        if cascade_matches:
            st.divider()
            st.markdown("#### Cascade Links — Evidence Cards")
            for m in cascade_matches:
                grade = m.get("evidence_grade", "low").lower()
                conf = m.get("confidence_pct", 50)
                filled = 8 if grade == "high" else 5 if grade == "moderate" else 2
                bar = "█" * filled + "░" * (8 - filled)
                conf_filled = round(conf / 12.5)
                conf_bar = "█" * conf_filled + "░" * (8 - conf_filled)
                color = "#bf2600" if grade == "high" else "#ff8b00" if grade == "moderate" else "#006644"
                conf_color = "#bf2600" if conf >= 85 else "#ff8b00" if conf >= 65 else "#006644"
                days_gap = m.get("days_gap")
                gap_str = f"{days_gap} days between prescriptions" if days_gap is not None else "gap unknown"
                t_start = m.get("trigger_start", "")[:7]
                c_start = m.get("cascade_start", "")[:7]
                date_str = f"{t_start} → {c_start}" if t_start and c_start else ""
                source = m.get("source", "")
                source_short = source[:60] + "…" if len(source) > 60 else source
                pop_risk = m.get("population_risk", "")
                pop_short = pop_risk[:100] + "…" if len(pop_risk) > 100 else pop_risk
                st.markdown(
                    f'<div style="background:#ffffff;border:1px solid #dfe1e6;border-radius:4px;padding:12px 16px;margin:8px 0;box-shadow:0 1px 1px rgba(9,30,66,0.05);">'
                    # Header row: drug names + bars
                    f'<div style="display:flex;align-items:center;gap:8px;margin-bottom:8px;">'
                    f'<span style="color:#172b4d;font-weight:600;font-size:14px;">{m["trigger"].split()[0]}</span>'
                    f'<span style="color:#5e6c84;font-size:16px;">→</span>'
                    f'<span style="color:#172b4d;font-weight:600;font-size:14px;">{m["cascade"].split()[0]}</span>'
                    f'<span style="flex:1"></span>'
                    f'<span style="color:{color};font-family:monospace;font-size:12px;">{bar}&nbsp;<b>{grade.upper()}</b></span>'
                    f'&nbsp;&nbsp;'
                    f'<span style="color:{conf_color};font-family:monospace;font-size:12px;">{conf_bar}&nbsp;<b>{conf}%</b></span>'
                    f'</div>'
                    # Detail row: side effect + temporal gap
                    f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:6px;">'
                    f'<div style="background:#fafbfc;border:1px solid #ebecf0;border-radius:4px;padding:6px 10px;">'
                    f'<div style="color:#5e6c84;font-size:10px;text-transform:uppercase;letter-spacing:0.5px;margin-bottom:2px;">Side Effect</div>'
                    f'<div style="color:#172b4d;font-size:12px;">{m.get("side_effect","—")}</div>'
                    f'</div>'
                    f'<div style="background:#fafbfc;border:1px solid #ebecf0;border-radius:4px;padding:6px 10px;">'
                    f'<div style="color:#5e6c84;font-size:10px;text-transform:uppercase;letter-spacing:0.5px;margin-bottom:2px;">Temporal Gap</div>'
                    f'<div style="color:#172b4d;font-size:12px;">{gap_str}'
                    f'{"<br><span style=\\'color:#5e6c84;font-size:11px;\\'>" + date_str + "</span>" if date_str else ""}'
                    f'</div></div>'
                    f'</div>'
                    # Source row
                    + (f'<div style="background:#fafbfc;border:1px solid #ebecf0;border-radius:4px;padding:6px 10px;margin-bottom:6px;">'
                       f'<span style="color:#5e6c84;font-size:10px;text-transform:uppercase;letter-spacing:0.5px;">Source: </span>'
                       f'<span style="color:#0052cc;font-size:11px;">{source_short}</span>'
                       f'</div>' if source else '')
                    # Population risk row
                    + (f'<div style="color:#5e6c84;font-size:11px;border-top:1px solid #dfe1e6;padding-top:6px;margin-top:4px;">'
                       f'<span style="color:#5e6c84;font-weight:600;">Population: </span>{pop_short}'
                       f'</div>' if pop_short else '')
                    + f'</div>',
                    unsafe_allow_html=True,
                )

        # Population scale banner
        st.divider()
        hospital_cascades = round(cascade_drug_count * 500 * 0.30 * 0.40)
        hospital_cost = round(hospital_cascades * est_total / max(cascade_drug_count, 1))
        st.markdown(
            f'<div style="background:#eae6ff;border:1px solid #c0b6f2;border-radius:4px;padding:16px;margin:10px 0;">'
            f'<div style="color:#403294;font-weight:600;font-size:12px;letter-spacing:0.5px;">POPULATION IMPACT</div>'
            f'<div style="color:#172b4d;margin-top:8px;font-size:14px;">'
            f'In a <b>500-bed hospital</b> with 30% elderly patients, '
            f'CascadeBreaker may prevent an estimated <b style="color:#bf2600;">'
            f'~{hospital_cascades} cascade chains/month</b> — '
            f'saving approximately <b style="color:#ff8b00;">${hospital_cost:,}/year</b> '
            f'in unnecessary medications and avoidable specialist visits.'
            f'</div>'
            f'<div style="color:#5e6c84;font-size:11px;margin-top:6px;">'
            f'Based on 39.4% cascade prevalence in older inpatients (Molist-Brunet et al., Drugs & Aging 2023)</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        # Patient story
        if result.get("patient_story"):
            st.divider()
            st.markdown("#### 📖 Patient Story")
            st.info(result["patient_story"])


# ─── GUARDIAN MODE ────────────────────────────────────────────────────────────

elif mode == "🛡️ Guardian":
    st.markdown("### 🛡️ Guardian Mode")
    st.markdown("Pre-prescription safety check — detects whether a proposed drug would start or extend a cascade.")

    with st.form("guardian_form"):
        col1, col2 = st.columns(2)
        with col1:
            drug = st.text_input("Proposed Drug", value="oxybutynin", placeholder="e.g. oxybutynin")
        with col2:
            indication = st.text_input("Indication", value="urge urinary incontinence", placeholder="e.g. urge incontinence")
        submitted = st.form_submit_button("▶ Check Cascade Risk", type="primary", use_container_width=True)

    if submitted and drug:
        cache_key = f"guardian_{patient_id}_{drug.lower()}_{indication.lower()}"
        if cache_key not in st.session_state:
            with st.spinner(f"Checking if {drug} is safe for this patient... (~45s)"):
                from guardian_agent import run_guardian
                result = run_guardian(
                    patient_id=patient_id,
                    proposed_drug=drug,
                    indication=indication,
                )
                st.session_state[cache_key] = result
                st.session_state["last_guardian_key"] = cache_key

    last_key = st.session_state.get("last_guardian_key")
    if last_key and last_key in st.session_state:
        result = st.session_state[last_key]
        verdict = result.get("verdict", "UNKNOWN")

        # Big verdict badge
        col_v, col_m = st.columns([1, 2])
        with col_v:
            st.markdown(render_verdict(verdict), unsafe_allow_html=True)
        with col_m:
            st.markdown(f"""<div class="metric-card" style="text-align:left;">
                <div class="metric-label">Drug checked</div>
                <div style="font-size:16px;font-weight:600;color:#172b4d;">{result.get('proposed_drug','?')}</div>
                <div class="metric-sub">Indication: {result.get('indication','?')}</div>
                <br>
                <div class="metric-sub">Tool calls: {result.get('tool_call_count','?')} · Runtime: {result.get('runtime_seconds','?')}s</div>
            </div>""", unsafe_allow_html=True)

        st.divider()

        # SBAR
        sbar = result.get("sbar", "")
        sections, section_map = render_sbar_sections(sbar)
        for key, content in sections:
            css_cls, label = section_map[key]
            st.markdown(f'<div class="sbar-section {css_cls}">{label}</div>', unsafe_allow_html=True)
            st.markdown(content)

    # Quick-test buttons
    st.divider()
    st.markdown("**Quick test prompts:**")
    qc1, qc2, qc3 = st.columns(3)
    with qc1:
        st.code("oxybutynin / urge incontinence\n→ Expected: REVIEW URGENTLY", language=None)
    with qc2:
        st.code("ibuprofen / back pain\n→ Expected: REVIEW", language=None)
    with qc3:
        st.code("cholecalciferol / vitamin D deficiency\n→ Expected: OK", language=None)


# ─── WHAT-IF MODE ─────────────────────────────────────────────────────────────

elif mode == "🔄 What-If":
    st.markdown("### 🔄 What-If Deprescribing Analysis")
    st.markdown("Trace what happens if a drug is stopped — which upstream triggers caused it? Which downstream drugs become unnecessary?")

    med_names = [m["drug_name"] for m in meds]
    with st.form("whatif_form"):
        drug_to_stop = st.selectbox("Drug to consider stopping", med_names)
        wi_submitted = st.form_submit_button("▶ Analyze Deprescribing", type="primary", use_container_width=True)

    if wi_submitted and drug_to_stop:
        wi_key = f"whatif_{patient_id}_{drug_to_stop.lower()}"
        if wi_key not in st.session_state:
            with st.spinner(f"Analyzing what happens if {drug_to_stop} is stopped... (~60s)"):
                from whatif_agent import run_whatif
                result = run_whatif(patient_id=patient_id, drug_to_stop=drug_to_stop)
                st.session_state[wi_key] = result
                st.session_state["last_whatif_key"] = wi_key

    last_wi = st.session_state.get("last_whatif_key")
    if last_wi and last_wi in st.session_state:
        result = st.session_state[last_wi]

        # Quick metrics
        c1, c2 = st.columns(2)
        with c1:
            st.markdown(f"""<div class="metric-card">
                <div class="metric-label">Drug Analyzed</div>
                <div class="metric-value" style="color:#ce93d8;font-size:18px;">{result.get('drug_to_stop','?')}</div>
                <div class="metric-sub">{result.get('tool_call_count','?')} tool calls · {result.get('runtime_seconds','?')}s</div>
            </div>""", unsafe_allow_html=True)
        with c2:
            from tools import calculate_anticholinergic_burden, get_medication_timeline, get_cascade_chain_for_drug
            acb_now = calculate_anticholinergic_burden(patient_id)
            chain = get_cascade_chain_for_drug(patient_id, result.get("drug_to_stop", ""))
            from scoring.acb import get_acb_score
            drug_acb = get_acb_score(result.get("drug_to_stop", ""))
            acb_after = max(0, acb_now["total_acb"] - drug_acb)
            level_after = "HIGH" if acb_after >= 4 else "MODERATE" if acb_after >= 3 else "LOW" if acb_after > 0 else "NONE"
            st.markdown(f"""<div class="metric-card">
                <div class="metric-label">ACB Change if Stopped</div>
                <div class="metric-value" style="color:#bf2600;">{acb_now['total_acb']}</div>
                <div class="metric-sub">→ <span style="color:#006644;font-weight:700;">{acb_after} ({level_after})</span> after stopping</div>
            </div>""", unsafe_allow_html=True)

        st.divider()

        # Upstream / downstream quick summary
        as_cascade = chain.get("as_cascade_drug", [])
        as_trigger = chain.get("as_trigger_drug", [])

        if as_cascade:
            st.markdown("**Upstream — was this drug prescribed for a side effect?**")
            for item in as_cascade:
                upstream_drugs = item.get("patient_has_upstream_drug", [])
                if upstream_drugs:
                    st.success(f"YES — likely prescribed because of **{item.get('upstream_trigger_class','')}** side effect: *{item.get('side_effect_it_treated','')}*")

        if as_trigger:
            st.markdown("**Downstream — which drugs might become unnecessary?**")
            for item in as_trigger:
                downstream = item.get("patient_has_downstream_drug", [])
                if downstream:
                    st.warning(f"If stopped → **{', '.join(downstream)}** may become unnecessary (was treating: *{item.get('side_effect','')}*)")

        # Deprescribing benefit timeline
        st.divider()
        st.markdown("#### Deprescribing Benefit Timeline")
        st.caption("Expected clinical milestones if this drug is safely stopped:")

        drug_lower = result.get("drug_to_stop", "").lower()
        timeline = _get_deprescribing_timeline(drug_lower, chain)
        if timeline:
            tl_html = '<div style="position:relative;padding-left:24px;">'
            for i, step in enumerate(timeline):
                dot_color = "#bf2600" if i == 0 else "#ff8b00" if i < 2 else "#006644" if i == len(timeline)-1 else "#0052cc"
                line = "" if i == len(timeline)-1 else '<div style="position:absolute;left:7px;top:20px;width:2px;height:40px;background:#333;"></div>'
                tl_html += (
                    f'<div style="position:relative;margin-bottom:16px;">'
                    f'<div style="position:absolute;left:-24px;top:2px;width:14px;height:14px;border-radius:50%;background:{dot_color};"></div>'
                    f'{line}'
                    f'<span style="color:{dot_color};font-weight:700;font-size:12px;">Week {step["week"]}</span>'
                    f'<br><span style="color:#5e6c84;font-size:13px;">{step["milestone"]}</span>'
                    f'</div>'
                )
            tl_html += "</div>"
            st.markdown(tl_html, unsafe_allow_html=True)
        else:
            st.info("Run the What-If analysis above to see the deprescribing timeline.")

        st.divider()

        # Full analysis
        st.markdown("#### Full Deprescribing Analysis")
        analysis = result.get("analysis", "")
        sections, section_map = render_sbar_sections(analysis)
        if sections:
            for key, content in sections:
                css_cls, label = section_map[key]
                st.markdown(f'<div class="sbar-section {css_cls}">{label}</div>', unsafe_allow_html=True)
                st.markdown(content)
        else:
            st.markdown(analysis)


# ─── PAIR CHECKER ────────────────────────────────────────────────────────────

elif mode == "🔬 Pair Checker":
    st.markdown("## 🔬 Instant Cascade Pair Checker")
    st.markdown("Type any two drug names or classes — instantly see if they form a known prescribing cascade. No AI call needed.")

    pc1, pc2 = st.columns(2)
    with pc1:
        drug_a = st.text_input("Drug A (potential trigger)", placeholder="e.g. amlodipine, NSAID, metformin, lisinopril")
    with pc2:
        drug_b = st.text_input("Drug B (potential cascade)", placeholder="e.g. furosemide, oxybutynin, B12 supplement")

    if drug_a.strip() and drug_b.strip():
        from tools import check_known_cascade_pairs
        result = check_known_cascade_pairs(drug_a.strip(), drug_b.strip())
        result_rev = check_known_cascade_pairs(drug_b.strip(), drug_a.strip())

        # Pick the better match (forward or reverse)
        if not result.get("match_found") and result_rev.get("match_found"):
            result = result_rev
            drug_a, drug_b = drug_b, drug_a

        if result.get("match_found"):
            grade = result.get("evidence_grade", "").lower()
            color = "#bf2600" if grade == "high" else "#ff8b00" if grade == "moderate" else "#006644"
            grade_badge = f'<span style="background:{color};color:white;padding:4px 12px;border-radius:6px;font-weight:700;font-size:14px;">{grade.upper()} EVIDENCE</span>'

            st.markdown("")
            st.markdown(f'### ⚠️ CASCADE DETECTED', unsafe_allow_html=False)
            st.markdown(f'{grade_badge}', unsafe_allow_html=True)
            st.markdown("")

            # Visual chain
            bg_a, fg_a = drug_color(drug_a)
            bg_b, fg_b = drug_color(drug_b)
            chain_html = f"""
            <div class="chain-container" style="justify-content:center;gap:20px;">
                <div class="drug-pill" style="background:{bg_a};color:{fg_a};font-size:16px;padding:14px 24px;">
                    {drug_a}
                    <div class="drug-pill-sub">{result.get("trigger_class","")}</div>
                </div>
                <div class="chain-arrow" style="min-width:120px;">
                    <div class="effect" style="font-size:12px;color:#5e6c84;max-width:120px;">{result.get("side_effect","")}</div>
                    <div class="arrow-sym" style="color:#bf2600;font-size:28px;">&#8594;</div>
                    <div class="grade-high" style="font-size:11px;">PRESCRIBING CASCADE</div>
                </div>
                <div class="drug-pill" style="background:{bg_b};color:{fg_b};font-size:16px;padding:14px 24px;">
                    {drug_b}
                    <div class="drug-pill-sub">{result.get("cascade_class","")}</div>
                </div>
            </div>"""
            st.markdown(chain_html, unsafe_allow_html=True)

            # Details
            det1, det2 = st.columns(2)
            with det1:
                st.markdown(f"""<div class="metric-card" style="text-align:left;">
                    <div class="metric-label">Side Effect Causing Cascade</div>
                    <div style="font-size:16px;color:#bf2600;font-weight:600;margin-top:6px;">{result.get("side_effect","")}</div>
                </div>""", unsafe_allow_html=True)
            with det2:
                st.markdown(f"""<div class="metric-card" style="text-align:left;">
                    <div class="metric-label">Population Risk</div>
                    <div style="font-size:13px;color:#5e6c84;margin-top:6px;">{result.get("population_risk","Not specified")}</div>
                </div>""", unsafe_allow_html=True)

            st.markdown(f"**Source:** {result.get('source','')}")
            if result.get("note"):
                st.error(result["note"])

        else:
            st.markdown("")
            st.success(f"**No known cascade** between `{drug_a}` and `{drug_b}` in the database.")
            st.markdown("This does **not** mean it's safe — novel cascades exist outside published literature. Use Detective mode for full AI analysis.")

    else:
        st.markdown("")
        st.markdown("**Try these examples:**")
        ex1, ex2, ex3, ex4 = st.columns(4)
        with ex1:
            st.code("amlodipine\n→ furosemide\n(HIGH)", language=None)
        with ex2:
            st.code("oxybutynin\n→ donepezil\n(MODERATE)", language=None)
        with ex3:
            st.code("metformin\n→ B12 supplement\n(MODERATE)", language=None)
        with ex4:
            st.code("NSAID\n→ antihypertensive\n(HIGH)", language=None)

    st.divider()
    st.markdown("**Check against a full patient med list:**")
    custom_meds = st.text_input(
        "Enter comma-separated drugs to scan all pairs",
        placeholder="e.g. amlodipine, furosemide, oxybutynin, donepezil",
    )
    if custom_meds.strip():
        drug_list = [d.strip() for d in custom_meds.split(",") if d.strip()]
        if len(drug_list) >= 2:
            from tools import check_known_cascade_pairs
            found_any = False
            for i in range(len(drug_list)):
                for j in range(i + 1, len(drug_list)):
                    r = check_known_cascade_pairs(drug_list[i], drug_list[j])
                    if not r.get("match_found"):
                        r = check_known_cascade_pairs(drug_list[j], drug_list[i])
                        if r.get("match_found"):
                            drug_list[i], drug_list[j] = drug_list[j], drug_list[i]
                    if r.get("match_found"):
                        found_any = True
                        grade = r.get("evidence_grade", "").lower()
                        color = "#bf2600" if grade == "high" else "#ff8b00"
                        st.markdown(
                            f'<span style="color:{color};font-weight:700;">⚠ {drug_list[i]} → {drug_list[j]}</span>'
                            f' — {r.get("side_effect","")} ({grade.upper()})',
                            unsafe_allow_html=True,
                        )
            if not found_any:
                st.success("No known cascade pairs found among those drugs.")
        else:
            st.caption("Enter at least 2 drugs.")


# ─── CASCADE DATABASE ─────────────────────────────────────────────────────────

elif mode == "📊 Cascade Database":
    st.markdown("### 📊 Cascade Pairs Database")
    st.markdown(f"**{40} documented prescribing cascade pairs** from published pharmacological literature.")

    import json as _json
    pairs = _json.loads((ROOT / "data" / "cascade_pairs.json").read_text(encoding="utf-8"))

    # Filters
    cf1, cf2 = st.columns(2)
    with cf1:
        grade_filter = st.multiselect(
            "Evidence grade",
            ["high", "moderate", "low"],
            default=["high", "moderate", "low"]
        )
    with cf2:
        search = st.text_input("Search drug or class", placeholder="e.g. NSAID, oxybutynin, furosemide")

    filtered = [
        p for p in pairs
        if p.get("evidence_grade","").lower() in grade_filter
        and (not search or any(
            search.lower() in str(p.get(f,"")).lower()
            for f in ["trigger_class","cascade_class","trigger_drugs","cascade_drugs","side_effect"]
        ))
    ]

    st.markdown(f"*Showing {len(filtered)} of {len(pairs)} pairs*")

    for p in filtered:
        grade = p.get("evidence_grade","").lower()
        color = "#bf2600" if grade == "high" else "#ff8b00" if grade == "moderate" else "#5e6c84"
        grade_badge = f'<span style="background:{color};color:white;padding:2px 8px;border-radius:4px;font-size:11px;font-weight:700;">{grade.upper()}</span>'

        with st.expander(
            f"{p.get('trigger_class','?')} → {p.get('cascade_class','?')}  |  {p.get('side_effect','?')[:60]}"
        ):
            st.markdown(f"{grade_badge}", unsafe_allow_html=True)

            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**Trigger drugs**")
                st.markdown(", ".join(f"`{d}`" for d in p.get("trigger_drugs",[])))
            with c2:
                st.markdown("**Cascade drugs**")
                st.markdown(", ".join(f"`{d}`" for d in p.get("cascade_drugs",[])))

            st.markdown(f"**Side effect:** {p.get('side_effect','')}")
            st.markdown(f"**Population risk:** {p.get('population_risk','')}")
            st.caption(f"Source: {p.get('source','')}")
            if p.get("note"):
                st.warning(p["note"])
