"""Verify MCP server starts and lists all 9 tools."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ["LOCAL_MODE"] = "true"


def test_mcp_server_has_nine_tools():
    from mcp_server import mcp
    tools = mcp._tool_manager.list_tools()
    tool_names = [t.name for t in tools]
    assert len(tool_names) == 9, f"Expected 9 tools, got {len(tool_names)}: {tool_names}"


def test_mcp_server_tool_names():
    from mcp_server import mcp
    tools = mcp._tool_manager.list_tools()
    tool_names = [t.name for t in tools]
    expected = [
        "tool_get_medication_timeline",
        "tool_get_clinical_notes",
        "tool_get_problem_list",
        "tool_get_lab_timeline",
        "tool_get_encounter_history",
        "tool_calculate_anticholinergic_burden",
        "tool_check_known_cascade_pairs",
        "tool_get_patient_demographics",
        "tool_get_cascade_chain_for_drug",
    ]
    for name in expected:
        assert name in tool_names, f"Missing tool: {name}"


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
