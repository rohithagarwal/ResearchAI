from app.research_graph import tool_executor_node

test_state = {
    "query": "Impact of AI on agriculture",
    "session_id": "executor-test-001",
    "research_plan": "Research AI applications in agriculture.",
    "search_queries": [
        "AI applications in agriculture"
    ],
    "findings": [],
    "iteration": 0,
    "research_complete": False,
    "final_report": "",
    "evaluation_reasoning": "",
    "missing_information": [],
    "selected_tools": ["web_search"],
    "selected_search_queries": [
        "AI applications in agriculture"
    ],
    "tool_selection_reasoning": "Testing autonomous web search."
}

result = tool_executor_node(test_state)

print("\n===== TOOL EXECUTOR TEST =====")
print("Iteration:", result["iteration"])
print("Number of findings:", len(result["findings"]))

for finding in result["findings"][:3]:
    print("\nTitle:", finding.get("title"))
    print("URL:", finding.get("url"))

assert result["iteration"] == 1
assert len(result["findings"]) > 0

print("\nTOOL EXECUTOR TEST PASSED!")