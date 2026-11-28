
from unittest.mock import patch

import app.memory_tool as memory
import app.research_graph as research
import pytest


# ==================================================
# TEST DATA
# ==================================================

QUERY = "Impact of AI on agriculture"

SESSION_A = "phase9-session-a"
SESSION_B = "phase9-session-b"

MOCK_URL = "https://example.com/ai-agriculture"


# ==================================================
# TEST DATABASE FIXTURE
# ==================================================

@pytest.fixture(autouse=True)
def isolated_memory_db(tmp_path, monkeypatch):
    """Give every test its own temporary SQLite database."""

    test_database = tmp_path / "phase9_test.db"

    monkeypatch.setattr(
        memory,
        "DATABASE_PATH",
        test_database
    )

    memory.create_memory_table()


# ==================================================
# MOCK EXTERNAL SERVICES
# ==================================================

def mock_search_web(query, max_results=5):
    return [
        {
            "title": "AI in Agriculture",
            "url": MOCK_URL,
            "content": "AI can help monitor crop health.",
            "published_date": "2026-01-01",
            "score": 0.95,
            "content_source": "search_snippet",
            "page_read_success": False,
            "content_type": None
        }
    ]


def mock_read_webpage(url):
    return {
        "success": True,
        "url": url,
        "content_type": "html",
        "content": (
            "Detailed content: AI systems can analyse "
            "agricultural images to identify crop health issues."
        ),
        "error": None
    }


def mock_select_tools(**kwargs):
    return {
        "selected_tools": [
            "page_reader",
            "fact_checker"
        ],
        "search_queries": [],
        "urls_to_read": [MOCK_URL],
        "claims_to_verify": [
            "AI can help farmers monitor crop health."
        ],
        "reasoning": "Use the page reader and fact checker."
    }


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
        "explanation": "The supplied mock evidence supports the claim.",
        "evidence_summary": "Evidence mentions crop monitoring.",
        "limitations": "Only mock sources were used.",
        "sources": [],
        "relevant_sources": [],
        "relevant_source_numbers": [1]
    }


# ==================================================
# TEST 1: MEMORY PERSISTENCE AND SESSION ISOLATION
# ==================================================

def test_memory():

    print("\n===== TEST 1: MEMORY =====")

    # First save.
    saved = memory.save_finding(
        query=QUERY,
        title="AI Agriculture",
        url=MOCK_URL,
        content="AI helps monitor crop health.",
        session_id=SESSION_A
    )

    assert saved is True

    count_after_first_save = memory.count_findings(
        QUERY,
        SESSION_A
    )

    assert count_after_first_save == 1

    # Duplicate should update the existing record,
    # not create a second database row.
    duplicate = memory.save_finding(
        query=QUERY,
        title="AI Agriculture",
        url=MOCK_URL,
        content="Duplicate finding.",
        session_id=SESSION_A
    )

    assert duplicate is True

    count_after_duplicate = memory.count_findings(
        QUERY,
        SESSION_A
    )

    assert count_after_duplicate == count_after_first_save

    # Original non-empty content should be preserved
    # when a duplicate snippet is saved.
    findings_after_duplicate = memory.get_findings(
        QUERY,
        session_id=SESSION_A
    )

    assert len(findings_after_duplicate) == 1

    assert (
        findings_after_duplicate[0]["content"]
        == "AI helps monitor crop health."
    )

    # Same URL can be saved in a different session.
    saved_other_session = memory.save_finding(
        query=QUERY,
        title="AI Agriculture",
        url=MOCK_URL,
        content="Finding from another session.",
        session_id=SESSION_B
    )

    assert saved_other_session is True

    findings_a = memory.get_findings(
        QUERY,
        session_id=SESSION_A
    )

    findings_b = memory.get_findings(
        QUERY,
        session_id=SESSION_B
    )

    assert len(findings_a) == 1
    assert len(findings_b) == 1

    assert (
        findings_a[0]["content"]
        == "AI helps monitor crop health."
    )

    assert (
        findings_b[0]["content"]
        == "Finding from another session."
    )

    assert memory.count_findings(
        QUERY,
        SESSION_A
    ) == 1

    assert memory.count_findings(
        QUERY,
        SESSION_B
    ) == 1

    print("Persistence: PASSED")
    print("Duplicate prevention: PASSED")
    print("Duplicate update behaviour: PASSED")
    print("Session isolation: PASSED")


# ==================================================
# TEST 2: EXECUTOR WITH MOCKED EXTERNAL SERVICES
# ==================================================

def test_tool_executor():

    print("\n===== TEST 2: TOOL EXECUTOR =====")

    state = {
        "query": QUERY,
        "session_id": "phase9-executor-session",
        "research_plan": "Research AI in agriculture.",
        "search_queries": ["AI applications in agriculture"],
        "findings": [],
        "iteration": 0,
        "research_complete": False,
        "final_report": "",
        "evaluation_reasoning": "",
        "missing_information": "",
        "selected_tools": ["web_search"],
        "selected_search_queries": [
            "AI applications in agriculture"
        ],
        "tool_selection_reasoning": "Search for evidence.",
        "claims_to_verify": [],
        "fact_check_results": [],
        "api_limit_reached": False,
        "api_limit_error": ""
    }

    with (
        patch.object(
            research,
            "search_web",
            side_effect=mock_search_web
        ),
        patch.object(
            research,
            "read_webpage",
            side_effect=mock_read_webpage
        ),
        patch.object(
            research,
            "select_tools",
            side_effect=mock_select_tools
        ),
        patch.object(
            research,
            "fact_check_claim",
            side_effect=mock_fact_check_claim
        )
    ):

        result = research.tool_executor_node(state)

    # Check iteration.
    assert result["iteration"] == 1

    # Check findings.
    assert len(result["findings"]) == 1

    # Check Page Reader extraction.
    finding = result["findings"][0]

    assert "Detailed content" in finding["content"]
    assert finding["content_source"] == "page_reader"
    assert finding["page_read_success"] is True
    assert finding["content_type"] == "html"

    # Check Fact Checker.
    assert len(result["fact_check_results"]) == 1

    fact_result = result["fact_check_results"][0]

    assert fact_result["verdict"] == "Verified"
    assert fact_result["confidence"] == 90
    assert fact_result["status"] == "completed"

    # Check API-limit state remains unchanged.
    assert result["api_limit_reached"] is False
    assert result["api_limit_error"] == ""

    # Check SQLite memory.
    stored = memory.get_findings(
        QUERY,
        session_id="phase9-executor-session"
    )

    assert len(stored) == 1

    assert stored[0]["content_source"] == "page_reader"
    assert stored[0]["page_read_success"] is True
    assert stored[0]["content_type"] == "html"

    assert memory.count_pages_read(
        QUERY,
        session_id="phase9-executor-session"
    ) == 1

    print("Web search execution: PASSED")
    print("Page Reader execution: PASSED")
    print("Page Reader metadata: PASSED")
    print("Memory saving: PASSED")
    print("Fact Checker execution: PASSED")
    print("Fact Checker status: PASSED")
    print("Executor state update: PASSED")


# ==================================================
# TEST 3: REPORT NODE INTEGRATION
# ==================================================

def test_report_node():

    print("\n===== TEST 3: REPORT NODE =====")

    state = {
        "query": QUERY,
        "research_plan": "Research AI applications.",
        "findings": [],
        "fact_check_results": [],
        "evaluation_reasoning": "Evidence evaluated.",
        "missing_information": "",
        "iteration": 1,
        "evaluator_status": "completed"
    }

    expected_report = (
        "# AI in Agriculture\n\n"
        "This is a mocked research report."
    )

    with patch.object(
        research,
        "generate_report",
        return_value=expected_report
    ) as mock_generator:

        result = research.report_node(state)

    assert result["final_report"] == expected_report

    mock_generator.assert_called_once_with(state)

    print("Report generator connection: PASSED")
    print("Final report state: PASSED")


# ==================================================
# TEST 4: GRAPH COMPILATION
# ==================================================

def test_graph():

    print("\n===== TEST 4: LANGGRAPH =====")

    graph = research.research_graph

    diagram = graph.get_graph().draw_ascii()

    assert "planner" in diagram
    assert "tool_selector" in diagram
    assert "tool_executor" in diagram
    assert "evaluator" in diagram
    assert "report" in diagram

    print("Graph compilation: PASSED")
    print("All workflow nodes present: PASSED")


# ==================================================
# TEST 5: FACT-CHECK API LIMIT HANDLING
# ==================================================

def test_fact_checker_api_limit():

    print("\n===== TEST 5: API LIMIT HANDLING =====")

    state = {
        "query": QUERY,
        "session_id": "phase9-api-limit-session",
        "research_plan": "Research AI in agriculture.",
        "search_queries": [],
        "findings": [
            {
                "title": "AI Agriculture",
                "url": MOCK_URL,
                "content": "AI can help farmers monitor crop health."
            }
        ],
        "iteration": 0,
        "selected_tools": [],
        "selected_search_queries": [],
        "claims_to_verify": [
            "AI can help farmers monitor crop health.",
            "AI can identify crop diseases."
        ],
        "fact_check_results": [],
        "api_limit_reached": False,
        "api_limit_error": ""
    }

    api_error = RuntimeError(
        "Sarvam assessment failed: "
        "Error code: 429 - Rate limit exceeded"
    )

    with patch.object(
        research,
        "fact_check_claim",
        side_effect=api_error
    ) as mock_checker:

        with patch.object(
            research,
            "select_tools",
            return_value={
                "selected_tools": ["fact_checker"],
                "search_queries": [],
                "urls_to_read": [],
                "claims_to_verify": []
            }
        ):

            result = research.tool_executor_node(state)

    # First claim should fail with an explicit failed status.
    assert len(result["fact_check_results"]) == 2

    failed_result = result["fact_check_results"][0]

    assert failed_result["status"] == "failed"
    assert failed_result["verdict"] == "Not assessed"
    assert failed_result["confidence"] is None

    # Second claim should not be sent after the rate limit.
    skipped_result = result["fact_check_results"][1]

    assert skipped_result["status"] == "not_attempted"
    assert skipped_result["verdict"] == "Not assessed"
    assert skipped_result["confidence"] is None

    # Only one Fact Checker call should have occurred.
    assert mock_checker.call_count == 1

    assert result["api_limit_reached"] is True
    assert "429" in result["api_limit_error"]

    print("Rate-limit detection: PASSED")
    print("Failed assessment status: PASSED")
    print("Not-attempted status: PASSED")
    print("No repeated API calls: PASSED")


# ==================================================
# TEST 6: EVALUATOR SKIPS API CALL AFTER RATE LIMIT
# ==================================================

def test_evaluator_skips_after_api_limit():

    print("\n===== TEST 6: EVALUATOR API-LIMIT SAFEGUARD =====")

    state = {
        "query": QUERY,
        "research_plan": "Research AI in agriculture.",
        "findings": [],
        "fact_check_results": [],
        "iteration": 1,
        "api_limit_reached": True,
        "api_limit_error": "Sarvam 429 rate limit"
    }

    with patch.object(
        research,
        "invoke_json"
    ) as mock_llm:

        result = research.evaluator_node(state)

    # Evaluator must not call the model.
    mock_llm.assert_not_called()

    assert result["research_complete"] is True
    assert result["search_queries"] == []
    assert result["evaluator_status"] == "skipped_api_limit"

    print("Evaluator API call skipped: PASSED")
    print("Research stopped safely: PASSED")


# ==================================================
# MAIN TEST RUNNER
# ==================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
