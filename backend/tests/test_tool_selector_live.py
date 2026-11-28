
from app.tool_selector import select_tools


if __name__ == "__main__":

    print("\n===== LIVE TOOL SELECTOR TEST =====")

    result = select_tools(
        query="Impact of AI on agriculture",
        planned_search_queries=[
            "AI applications in agriculture",
            "AI crop monitoring technologies",
            "AI in precision farming"
        ],
        available_urls=[],
        findings_summary="",
        memory_available=False,
        iteration=1
    )

    print("\nSelected tools:")
    print(result["selected_tools"])

    print("\nSelected search queries:")
    print(result["search_queries"])

    print("\nReasoning:")
    print(result["reasoning"])

    # Make sure the AI did not silently use fallback.
    if result.get("used_fallback"):
        raise RuntimeError(
            "AI selector failed. Fallback was used instead."
        )

    assert "web_search" in result["selected_tools"], (
        "Expected web_search to be selected."
    )

    assert len(result["search_queries"]) > 0, (
        "Expected at least one search query."
    )

    print("\nACTUAL AI TOOL SELECTOR TEST PASSED!")
