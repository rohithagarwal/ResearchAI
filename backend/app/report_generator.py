import os

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

MAX_FINDINGS = 12
MAX_CONTENT_LENGTH = 1800
MAX_FACT_CHECKS = 5
MAX_FACT_TEXT = 500
MIN_REPORT_LENGTH = 200

load_dotenv()

OPENROUTER_MODEL = os.getenv(
    "OPENROUTER_MODEL",
    "nvidia/nemotron-3-ultra-550b-a55b:free"
)


def get_report_llm():
    """Create the OpenRouter model used exclusively for report generation."""

    api_key = os.getenv("OPENROUTER_API_KEY")

    if not api_key or not api_key.strip():
        raise ValueError("OPENROUTER_API_KEY not found in .env.")

    return ChatOpenAI(
        model=OPENROUTER_MODEL,
        api_key=api_key.strip(),
        base_url="https://openrouter.ai/api/v1",
        temperature=0.2,
        max_tokens=6000,
        max_retries=2,
    )



# --------------------------------------------------
# HELPER: EXTRACT RESPONSE TEXT
# --------------------------------------------------

def extract_response_text(content):
    """Extract text from common LangChain/provider response formats."""

    if content is None:
        return ""

    if isinstance(content, str):
        return content.strip()

    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                value = item.get("text") or item.get("content")
                if isinstance(value, str):
                    parts.append(value)
            else:
                value = getattr(item, "text", None)
                if isinstance(value, str):
                    parts.append(value)
        return "\n".join(part.strip() for part in parts if part.strip()).strip()

    if isinstance(content, dict):
        value = content.get("text") or content.get("content")
        return extract_response_text(value)

    value = getattr(content, "text", None)
    if isinstance(value, str) and value.strip():
        return value.strip()

    # Some response wrappers expose the actual message in .content.
    value = getattr(content, "content", None)
    if value is not None and value is not content:
        extracted = extract_response_text(value)
        if extracted:
            return extracted

    # Support common generation wrappers.
    generations = getattr(content, "generations", None)
    if generations:
        parts = []
        for group in generations:
            for generation in group:
                message = getattr(generation, "message", None)
                candidate = message if message is not None else getattr(
                    generation, "text", None
                )
                extracted = extract_response_text(candidate)
                if extracted:
                    parts.append(extracted)
        if parts:
            return "\n".join(parts).strip()

    return ""



# --------------------------------------------------
# HELPER: NORMALIZE RESEARCH SOURCES
# --------------------------------------------------

def _prepare_sources(findings):
    """Remove duplicate URLs and keep a stable source/reference order."""

    if not isinstance(findings, list):
        return []

    unique = {}

    for item in findings:
        if not isinstance(item, dict):
            continue

        url = item.get("url")
        if not isinstance(url, str) or not url.strip():
            continue

        url = url.strip()
        content = item.get("content") or item.get("raw_content") or ""
        if not isinstance(content, str):
            content = str(content)

        normalized = {
            "title": str(item.get("title") or "Untitled source").strip(),
            "url": url,
            "published_date": str(
                item.get("published_date") or item.get("published") or
                "Not available"
            ).strip(),
            "content": content.strip(),
            "content_source": str(item.get("content_source") or "unknown"),
            "page_read_success": item.get("page_read_success"),
            "page_read_error": str(item.get("page_read_error") or ""),
        }

        previous = unique.get(url)
        if previous is None or len(normalized["content"]) > len(previous["content"]):
            unique[url] = normalized

    sources = list(unique.values())
    sources.sort(
        key=lambda item: (
            bool(item["content"]),
            item["page_read_success"] is True,
            len(item["content"]),
        ),
        reverse=True,
    )
    return sources[:MAX_FINDINGS]


def format_sources(findings):
    """Format evidence for the report-writing model."""

    sources = _prepare_sources(findings)
    if not sources:
        return "No usable research sources were available."

    formatted = []
    for index, source in enumerate(sources, start=1):
        content = source["content"][:MAX_CONTENT_LENGTH]
        if len(source["content"]) > MAX_CONTENT_LENGTH:
            content += " [Excerpt truncated]"

        read_status = (
            "Successfully read"
            if source["page_read_success"] is True
            else "Not confirmed as successfully read"
        )
        if source["page_read_error"]:
            read_status += f"; reader note: {source['page_read_error'][:250]}"

        formatted.append(
            f"""SOURCE [{index}]
Title: {source["title"]}
URL: {source["url"]}
Published Date: {source["published_date"]}
Content Source: {source["content_source"]}
Page Read Status: {read_status}

Evidence excerpt:
{content or "No readable content was available."}
"""
        )

    return "\n".join(formatted)


# --------------------------------------------------
# HELPER: FORMAT FACT-CHECK RESULTS
# --------------------------------------------------

def format_fact_checks(fact_check_results):
    if not isinstance(fact_check_results, list) or not fact_check_results:
        return "No fact-checking results are available."

    usable_results = [
        result for result in fact_check_results if isinstance(result, dict)
    ][-MAX_FACT_CHECKS:]

    formatted = []
    for result in usable_results:
        confidence = result.get("confidence")
        confidence_text = "Not available" if confidence is None else str(confidence)

        formatted.append(
            f"""Claim: {result.get("claim", "Not specified")}
Verdict: {result.get("verdict", "Not available")}
Confidence: {confidence_text}
Explanation: {str(result.get("explanation") or "Not provided")[:MAX_FACT_TEXT]}
Evidence: {str(result.get("evidence_summary") or "Not provided")[:MAX_FACT_TEXT]}
Limitations: {str(result.get("limitations") or "Not provided")[:MAX_FACT_TEXT]}
Assessment Status: {result.get("status", "Not specified")}
"""
        )

    return "\n".join(formatted) if formatted else (
        "No usable fact-checking results are available."
    )


# --------------------------------------------------
# HELPER: FORMAT REFERENCES
# --------------------------------------------------

def format_references(findings):
    """Create references using the same ordering as format_sources()."""

    sources = _prepare_sources(findings)
    if not sources:
        return "No source URLs were collected."

    return "\n".join(
        f'[{index}] {source["title"]}. Published: '
        f'{source["published_date"]}. {source["url"]}'
        for index, source in enumerate(sources, start=1)
    )


# --------------------------------------------------
# HELPER: BUILD FALLBACK SOURCE NOTES
# --------------------------------------------------

def _build_fallback_source_notes(findings):
    """Create concise, traceable evidence notes without inventing conclusions."""

    sources = _prepare_sources(findings)
    if not sources:
        return (
            "No source records with usable URLs were available. "
            "The research question cannot be answered from the collected evidence."
        )

    notes = []
    for index, source in enumerate(sources, start=1):
        content = source["content"]
        if content:
            excerpt = " ".join(content.split())
            if len(excerpt) > 650:
                excerpt = excerpt[:647].rsplit(" ", 1)[0] + "..."
        else:
            excerpt = "No readable page content was collected."

        status = (
            "Page content was read."
            if source["page_read_success"] is True
            else "Full-page reading was not confirmed."
        )
        if source["page_read_error"]:
            status += f' Reader note: {source["page_read_error"][:180]}'

        notes.append(
            f"""### [{index}] {source["title"]}

- **Publication date:** {source["published_date"]}
- **Collection status:** {status}
- **Evidence captured:** {excerpt}
- **Source:** {source["url"]}
"""
        )

    return "\n".join(notes)


# --------------------------------------------------
# HELPER: GENERATE FALLBACK REPORT
# --------------------------------------------------

def generate_fallback_report(
    query,
    research_plan,
    sources_text,
    fact_checks_text,
    missing_information,
    references_text="No source URLs were collected.",
    evaluation_reasoning="",
    findings=None,
):
    """Build a transparent, structured report when the LLM is unavailable."""

    source_notes = _build_fallback_source_notes(findings or [])
    fact_check_section = (
        fact_checks_text
        if fact_checks_text and
        fact_checks_text != "No fact-checking results are available."
        else "No claims were successfully assessed by the fact-checking stage."
    )

    evaluation_section = evaluation_reasoning.strip() or (
        "No completed evaluator assessment was available."
    )
    limitations = missing_information.strip() or (
        "The report-writing model did not return a usable response. "
        "Some pages may have been inaccessible, and collected snippets may "
        "not contain enough detail to support a complete answer."
    )

    return f"""# Research Report: {query or "Research Topic"}

> **Report status:** Fallback report. The report-writing model did not return a usable response. This document organises collected evidence and identifies gaps; it is not a substitute for a complete analytical report.

## 1. Executive Summary

This research investigated the following question:

**{query or "No research question was provided."}**

The research workflow collected {len(_prepare_sources(findings or []))} unique source record(s). The material below is presented as evidence collected by the workflow, not as independently verified conclusions. The available fact-check results and research limitations are stated separately so readers can distinguish collected information from verified claims.

## 2. Research Objective

{query or "No research question was provided."}

## 3. Research Methodology

**Research plan**

{research_plan or "No research plan was recorded."}

The workflow used web search to identify potentially relevant material. The Page Reader attempted to retrieve full webpage content where available. Selected claims were passed to the Fact Checker, and the Research Evaluator assessed whether further research was needed.

## 4. Collected Evidence and Key Source Notes

The following notes summarise the material actually collected. A source's presence in this list does not, by itself, establish that its claims are accurate or that it directly answers the research question.

{source_notes}

## 5. Evidence Assessment

**Research evaluator output**

{evaluation_section}

This is the evaluator's recorded assessment, not an independent confirmation. Its statements should be checked against the source notes above, especially where it describes implementation outcomes, comparative performance, costs, or causal effects.

## 6. Fact-Checking and Verification

{fact_check_section}

Fact-check results apply only to the claims explicitly listed. A claim that was not selected, not attempted, or returned as inconclusive has not thereby been verified or disproved. Confidence scores describe the assessment process and should not be treated as proof.

## 7. Recommendations for Completing the Research

- Review the source notes and retain only sources that directly address the research question.
- Prioritise primary sources, official project documentation, government publications, peer-reviewed research, and independently reported evaluations.
- Verify important figures and implementation claims against their original publications.
- Seek independent corroboration before describing a project as successful or claiming measurable impact.
- Research each major subtopic in the question separately where the current evidence does not provide adequate coverage.
- Do not make cost, performance, or policy recommendations until sufficient supporting evidence has been collected.

## 8. Limitations and Missing Information

{limitations}

The fallback process does not independently validate source credibility, resolve conflicting evidence, or establish whether reported outcomes are attributable to the technologies discussed. Search snippets and partial page extracts may omit important context.

## 9. Conclusion

The workflow collected source material relevant to the research question, but a complete conclusion cannot be responsibly generated from the fallback process alone. The source notes, fact-check results, and missing-information assessment should be reviewed before using this report for decisions or presenting it as a finished research analysis.

## 10. References

{references_text}
""".strip()


# --------------------------------------------------
# MAIN: GENERATE RESEARCH REPORT
# --------------------------------------------------

def generate_report(state):
    print("\n--- GENERATING RESEARCH REPORT ---")

    state = state if isinstance(state, dict) else {}

    query = str(state.get("query") or "Research Topic")
    research_plan = str(state.get("research_plan") or "")
    findings = state.get("findings") or []
    fact_check_results = state.get("fact_check_results") or []

    evaluation_reasoning = str(state.get("evaluation_reasoning") or "")
    missing_information = str(state.get("missing_information") or "")
    iteration = state.get("iteration", 0)

    sources = _prepare_sources(findings)
    sources_text = format_sources(findings)
    fact_checks_text = format_fact_checks(fact_check_results)
    references_text = format_references(findings)

    prompt = f"""
You are a careful, evidence-led research analyst.

Write a complete, professional Markdown research report answering the
research question. Use ONLY the evidence supplied in this prompt. Do not
fill evidence gaps with general knowledge or invented details.

RESEARCH QUESTION:
{query}

RESEARCH PLAN:
{research_plan[:2500]}

RESEARCH FINDINGS:
{sources_text}

FACT-CHECKING RESULTS:
{fact_checks_text}

EVALUATOR ASSESSMENT:
{evaluation_reasoning[:2000]}

MISSING INFORMATION:
{missing_information[:2000]}

RESEARCH ITERATIONS COMPLETED:
{iteration}

REPORT REQUIREMENTS:

1. Start with a clear title and a concise executive summary that answers
   what the evidence can and cannot establish.
2. Include these sections:
   - Executive Summary
   - Research Objective
   - Research Methodology
   - Key Findings
   - Detailed Analysis
   - Fact-Checking and Evidence Verification
   - Recommendations or Implications
   - Limitations and Missing Information
   - Conclusion
   - References
3. Adapt the detailed analysis to the actual research question. Address its
   distinct subtopics rather than writing generic filler.
4. Explain the significance of the evidence and compare sources where the
   supplied material supports a comparison.
5. Cite factual claims with [1], [2], etc. Use only the source numbers shown
   in RESEARCH FINDINGS.
6. In References, reproduce the exact URLs and titles supplied above.
7. Never invent facts, figures, quotations, dates, sources, or outcomes.
8. Distinguish source-reported claims, corroborated claims, evaluator
   opinions, and your own evidence-based synthesis.
9. A failed, inconclusive, or not-attempted fact check is not a verdict that
   a claim is true or false.
10. Do not claim that a source was fully reviewed unless its page-read
    status says it was successfully read.
11. Do not describe an implementation as successful, effective, or
    measurable unless the supplied evidence demonstrates that outcome.
12. If evidence is insufficient for any requested subtopic, state that
    explicitly and identify the evidence needed.
13. Recommendations must follow from the supplied evidence. Label any
    recommendation that is tentative because evidence is limited.
14. Do not simply reproduce source excerpts. Synthesize the evidence into
    a coherent answer while retaining citations.
15. Return the complete Markdown report only. Do not use code fences,
    JSON, or text outside the report.
"""

    try:
        llm = get_report_llm()

        print(
            f"Generating research report using OpenRouter "
            f"({OPENROUTER_MODEL})..."
        )

        response = llm.invoke(prompt)
        report = extract_response_text(response)

        if len(report) < MIN_REPORT_LENGTH:
            raise ValueError(
                f"OpenRouter returned an incomplete report "
                f"({len(report)} characters)."
            )

        print(
            f"Research report generated successfully "
            f"({len(report)} characters)."
        )

        return report

    except Exception as error:
        print("OpenRouter report generation failed:", error)
        print("Using structured evidence fallback report.")

        return generate_fallback_report(
            query=query,
            research_plan=research_plan,
            sources_text=sources_text,
            fact_checks_text=fact_checks_text,
            missing_information=missing_information,
            references_text=references_text,
            evaluation_reasoning=evaluation_reasoning,
            findings=findings,
        )
