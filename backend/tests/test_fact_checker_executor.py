
from unittest.mock import patch

import pytest

import app.memory_tool as memory
import app.research_graph as research_graph_module


# ==================================================
# TEST DATABASE
# ==================================================

@pytest.fixture
def isolated_memory_db(tmp_path, monkeypatch):

    test_database = tmp_path / "fact_checker_executor_test.db"

    monkeypatch.setattr(
        memory,
        "DATABASE_PATH",
        test_database
    )

    memory.create_memory_table()


# ==================================================
# MOCK RESEARCH FINDINGS
# ==================================================

mock_findings = [
    {
        "title": "AI in Agriculture",
        "url": "https://example.com/agriculture",
        "content": (
            "Artificial intelligence can help farmers "
            "monitor crops, detect diseases and improve "
            "agricultural decision-making."
        ),
        "published_date": "2026-01-01"
    },
    {
        "title": "AI Crop Monitoring",
        "url": "https://example.com/crop-monitoring",
        "content": (
            "Computer vision systems can identify crop "
            "health problems using agricultural images."
        ),
        "published_date": "2026-01-02"
    }
]


# ==================================================
# MOCK TOOL SELECTOR
# ==================================================

def mock_select_tools(**kwargs):

    return {
        "selected_tools": ["fact_checker"],
        "search_queries": [],
        "urls_to_read": [],
        "claims_to_verify": [
            "AI can help farmers monitor crop health."
        ],
        "reasoning": (
            "Existing findings are available. "
            "Check the claim against them."
        ),
        "used_fallback": False
    }


# ==================================================
# MOCK FACT CHECKER
# ==================================================

def mock_fact_check_claim(
    claim,
    existing_findings=None,
    search_if_needed=True,
    max_sources=8
):

    assert existing_findings
    assert search_if_needed is False

    return {
        "claim": claim,
        "verdict": "Verified",
        "confidence": 90,
        "explanation": "Mock evidence supports the claim.",
        "evidence_summary": "Mock agricultural evidence.",
        "limitations": "Mock sources only.",
        "relevant_source_numbers": [1, 2]
    }


# ==================================================
# TEST STATE
# ==================================================

def create_test_state():

    return {
        "query": "Impact of AI on agriculture",
        "session_id": "fact-check-executor-test",
        "research_plan": "Research AI applications in agriculture.",
        "search_queries": [],
        "findings": mock_findings.copy(),
        "iteration": 0,
        "research_complete": False,
        "final_report": "",
        "evaluation_reasoning": "",
        "missing_information": "",
        "selected_tools": [],
        "selected_search_queries": [],
        "tool_selection_reasoning": "Controlled executor test.",
        "claims_to_verify": [],
        "fact_check_results": [],
        "api_limit_reached": False,
        "api_limit_error": ""
    }


# ==================================================
# TEST 1: FACT CHECKER EXECUTOR
# ==================================================

def test_fact_checker_executor(
    isolated_memory_db
):

    print("\n===== FACT CHECKER EXECUTOR TEST =====")

    test_state = create_test_state()

    with (
        patch.object(
            research_graph_module,
            "select_tools",
            side_effect=mock_select_tools
        ),
        patch.object(
            research_graph_module,
            "fact_check_claim",
            side_effect=mock_fact_check_claim
        )
    ):

        result = research_graph_module.tool_executor_node(
            test_state
        )

    assert result["iteration"] == 1

    assert len(result["findings"]) == 2

    assert len(result["fact_check_results"]) == 1

    checked_claim = result["fact_check_results"][0]

    assert checked_claim["claim"] == (
        "AI can help farmers monitor crop health."
    )

    assert checked_claim["verdict"] == "Verified"
    assert checked_claim["confidence"] == 90
    assert checked_claim["status"] == "completed"

    assert result["api_limit_reached"] is False

    print("Iteration update: PASSED")
    print("Finding preservation: PASSED")
    print("Fact Checker execution: PASSED")
    print("Fact Checker result: PASSED")
    print("API-limit state: PASSED")


# ==================================================
# TEST 2: API LIMIT HANDLING
# ==================================================

def test_fact_checker_executor_api_limit(
    isolated_memory_db
):

    print("\n===== FACT CHECKER API LIMIT TEST =====")

    test_state = create_test_state()

    test_state["claims_to_verify"] = [
        "AI can help farmers monitor crop health.",
        "AI can identify crop diseases."
    ]

    api_error = RuntimeError(
        "Sarvam assessment failed: "
        "Error code: 429 - Rate limit exceeded"
    )

    with (
        patch.object(
            research_graph_module,
            "select_tools",
            side_effect=mock_select_tools
        ),
        patch.object(
            research_graph_module,
            "fact_check_claim",
            side_effect=api_error
        ) as mock_checker
    ):

        result = research_graph_module.tool_executor_node(
            test_state
        )

    assert result["api_limit_reached"] is True

    assert len(result["fact_check_results"]) == 2

    failed = result["fact_check_results"][0]
    skipped = result["fact_check_results"][1]

    assert failed["verdict"] == "Not assessed"
    assert failed["confidence"] is None
    assert failed["status"] == "failed"

    assert skipped["verdict"] == "Not assessed"
    assert skipped["confidence"] is None
    assert skipped["status"] == "not_attempted"

    # Only the first claim should be attempted.
    assert mock_checker.call_count == 1

    print("API-limit detection: PASSED")
    print("Failed assessment handling: PASSED")
    print("Skipped assessment handling: PASSED")
    print("No repeated API requests: PASSED")
