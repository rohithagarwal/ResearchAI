
from unittest.mock import patch

import app.fact_checker as fact_checker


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
# MOCK ASSESSMENT
# ==================================================

def mock_assessment():

    return {
        "verdict": "Verified",
        "confidence": 90,
        "explanation": (
            "The supplied evidence supports the claim."
        ),
        "evidence_summary": (
            "The sources discuss crop monitoring "
            "and agricultural AI."
        ),
        "limitations": (
            "Only supplied mock sources were used."
        ),
        "relevant_source_numbers": [1, 2]
    }


# ==================================================
# TEST 1: SOURCE NORMALIZATION
# ==================================================

def test_normalize_sources():

    sources = fact_checker.normalize_sources(mock_findings)

    assert len(sources) == 2

    assert sources[0]["source_number"] == 1
    assert sources[1]["source_number"] == 2

    assert sources[0]["title"] == "AI in Agriculture"
    assert sources[1]["title"] == "AI Crop Monitoring"

    print("Source normalization: PASSED")


# ==================================================
# TEST 2: FACT CHECK WITH MOCKED ASSESSMENT
# ==================================================

def test_fact_check_claim_with_mocked_assessment():

    with patch.object(
        fact_checker,
        "assess_claim",
        return_value=mock_assessment()
    ) as mock_assess:

        result = fact_checker.fact_check_claim(
            claim="AI can help farmers monitor crop health.",
            existing_findings=mock_findings,
            search_if_needed=False
        )

    mock_assess.assert_called_once()

    assert result["claim"] == (
        "AI can help farmers monitor crop health."
    )

    assert result["verdict"] == "Verified"
    assert result["confidence"] == 90
    assert len(result["sources"]) == 2

    print("Mocked AI assessment: PASSED")
    print("Fact Checker result: PASSED")
    print("Source association: PASSED")


# ==================================================
# TEST 3: NO LIVE SEARCH WHEN DISABLED
# ==================================================

def test_fact_checker_does_not_search_when_disabled():

    with (
        patch.object(
            fact_checker,
            "assess_claim",
            return_value=mock_assessment()
        ),
        patch.object(
            fact_checker,
            "search_claim"
        ) as mock_search
    ):

        result = fact_checker.fact_check_claim(
            claim="AI can help farmers monitor crop health.",
            existing_findings=mock_findings,
            search_if_needed=False
        )

    mock_search.assert_not_called()

    assert result["verdict"] == "Verified"
    assert len(result["sources"]) == 2

    print("No additional search required: PASSED")
