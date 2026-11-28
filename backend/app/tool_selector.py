import json
import re
from json import JSONDecoder
from typing import Literal

from pydantic import BaseModel, Field

from app.llm_config import get_llm


# ==========================================
# 1. CONFIGURATION
# ==========================================

AVAILABLE_TOOLS = [
    "web_search",
    "page_reader",
    "research_memory",
    "fact_checker",
]

MAX_SEARCH_QUERIES = 4
MAX_URLS_TO_READ = 3
MAX_CLAIMS_TO_VERIFY = 5

# Keep the model response small. The deterministic layer preserves all
# required queries/URLs and makes the final tool-eligibility decisions.
MAX_RESPONSE_RETRIES = 1


# ==========================================
# 2. OUTPUT SCHEMA
# ==========================================

class ToolSelection(BaseModel):
    selected_tools: list[
        Literal[
            "web_search",
            "page_reader",
            "research_memory",
            "fact_checker",
        ]
    ] = Field(default_factory=list)

    search_queries: list[str] = Field(default_factory=list)
    urls_to_read: list[str] = Field(default_factory=list)
    claims_to_verify: list[str] = Field(default_factory=list)
    reasoning: str = Field(default="Tools selected from available research inputs.")


# ==========================================
# 3. NORMALIZATION HELPERS
# ==========================================

def _clean_string_list(values, limit=None):
    """Return unique, non-empty strings while preserving their order."""
    if not isinstance(values, (list, tuple)):
        return []

    cleaned = []
    seen = set()

    for value in values:
        if not isinstance(value, str):
            continue

        value = value.strip()
        if not value or value in seen:
            continue

        seen.add(value)
        cleaned.append(value)

        if limit is not None and len(cleaned) >= limit:
            break

    return cleaned


_RELEVANCE_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from",
    "how", "in", "into", "is", "it", "its", "of", "on", "or", "that",
    "the", "their", "this", "to", "was", "were", "what", "when", "where",
    "which", "while", "with", "about", "across", "between", "major",
    "real", "world", "applications", "application", "benefit", "benefits",
    "challenge", "challenges", "impact", "transformation", "transforming",
}

_TOPIC_ALIASES = {
    "artificial": {"ai", "machine", "learning", "algorithm", "algorithms", "predictive"},
    "intelligence": {"ai", "machine", "learning", "algorithm", "algorithms", "predictive"},
    "ai": {"artificial", "intelligence", "machine", "learning", "algorithm", "algorithms", "predictive"},
    "healthcare": {"health", "medical", "clinical", "patient", "hospital", "diagnosis", "diagnostic", "disease", "doctor"},
    "health": {"healthcare", "medical", "clinical", "patient", "hospital", "diagnosis", "diagnostic", "disease"},
    "india": {"indian"},
    "indian": {"india"},
}


def _relevance_terms(text):
    """Create meaningful topic terms, including a small set of domain aliases."""
    words = set(re.findall(r"[a-z0-9]+", (text or "").lower()))
    terms = {word for word in words if len(word) > 2 and word not in _RELEVANCE_STOPWORDS}
    expanded = set(terms)
    for term in terms:
        expanded.update(_TOPIC_ALIASES.get(term, set()))
    return expanded


def _is_claim_relevant_to_query(claim, query):
    """
    Reject claims with no meaningful topical connection to the user's query.
    If the query has too little usable topic information, avoid over-filtering.
    """
    query_terms = _relevance_terms(query)
    if not query_terms:
        return True

    claim_terms = _relevance_terms(claim)
    overlap = query_terms.intersection(claim_terms)
    # Geographic overlap alone is not enough: a city-planning article about
    # India is not relevant to a healthcare question merely because both
    # mention India.
    overlap -= {"india", "indian"}

    # Require two topical matches where possible; one is enough for a
    # genuinely narrow query or a short claim with a clear topic match.
    meaningful_query_terms = {
        word for word in re.findall(r"[a-z0-9]+", (query or "").lower())
        if len(word) > 2 and word not in _RELEVANCE_STOPWORDS
    }
    if len(meaningful_query_terms) <= 1:
        return bool(overlap)
    return len(overlap) >= 2


def _extract_candidate_claims(findings_summary, limit=MAX_CLAIMS_TO_VERIFY, query=None):
    """
    Extract candidate claims only from supplied findings.

    Numeric/quantitative statements are prioritised because these are
    particularly important to verify. This function does not determine
    whether a claim is true; the fact checker must do that.
    """
    if not isinstance(findings_summary, str) or not findings_summary.strip():
        return []

    text = findings_summary.strip()
    pieces = re.split(r"(?<=[.!?])\s+|\n+", text)

    candidates = []
    seen = set()

    for piece in pieces:
        claim = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", piece).strip()
        claim = claim.strip("\"'` ")

        if not 35 <= len(claim) <= 600:
            continue

        lowered = claim.lower()

        if lowered.endswith(":") or claim.startswith("#"):
            continue
        if "http://" in lowered or "https://" in lowered:
            continue
        if lowered.startswith(
            ("source ", "sources:", "references:", "note:", "methodology:")
        ):
            continue

        # Avoid headings and fragments without an assertion signal.
        signals = (
            " is ", " are ", " was ", " were ", " has ", " have ",
            " can ", " could ", " will ", " may ", " increased ",
            " reduced ", " improves ", " improved ", " reported ",
            " found ", " shows ", " showed ", " according to ",
            " percent", "%", " compared with ", " compared to ",
            " achieved ", " resulted ", " represents ",
        )
        padded = f" {lowered} "
        if not any(signal in padded for signal in signals):
            continue

        if query and not _is_claim_relevant_to_query(claim, query):
            continue

        if claim in seen:
            continue

        seen.add(claim)
        candidates.append(claim)

    # Put claims containing figures/percentages first.
    candidates.sort(
        key=lambda item: (
            not bool(re.search(r"\d|%", item)),
            -len(item),
        )
    )
    return candidates[:limit]


def _extract_fallback_claims(findings_summary, iteration=1):
    """Backward-compatible wrapper retained for existing callers/tests."""
    if iteration < 2:
        return []
    return _extract_candidate_claims(findings_summary)


# ==========================================
# 4. DETERMINISTIC TOOL ELIGIBILITY
# ==========================================

def _build_deterministic_selection(
    planned_queries,
    available_urls,
    memory_available,
    findings_summary="",
    iteration=1,
    query="",
):
    """
    Select tools from the inputs actually available at this research stage.

    The planner's queries and search results are never delegated to the LLM,
    so a malformed model response cannot discard them.
    """
    claims = _extract_candidate_claims(findings_summary, query=query)

    selected_tools = []

    if memory_available:
        selected_tools.append("research_memory")

    if planned_queries:
        selected_tools.append("web_search")

    if available_urls:
        selected_tools.append("page_reader")

    # Fact-check only after evidence has been collected (iteration 2+).
    if iteration >= 2 and claims:
        selected_tools.append("fact_checker")

    return {
        "selected_tools": selected_tools,
        "search_queries": planned_queries[:MAX_SEARCH_QUERIES],
        "urls_to_read": available_urls[:MAX_URLS_TO_READ],
        "claims_to_verify": claims,
        "reasoning": (
            "Tools were selected from the available research inputs. "
            "Search queries and URLs were preserved from the planner and "
            "search stage. Candidate claims were extracted from findings "
            "and require verification by the fact checker."
        ),
        "used_fallback": False,
    }


def fallback_selection(
    planned_queries,
    available_urls,
    memory_available,
    findings_summary="",
    iteration=1,
    query="",
):
    """Keep the research workflow moving if the optional model call fails."""
    selection = _build_deterministic_selection(
        _clean_string_list(planned_queries, MAX_SEARCH_QUERIES),
        _clean_string_list(available_urls, MAX_URLS_TO_READ),
        memory_available,
        findings_summary=findings_summary,
        iteration=iteration,
        query=query,
    )
    selection["reasoning"] = (
        "Deterministic fallback used because the AI selector did not return "
        "a usable response. Available planner queries and source URLs were "
        "preserved; candidate claims were extracted from existing findings."
    )
    selection["used_fallback"] = True
    return selection


# ==========================================
# 5. MODEL RESPONSE EXTRACTION
# ==========================================

def extract_response_text(response):
    """Extract text from common LangChain and content-block response formats."""
    if response is None:
        return ""

    content = getattr(response, "content", response)

    if isinstance(content, str):
        return content.strip()

    if isinstance(content, dict):
        text_value = content.get("text")
        if isinstance(text_value, str):
            return text_value.strip()

        nested = content.get("content")
        if nested is not None:
            return extract_response_text(nested)

        return ""

    if isinstance(content, (list, tuple)):
        parts = []

        for item in content:
            if isinstance(item, str):
                if item.strip():
                    parts.append(item.strip())
                continue

            if isinstance(item, dict):
                text_value = item.get("text")
                if isinstance(text_value, str) and text_value.strip():
                    parts.append(text_value.strip())
                elif isinstance(item.get("content"), str):
                    parts.append(item["content"].strip())
                continue

            text_value = getattr(item, "text", None)
            if isinstance(text_value, str) and text_value.strip():
                parts.append(text_value.strip())
                continue

            try:
                item_dict = item.model_dump()
            except Exception:
                item_dict = None

            if isinstance(item_dict, dict):
                text_value = item_dict.get("text")
                if isinstance(text_value, str) and text_value.strip():
                    parts.append(text_value.strip())

        return "\n".join(parts).strip()

    direct_text = getattr(response, "text", None)
    if isinstance(direct_text, str):
        return direct_text.strip()

    return ""


def _response_metadata(response):
    """Read finish metadata without logging private reasoning content."""
    metadata = getattr(response, "response_metadata", {}) or {}
    if not isinstance(metadata, dict):
        return {}

    return {
        "finish_reason": metadata.get("finish_reason")
        or metadata.get("stop_reason"),
        "model_name": metadata.get("model_name") or metadata.get("model"),
    }


# ==========================================
# 6. JSON NORMALIZATION AND PARSING
# ==========================================

def normalize_selection(data):
    """Normalize model fields and validate the response schema."""
    if not isinstance(data, dict):
        raise ValueError("Tool selector response must be a JSON object.")

    data = dict(data)

    if "search_queries" not in data:
        data["search_queries"] = data.get("selected_queries", [])

    if "urls_to_read" not in data:
        data["urls_to_read"] = data.get("selected_urls", [])

    if "reasoning" not in data:
        data["reasoning"] = "Model provided a tool-selection recommendation."

    data.pop("selected_queries", None)
    data.pop("selected_urls", None)

    validated = ToolSelection.model_validate(data)
    return validated.model_dump()


def parse_json_response(raw_content):
    """Extract the first valid JSON object from model output."""
    if isinstance(raw_content, (list, tuple, dict)):
        raw_content = extract_response_text(raw_content)

    if not isinstance(raw_content, str) or not raw_content.strip():
        raise ValueError("The model returned an empty response.")

    raw_content = raw_content.strip()
    decoder = JSONDecoder()

    for index, character in enumerate(raw_content):
        if character != "{":
            continue

        try:
            parsed, _ = decoder.raw_decode(raw_content[index:])
        except json.JSONDecodeError:
            continue

        if isinstance(parsed, dict):
            return parsed

    raise ValueError(
        "No complete JSON object found in model response. "
        f"Response preview: {raw_content[:250]}"
    )


# ==========================================
# 7. COMPACT AI ADVISORY
# ==========================================

def _get_ai_advisory(query, candidate_claims, eligible_tools):
    """
    Ask the LLM only for a compact recommendation.

    The deterministic layer remains authoritative for required tools,
    planner queries, URLs, and final eligibility.
    """
    if not candidate_claims and not eligible_tools:
        return None

    prompt = f"""
Return one compact JSON object only:
{{"selected_tools":[],"claims_to_verify":[]}}

Research question: {query}

Eligible tools: {eligible_tools}

Candidate claims copied from collected findings:
{candidate_claims}

Rules:
- Select only tools from the eligible tools list.
- Select up to {MAX_CLAIMS_TO_VERIFY} claims from the candidate list.
- Copy claims exactly; do not rewrite or invent claims.
- Do not return search queries, URLs, explanations, or Markdown.
- Keep the response short.
"""

    llm = get_llm()
    response = llm.invoke(prompt)

    metadata = _response_metadata(response)
    finish_reason = str(metadata.get("finish_reason") or "").lower()

    print("\n--- TOOL SELECTOR MODEL DIAGNOSTICS ---")
    print("Response type:", type(response).__name__)
    print("Finish reason:", metadata.get("finish_reason"))
    print("Model:", metadata.get("model_name"))
    print("--- END TOOL SELECTOR MODEL DIAGNOSTICS ---\n")

    # A length-truncated response should not be parsed as a complete decision.
    if finish_reason in {"length", "max_tokens", "max_output_tokens"}:
        raise ValueError(
            f"Model response was truncated (finish_reason={finish_reason})."
        )

    response_text = extract_response_text(response)
    parsed = parse_json_response(response_text)
    return normalize_selection(parsed)


# ==========================================
# 8. AUTONOMOUS TOOL SELECTOR
# ==========================================

def select_tools(
    query: str,
    planned_search_queries=None,
    available_urls=None,
    findings_summary="",
    memory_available=False,
    iteration=1,
):
    """
    Select tools using deterministic eligibility plus a compact AI advisory.

    Function arguments and return keys remain compatible with the existing
    workflow. Required search/read actions are not lost if the model fails.
    """
    planned_search_queries = _clean_string_list(
        planned_search_queries, MAX_SEARCH_QUERIES
    )
    available_urls = _clean_string_list(
        available_urls, MAX_URLS_TO_READ
    )

    if not isinstance(query, str) or not query.strip():
        return {
            "selected_tools": [],
            "search_queries": [],
            "urls_to_read": [],
            "claims_to_verify": [],
            "reasoning": "No research query was provided.",
            "used_fallback": False,
        }

    deterministic = _build_deterministic_selection(
        planned_search_queries,
        available_urls,
        memory_available,
        findings_summary=findings_summary,
        iteration=iteration,
        query=query,
    )

    # The deterministic decision is sufficient to continue the workflow.
    # The model is used only to refine the claim shortlist, not to regenerate
    # planner queries or search-result URLs.
    eligible_tools = deterministic["selected_tools"]
    candidate_claims = deterministic["claims_to_verify"]

    if not eligible_tools and not candidate_claims:
        return deterministic

    try:
        print("\nCalling compact AI tool-selection advisory...")

        advisory = None
        last_error = None

        for attempt in range(MAX_RESPONSE_RETRIES + 1):
            try:
                advisory = _get_ai_advisory(
                    query.strip(),
                    candidate_claims,
                    eligible_tools,
                )
                break
            except Exception as error:
                last_error = error
                print(
                    f"AI advisory attempt {attempt + 1} "
                    f"of {MAX_RESPONSE_RETRIES + 1} failed: {error}"
                )
                if attempt >= MAX_RESPONSE_RETRIES:
                    raise

        if advisory is None:
            raise ValueError(f"No usable AI advisory: {last_error}")

        # Never allow the model to add an unavailable tool.
        advised_tools = set(advisory.get("selected_tools", []))
        selected_tools = [
            tool for tool in eligible_tools
            if tool in advised_tools
        ]

        # Required actions are enforced deterministically.
        if planned_search_queries and "web_search" not in selected_tools:
            selected_tools.append("web_search")

        if available_urls and "page_reader" not in selected_tools:
            selected_tools.append("page_reader")

        if memory_available and "research_memory" not in selected_tools:
            selected_tools.append("research_memory")

        # The fact checker runs when candidate claims exist in iteration 2+.
        # The AI may prioritise the list, but cannot invent claims.
        allowed_claims = set(candidate_claims)
        advised_claims = _clean_string_list(
            advisory.get("claims_to_verify", []),
            MAX_CLAIMS_TO_VERIFY,
        )
        verified_selection = [
            claim for claim in advised_claims if claim in allowed_claims
        ]

        # If the AI omitted claims or returned invalid claims, retain the
        # deterministic candidates rather than silently dropping verification.
        claims_to_verify = verified_selection or candidate_claims

        if iteration >= 2 and claims_to_verify:
            if "fact_checker" not in selected_tools:
                selected_tools.append("fact_checker")
        else:
            selected_tools = [
                tool for tool in selected_tools if tool != "fact_checker"
            ]

        result = {
            "selected_tools": list(dict.fromkeys(selected_tools)),
            "search_queries": planned_search_queries,
            "urls_to_read": available_urls,
            "claims_to_verify": claims_to_verify,
            "reasoning": (
                "Hybrid selection completed. Tool eligibility, planned "
                "queries, and available URLs were enforced deterministically; "
                "the AI advisory refined the claim shortlist."
            ),
            "used_fallback": False,
        }

        print("\nHybrid tool selection completed successfully!")
        print("Selected tools:", result["selected_tools"])
        print("Selected search queries:", result["search_queries"])
        print("Selected URLs:", result["urls_to_read"])
        print("Claims to verify:", len(result["claims_to_verify"]))

        return result

    except Exception as error:
        print("\nAI TOOL SELECTOR ADVISORY ERROR:", error)
        print("Using deterministic tool selection.")

        return fallback_selection(
            planned_search_queries,
            available_urls,
            memory_available,
            findings_summary=findings_summary,
            iteration=iteration,
            query=query,
        )


# ==========================================
# 9. LOCAL SCHEMA TEST
# ==========================================

if __name__ == "__main__":
    print("\n===== TOOL SELECTOR SCHEMA TEST =====")

    test_selection = ToolSelection(
        selected_tools=["web_search", "page_reader"],
        search_queries=["AI impact on agriculture"],
        urls_to_read=["https://example.com"],
        claims_to_verify=[],
        reasoning="Search for evidence and read the returned source.",
    )

    print(test_selection.model_dump())

    print("\nAvailable tools:")
    for tool in AVAILABLE_TOOLS:
        print("-", tool)

    sample_findings = (
        "A city report says adaptive traffic signals reduced average "
        "intersection waiting time by 18 percent. "
        "The system was tested across 12 intersections."
    )

    print(
        "\nCandidate claim extraction:",
        _extract_candidate_claims(sample_findings),
    )
    print("\nTool selector schema test passed!")
