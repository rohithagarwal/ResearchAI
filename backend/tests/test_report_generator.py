
from app.report_generator import (
    format_sources,
    format_fact_checks
)

# Mock research findings
findings = [
    {
        "title": "AI in Agriculture",
        "url": "https://example.com/agriculture",
        "published_date": "2026-01-01",
        "content": "AI can help monitor crop health."
    },
    {
        "title": "Crop Monitoring Technology",
        "url": "https://example.com/crops",
        "published_date": "2026-01-02",
        "content": "Computer vision can identify crop problems."
    }
]

# Mock fact-check results
fact_checks = [
    {
        "claim": "AI can help farmers monitor crop health.",
        "verdict": "Verified",
        "confidence": 95,
        "explanation": "Both sources support the claim.",
        "evidence_summary": "The sources discuss crop monitoring.",
        "limitations": "Only two sources were supplied."
    }
]

print("===== REPORT GENERATOR TEST =====")

sources_text = format_sources(findings)
fact_checks_text = format_fact_checks(fact_checks)

assert "AI in Agriculture" in sources_text
assert "https://example.com/agriculture" in sources_text
assert "Verified" in fact_checks_text
assert "95" in fact_checks_text

print("Source formatting: PASSED")
print("Fact-check formatting: PASSED")
print("\nREPORT GENERATOR FORMAT TEST PASSED!")
