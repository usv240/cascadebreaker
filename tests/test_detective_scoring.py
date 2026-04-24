"""Tests for Detective grounding/scoring helpers."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ["LOCAL_MODE"] = "true"

from cascade_agent import _build_cbs_links
from scoring.cascade_burden import calculate_cbs


def test_cbs_prefers_structured_matches_over_incidental_text_mentions():
    cascade_matches = [
        {"side_effect": "peripheral edema / ankle swelling"},
        {"side_effect": "urinary frequency / urge incontinence"},
        {"side_effect": "drug-induced cognitive impairment / confusion / memory loss"},
    ]
    sbar = (
        "SITUATION\n"
        "Three-link cascade detected.\n\n"
        "RECOMMENDATION\n"
        "Could the team also review depression screening if symptoms persist?"
    )

    links = _build_cbs_links(cascade_matches, sbar)
    cbs = calculate_cbs(links)

    assert len(links) == 3, f"Expected 3 structured links, got {links}"
    assert cbs["score"] == 9, f"Expected CBS 9, got {cbs}"


def test_cbs_falls_back_to_text_inference_when_no_structured_matches():
    sbar = (
        "SITUATION\n"
        "Possible cascade with peripheral edema followed by urinary frequency."
    )

    links = _build_cbs_links([], sbar)

    assert any("peripheral edema" in link["side_effect"] for link in links)
    assert any("urinary frequency" in link["side_effect"] for link in links)
