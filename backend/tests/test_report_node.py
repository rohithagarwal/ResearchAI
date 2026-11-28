from unittest.mock import patch
from app.research_graph import report_node

mock_state = {
    "query": "Impact of AI on agriculture",
    "research_plan": "Study AI applications in farming.",
    "findings": [],
    "fact_check_results": [],
    "evaluation_reasoning": "Evidence collection completed.",
    "missing_information": "",
    "iteration": 1
}

with patch(
    "app.research_graph.generate_report",
    return_value="# AI in Agriculture\n\nTest report."
) as mock_generator:

    result = report_node(mock_state)

    assert "final_report" in result
    assert result["final_report"].startswith("# AI in Agriculture")
    mock_generator.assert_called_once_with(mock_state)

print("REPORT NODE INTEGRATION TEST PASSED!")