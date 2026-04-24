"""Anthropic API tool definitions matching tools.py functions."""

TOOL_SCHEMAS = [
    {
        "name": "get_medication_timeline",
        "description": "Get all medications for a patient sorted chronologically. Returns drug names, start dates, indications, and status.",
        "input_schema": {
            "type": "object",
            "properties": {
                "patient_id": {"type": "string", "description": "The FHIR patient ID"}
            },
            "required": ["patient_id"],
        },
    },
    {
        "name": "get_clinical_notes",
        "description": "Get all clinical notes (nursing notes, physician notes) for a patient sorted by date. The note text contains free-text clinical observations critical for cascade detection.",
        "input_schema": {
            "type": "object",
            "properties": {
                "patient_id": {"type": "string", "description": "The FHIR patient ID"}
            },
            "required": ["patient_id"],
        },
    },
    {
        "name": "get_problem_list",
        "description": "Get all diagnoses and conditions for a patient with onset dates. Useful for comparing when a condition was diagnosed vs when a triggering drug was started.",
        "input_schema": {
            "type": "object",
            "properties": {
                "patient_id": {"type": "string", "description": "The FHIR patient ID"}
            },
            "required": ["patient_id"],
        },
    },
    {
        "name": "get_lab_timeline",
        "description": "Get recent lab results for a patient. Useful for detecting biochemical cascade effects (e.g., hypokalemia from diuretics).",
        "input_schema": {
            "type": "object",
            "properties": {
                "patient_id": {"type": "string", "description": "The FHIR patient ID"}
            },
            "required": ["patient_id"],
        },
    },
    {
        "name": "get_encounter_history",
        "description": "Get recent encounter/visit history for a patient. Helps identify ER visits or specialist referrals that may be cascade-related.",
        "input_schema": {
            "type": "object",
            "properties": {
                "patient_id": {"type": "string", "description": "The FHIR patient ID"}
            },
            "required": ["patient_id"],
        },
    },
    {
        "name": "calculate_anticholinergic_burden",
        "description": "Calculate the Anticholinergic Cognitive Burden (ACB) score for a patient's current medications. ACB >= 3 indicates high risk for cognitive impairment in adults over 65.",
        "input_schema": {
            "type": "object",
            "properties": {
                "patient_id": {"type": "string", "description": "The FHIR patient ID"}
            },
            "required": ["patient_id"],
        },
    },
    {
        "name": "check_known_cascade_pairs",
        "description": "Check whether two drugs form a known prescribing cascade pair from published literature. drug_a is the suspected trigger; drug_b is the suspected cascade drug.",
        "input_schema": {
            "type": "object",
            "properties": {
                "drug_a": {"type": "string", "description": "The suspected trigger drug name"},
                "drug_b": {"type": "string", "description": "The suspected cascade drug name"},
            },
            "required": ["drug_a", "drug_b"],
        },
    },
    {
        "name": "get_patient_demographics",
        "description": "Get patient name, age, sex, and date of birth. Required for Patient Story generation and age-appropriate risk thresholds.",
        "input_schema": {
            "type": "object",
            "properties": {
                "patient_id": {"type": "string", "description": "The FHIR patient ID"}
            },
            "required": ["patient_id"],
        },
    },
    {
        "name": "get_cascade_chain_for_drug",
        "description": "For a given drug, find all known prescribing cascade pairs where it appears as either the trigger drug or the cascade-result drug relative to the patient's current medication list. Useful for what-if and deprescribing analysis.",
        "input_schema": {
            "type": "object",
            "properties": {
                "patient_id": {"type": "string", "description": "The FHIR patient ID"},
                "drug_name": {"type": "string", "description": "The drug to inspect in the patient's cascade chain"},
            },
            "required": ["patient_id", "drug_name"],
        },
    },
]
