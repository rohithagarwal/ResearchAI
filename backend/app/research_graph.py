
from typing import TypedDict
import json
import re
import uuid

from langgraph.graph import StateGraph, START, END
from pydantic import BaseModel

from app.llm_config import get_llm
from app.search_tool import search_web
from app.page_reader import read_webpage
from app.memory_tool import (
    save_finding,
    get_findings,
    get_related_findings,
)
from app.tool_selector import select_tools
from app.fact_checker import fact_check_claim
from app.report_generator import generate_report


# ==================================================
# 1. MODELS AND CONFIGURATION
# ==================================================

class ResearchOutput(BaseModel):
    research_plan: str
    search_queries: list[str]


class EvaluationOutput(BaseModel):
    research_complete: bool
    reasoning: str
    missing_information: str
    additional_queries: list[str]


VALID_FACT_CHECK_VERDICTS = {
    "Verified",
    "Partially Verified",
    "Contradicted",
    "Unverified",
}

MAX_ITERATIONS = 3
MAX_SEARCH_QUERIES = 7
MAX_CLAIMS = 3

STOP_WORDS = {
    "the", "and", "for", "with", "from", "that", "this",
    "what", "when", "where", "which", "who", "how",
    "are", "was", "were", "will", "would", "could",
    "should", "have", "has", "had", "been", "being",
    "about", "into", "their", "there", "these", "those",
    "your", "they", "them", "than", "then", "using",
    "used", "use", "based", "between", "while", "also",
    "does", "more", "most", "some", "such", "only",
    "what", "why", "can", "its", "our", "not"
}


# ==================================================
# 2. GENERAL HELPERS
# ==================================================

def extract_keywords(text: str) -> set[str]:
    if not isinstance(text, str):
        return set()

    words = re.findall(r"[a-zA-Z0-9]+", text.lower())

    return {
        word for word in words
        if len(word) >= 3 and word not in STOP_WORDS
    }


def calculate_topic_relevance(text: str, query: str) -> float:
    query_words = extract_keywords(query)
    text_words = extract_keywords(text)

    if not query_words or not text_words:
        return 0.0

    matches = query_words.intersection(text_words)

    return len(matches) / len(query_words)


def is_api_limit_error(error: object) -> bool:
    """
    Identify rate limits, quotas and context limits.
    Content-filter errors are intentionally excluded.
    """

    message = str(error).lower()

    markers = (
        "rate_limit",
        "rate limit",
        "429",
        "free-models-per-day",
        "too many requests",
        "quota exceeded",
        "quota_exceeded",
        "413",
        "context_length_exceeded",
        "token limit",
        "maximum context",
        "insufficient_quota",
    )

    return any(marker in message for marker in markers)


def is_content_filter_error(error: object) -> bool:
    message = str(error).lower()

    markers = (
        "content_filter",
        "content filter",
        "content policy",
        "content_policy",
        "safety_filter",
        "safety filter",
        "responsible ai",
    )

    return any(marker in message for marker in markers)


def normalize_string_list(values, max_items=None):
    if not isinstance(values, list):
        return []

    cleaned = []
    seen = set()

    for value in values:
        if not isinstance(value, str):
            continue

        value = value.strip()

        if not value:
            continue

        key = value.lower()

        if key in seen:
            continue

        seen.add(key)
        cleaned.append(value)

    if max_items is not None:
        cleaned = cleaned[:max_items]

    return cleaned


def deduplicate_findings(findings):
    """
    Deduplicate findings by URL.
    Prefer the version containing more extracted content.
    """

    unique = {}

    for finding in findings or []:
        if not isinstance(finding, dict):
            continue

        url = finding.get("url")

        if not isinstance(url, str) or not url.strip():
            continue

        url = url.strip()

        existing = unique.get(url)

        if existing is None:
            unique[url] = finding
            continue

        existing_content = (
            existing.get("content")
            or existing.get("raw_content")
            or ""
        )

        new_content = (
            finding.get("content")
            or finding.get("raw_content")
            or ""
        )

        if len(str(new_content)) > len(str(existing_content)):
            merged = {**existing, **finding}
            unique[url] = merged

    return list(unique.values())


# ==================================================
# 3. SARVAM JSON INVOCATION
# ==================================================

def invoke_json(prompt: str, output_model):
    """
    Invoke Sarvam lazily and validate its JSON response.
    """

    llm = get_llm()

    response = llm.invoke(prompt)
    content = response.content

    if isinstance(content, list):
        text_parts = []

        for item in content:
            if isinstance(item, str):
                text_parts.append(item)

            elif isinstance(item, dict):
                text_value = item.get("text")

                if isinstance(text_value, str):
                    text_parts.append(text_value)

            else:
                text_value = getattr(item, "text", None)

                if isinstance(text_value, str):
                    text_parts.append(text_value)

        content = "\n".join(text_parts)

    metadata = getattr(response, "response_metadata", {}) or {}

    if not isinstance(content, str) or not content.strip():
        raise ValueError(
            f"The model returned no usable text. Metadata: {metadata}"
        )

    content = content.strip()

    if content.startswith("```"):
        lines = content.splitlines()

        if lines and lines[0].lstrip().startswith("```"):
            lines = lines[1:]

        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]

        content = "\n".join(lines).strip()

    decoder = json.JSONDecoder()
    validation_errors = []

    for index, character in enumerate(content):

        if character != "{":
            continue

        try:
            parsed, _ = decoder.raw_decode(content[index:])

        except json.JSONDecodeError:
            continue

        if not isinstance(parsed, dict):
            continue

        try:
            return output_model.model_validate(parsed)

        except Exception as error:
            validation_errors.append(str(error))

    preview = content[:1500]

    if validation_errors:
        raise ValueError(
            f"JSON did not match {output_model.__name__}: "
            f"{validation_errors[-1]}. Response preview: {preview}"
        )

    raise ValueError(
        f"Could not find valid JSON. Response preview: {preview}. "
        f"Response metadata: {metadata}"
    )


# ==================================================
# 4. FACT-CHECK RESULT HELPERS
# ==================================================

def make_failed_fact_check(claim: str, error: object) -> dict:

    error_text = str(error)

    return {
        "claim": claim,
        "verdict": "Not assessed",
        "confidence": None,
        "explanation": (
            "The fact-checking process did not produce an assessment. "
            "This does not mean the claim is false."
        ),
        "evidence_summary": "Assessment did not complete.",
        "limitations": error_text,
        "sources": [],
        "relevant_sources": [],
        "status": "failed",
        "error": error_text,
    }


def make_not_attempted_fact_check(claim: str, reason: str) -> dict:

    return {
        "claim": claim,
        "verdict": "Not assessed",
        "confidence": None,
        "explanation": (
            "This claim was not sent to the Fact Checker because "
            "the workflow stopped before assessment."
        ),
        "evidence_summary": "No assessment was attempted.",
        "limitations": reason,
        "sources": [],
        "relevant_sources": [],
        "status": "not_attempted",
        "error": None,
    }


def validate_fact_check_result(result: object) -> tuple[bool, str]:

    if not isinstance(result, dict):
        return False, "Fact Checker did not return a dictionary."

    if result.get("error"):
        return False, str(result["error"])

    if result.get("verdict") not in VALID_FACT_CHECK_VERDICTS:
        return False, "Fact Checker returned an unsupported verdict."

    confidence = result.get("confidence")

    if isinstance(confidence, bool) or not isinstance(confidence, int):
        return False, "Fact Checker returned an invalid confidence value."

    if not 0 <= confidence <= 100:
        return False, "Fact Checker confidence must be between 0 and 100."

    return True, ""


# ==================================================
# 5. RESEARCH STATE
# ==================================================

class ResearchState(TypedDict, total=False):

    query: str
    session_id: str

    research_plan: str
    search_queries: list
    findings: list

    iteration: int
    research_complete: bool
    final_report: str

    evaluation_reasoning: str
    missing_information: str

    selected_tools: list
    selected_search_queries: list
    tool_selection_reasoning: str

    claims_to_verify: list
    fact_check_results: list

    api_limit_reached: bool
    api_limit_error: str

    evaluator_status: str
    evaluator_error: str
    evaluator_attempts: int

    search_errors: list
    page_reader_errors: list

    research_status: str
    research_errors: list


# ==================================================
# 6. RESEARCH PLANNER
# ==================================================

def planner_node(state: ResearchState):

    print("\n--- PLANNER NODE ---")

    query = state["query"]

    prompt = f"""
You are an expert research planner.

USER RESEARCH TOPIC:
{query}

Create a comprehensive, topic-specific research plan.

Instructions:

1. Understand the actual subject and intent.
2. Identify important research dimensions.
3. Do not use fixed categories for every topic.
4. Consider relevant background, developments, evidence,
   benefits, challenges, applications, regulations,
   comparisons and future developments where relevant.
5. Generate 4 to 7 distinct search queries.
6. Each query must investigate a different aspect.
7. Avoid duplicate and repetitive queries.
8. Prefer authoritative and recent information.
9. Every search query must remain directly related
   to the original research topic.

Return exactly one valid JSON object:

{{
    "research_plan": "Detailed research plan",
    "search_queries": [
        "First query",
        "Second query",
        "Third query",
        "Fourth query"
    ]
}}

Return JSON only. No Markdown fences.
"""

    response = invoke_json(prompt, ResearchOutput)

    queries = normalize_string_list(
        response.search_queries,
        max_items=MAX_SEARCH_QUERIES
    )

    if not queries:
        raise ValueError(
            "Research planner did not generate valid search queries."
        )

    # Reject queries that have no meaningful connection to the topic.
    topic_words = extract_keywords(query)

    if topic_words:
        relevant_queries = []

        for search_query in queries:
            query_words = extract_keywords(search_query)

            if topic_words.intersection(query_words):
                relevant_queries.append(search_query)

        queries = relevant_queries

    if not queries:
        raise ValueError(
            "Planner generated no search queries related to the topic."
        )

    print("\nResearch plan created!")
    print(response.research_plan)

    print("\nGenerated search queries:")

    for index, search_query in enumerate(queries, start=1):
        print(f"{index}. {search_query}")

    return {
        "research_plan": response.research_plan,
        "search_queries": queries,
        "research_status": "in_progress",
    }


# ==================================================
# 7. RESEARCH MEMORY RETRIEVAL
# ==================================================

def retrieve_research_memory(state: ResearchState):

    query = state["query"]
    session_id = state["session_id"]

    current_findings = []
    related_findings = []

    try:
        current_findings = get_findings(
            query=query,
            session_id=session_id,
        )

    except Exception as error:
        print("Current-session memory retrieval failed:", error)

    try:
        related_findings = get_related_findings(
            query=query,
            exclude_session_id=session_id,
            limit=10,
        )

    except Exception as error:
        print("Cross-session memory retrieval failed:", error)

    # Findings from the active session belong to this research run.
    relevant_current = deduplicate_findings(current_findings)

    # Cross-session memory is context only. Match on the historical
    # research question/title, not arbitrary words buried in page content.
    query_words = extract_keywords(query)
    relevant_related = []

    for finding in related_findings:
        historical_topic = " ".join([
            str(finding.get("query") or ""),
            str(finding.get("title") or ""),
        ])

        historical_words = extract_keywords(historical_topic)
        shared_words = query_words.intersection(historical_words)

        if len(shared_words) >= 2:
            relevance = len(shared_words) / max(len(query_words), 1)

            if relevance >= 0.20:
                relevant_related.append(finding)

    relevant = deduplicate_findings(
        relevant_current + relevant_related
    )

    print(
        f"Memory findings retrieved: {len(relevant)} "
        f"(current session: {len(relevant_current)}, "
        f"related sessions accepted: {len(relevant_related)}, "
        f"related sessions considered: {len(related_findings)})"
    )

    return relevant


# ==================================================
# 8. TOOL SELECTOR NODE
# ==================================================

def tool_selector_node(state: ResearchState):

    print("\n--- AUTONOMOUS TOOL SELECTOR ---")

    previous_findings = retrieve_research_memory(state)

    findings_summary = "\n".join(
        f"{item.get('title', '')}: "
        f"{item.get('content', '')[:200]}"
        for item in previous_findings[-5:]
    )

    selection = select_tools(
        query=state["query"],
        planned_search_queries=state.get("search_queries", []),
        available_urls=[],
        findings_summary=findings_summary,
        memory_available=bool(previous_findings),
        iteration=state.get("iteration", 0) + 1,
    )

    if not isinstance(selection, dict):
        selection = {}

    selected_tools = normalize_string_list(
        selection.get("selected_tools", [])
    )

    selected_queries = normalize_string_list(
        selection.get("search_queries", [])
    )

    claims = normalize_string_list(
        selection.get("claims_to_verify", [])
    )

    # Keep planned web searches active.
    if state.get("search_queries") and "web_search" not in selected_tools:

        selected_tools.append("web_search")

        if not selected_queries:
            selected_queries = state["search_queries"]

    # Reject searches unrelated to the original topic.
    topic_words = extract_keywords(state["query"])

    selected_queries = [
        item for item in selected_queries
        if topic_words.intersection(extract_keywords(item))
    ]

    if (
        state.get("search_queries")
        and "web_search" in selected_tools
        and not selected_queries
    ):
        selected_queries = state["search_queries"]

    print("Selected tools:", selected_tools)
    print("Selected search queries:", selected_queries)
    print("Claims to verify:", claims)
    print("Reasoning:", selection.get("reasoning", ""))

    return {
        "selected_tools": selected_tools,
        "selected_search_queries": selected_queries,
        "tool_selection_reasoning": selection.get("reasoning", ""),
        "claims_to_verify": claims,
    }


# ==================================================
# 9. RELEVANCE-AWARE CLAIM EXTRACTION
# ==================================================

# Topic concepts connect common domain terms without treating generic words
# such as "AI" as sufficient evidence of relevance.
TOPIC_SYNONYMS = {
    "agriculture": {
        "agriculture", "agricultural", "farming", "farm", "farmer",
        "farmers", "crop", "crops", "cultivation", "harvest", "soil",
        "livestock", "irrigation", "pesticide", "pesticides",
        "fertilizer", "fertilizers", "disease", "diseases",
    },
    "healthcare": {
        "healthcare", "health", "medical", "medicine", "hospital",
        "hospitals", "patient", "patients", "clinical", "doctor",
        "doctors", "diagnosis", "diagnostic",
    },
    "cybersecurity": {
        "cybersecurity", "security", "threat", "threats", "attack",
        "attacks", "malware", "phishing", "vulnerability",
        "vulnerabilities", "breach", "breaches",
    },
    "education": {
        "education", "educational", "teaching", "learning", "school",
        "schools", "student", "students", "teacher", "teachers",
        "classroom", "classrooms",
    },
}


def expand_topic_terms(words: set[str]) -> set[str]:
    expanded = set(words)
    for concept, aliases in TOPIC_SYNONYMS.items():
        if concept in words or words.intersection(aliases):
            expanded.update(aliases)
    return expanded


def is_claim_relevant(
    claim: str,
    research_query: str,
    finding: dict = None
) -> bool:
    """
    Screen claims using topic concepts and, when available, their source.
    This is a relevance check, not a factual-accuracy assessment.
    """

    claim_words = extract_keywords(claim)
    topic_words = expand_topic_terms(extract_keywords(research_query))

    if not claim_words or not topic_words:
        return False

    if not claim_words.intersection(topic_words):
        return False

    if finding:
        source_text = " ".join([
            str(finding.get("title") or ""),
            str(finding.get("content") or ""),
            str(finding.get("raw_content") or ""),
        ])
        source_words = extract_keywords(source_text)

        # Require a meaningful claim/source connection as well.
        if len(claim_words.intersection(source_words)) < 1:
            return False

    return True


def _claim_quality_score(claim: str, finding: dict = None) -> float:
    """Rank specific, checkable sentence candidates; this does not assess truth."""
    words = extract_keywords(claim)
    if not words:
        return 0.0

    score = 0.0
    lower = claim.lower()

    if re.search(r"\b\d+(?:[.,]\d+)?\s?(?:%|percent|gw|mw|kw|million|billion|trillion|crore|lakh|years?|months?)?\b", lower):
        score += 2.0

    factual_markers = (
        "increased", "decreased", "reached", "generated", "produced",
        "installed", "capacity", "target", "reported", "according",
        "accounted", "represents", "emitted", "reduced", "grew",
        "declined", "cost", "investment", "approved", "launched",
        "requires", "provides", "uses", "contributes",
    )
    if any(marker in lower for marker in factual_markers):
        score += 1.5

    weak_markers = (
        "is expected to", "could potentially", "may possibly",
        "it is important to note", "plays a crucial role",
        "game changer", "remarkable", "groundbreaking",
    )
    if any(marker in lower for marker in weak_markers):
        score -= 1.0

    word_count = len(claim.split())
    if 12 <= word_count <= 40:
        score += 1.0
    elif word_count > 55:
        score -= 0.5

    if finding:
        title_words = extract_keywords(str(finding.get("title") or ""))
        if title_words.intersection(words):
            score += 0.25

    return score


def _claims_are_too_similar(first: str, second: str) -> bool:
    """Detect near-duplicate claims using token overlap."""
    first_words = extract_keywords(first)
    second_words = extract_keywords(second)

    if not first_words or not second_words:
        return False

    intersection = len(first_words.intersection(second_words))
    union = len(first_words.union(second_words))
    jaccard = intersection / union if union else 0.0
    containment = intersection / min(len(first_words), len(second_words))

    return jaccard >= 0.55 or containment >= 0.80


def _source_text_for_claim_selection(finding: dict) -> str:
    return " ".join(
        str(finding.get(key) or "")
        for key in ("title", "content", "raw_content")
    )


def select_diverse_claims(
    claims: list,
    research_query: str,
    max_claims: int = MAX_CLAIMS,
    findings: list = None,
) -> list[str]:
    """
    Filter and rank candidate claims, then remove near-duplicates.
    This is a relevance/selection heuristic, not factual verification.
    """
    if not isinstance(max_claims, int) or isinstance(max_claims, bool) or max_claims < 1:
        return []

    candidates = []
    for claim in claims or []:
        if not isinstance(claim, str):
            continue

        claim = re.sub(r"\s+", " ", claim).strip(" \t\r\n-•")
        # Selector-proposed claims may be concise (for example,
        # "AI can help farmers monitor crop health."). Keep a modest
        # minimum here; extract_candidate_claims applies stricter
        # sentence-quality rules to automatically extracted fallback text.
        if len(claim) < 25 or len(claim) > 400 or len(claim.split()) < 4:
            continue
        # Claims explicitly proposed by the tool selector are already
        # contextualized by its research prompt. Do not reject them solely
        # because a short query and a concise claim use different wording.
        # Automatically extracted fallback sentences are still screened
        # by is_claim_relevant() inside extract_candidate_claims().
        normalized = claim.lower()
        if any(
            phrase in normalized
            for phrase in (
                "cookie policy", "privacy policy", "terms of service",
                "subscribe to", "sign up for", "read more", "click here",
            )
        ):
            continue
        if len(extract_keywords(claim)) < 4:
            continue

        candidates.append(claim)

    candidates = normalize_string_list(candidates)

    def best_source(claim):
        claim_words = extract_keywords(claim)
        best = None
        best_overlap = 0
        for finding in findings or []:
            if not isinstance(finding, dict):
                continue
            overlap = len(
                claim_words.intersection(
                    extract_keywords(_source_text_for_claim_selection(finding))
                )
            )
            if overlap > best_overlap:
                best_overlap = overlap
                best = finding
        return best

    ranked = sorted(
        candidates,
        key=lambda claim: _claim_quality_score(claim, best_source(claim)),
        reverse=True,
    )

    selected = []
    for claim in ranked:
        if any(_claims_are_too_similar(claim, prior) for prior in selected):
            continue
        selected.append(claim)
        if len(selected) >= max_claims:
            break

    return selected


def extract_candidate_claims(
    findings: list,
    research_query: str,
    max_claims: int = MAX_CLAIMS,
) -> list[str]:
    """
    Extract factual sentence candidates from findings, then rank and diversify
    them instead of returning the first sentences encountered.
    """
    candidates = []

    for finding in findings or []:
        if not isinstance(finding, dict):
            continue

        content = finding.get("content") or finding.get("raw_content") or ""
        if not isinstance(content, str) or not content.strip():
            continue

        sentences = re.split(r"(?<=[.!?])\s+|\n+", content.strip())
        for sentence in sentences:
            sentence = re.sub(r"\s+", " ", sentence).strip(" \t\r\n-•")
            if len(sentence) < 55 or len(sentence) > 400:
                continue
            if len(sentence.split()) < 9:
                continue

            normalized = sentence.lower()
            if any(
                term in normalized
                for term in (
                    "cookie policy", "privacy policy", "terms of service",
                    "subscribe to", "sign up for", "read more", "click here",
                )
            ):
                continue

            if is_claim_relevant(sentence, research_query, finding):
                candidates.append(sentence)

    return select_diverse_claims(
        candidates,
        research_query=research_query,
        max_claims=max_claims,
        findings=findings,
    )


# ==================================================
# 10. TOOL EXECUTOR NODE
# ==================================================

def tool_executor_node(state: ResearchState):

    print("\n--- TOOL EXECUTOR NODE ---")

    selected_tools = state.get("selected_tools", [])
    selected_queries = state.get("selected_search_queries", [])

    current_iteration = state.get("iteration", 0) + 1

    previous_findings = retrieve_research_memory(state)

    all_results = []

    claims_to_verify = list(state.get("claims_to_verify", []))
    fact_check_results = list(state.get("fact_check_results", []))

    # The normal graph path arrives with tools already selected. Direct node
    # execution (including offline tests) may not; select tools as a fallback.
    if not selected_tools:
        selector_findings = deduplicate_findings(
            retrieve_research_memory(state) + state.get("findings", [])
        )
        selector_summary = "\n".join(
            f"{item.get('title', '')}: {item.get('content', '')[:250]}"
            for item in selector_findings[-8:]
        )
        fallback_selection = select_tools(
            query=state["query"],
            planned_search_queries=state.get("search_queries", []),
            available_urls=[],
            findings_summary=selector_summary,
            memory_available=bool(selector_findings),
            iteration=current_iteration,
        )
        if isinstance(fallback_selection, dict):
            selected_tools = normalize_string_list(
                fallback_selection.get("selected_tools", [])
            )
            selected_queries = normalize_string_list(
                fallback_selection.get("search_queries", [])
            )
            claims_to_verify.extend(
                normalize_string_list(
                    fallback_selection.get("claims_to_verify", [])
                )
            )

    api_limit_reached = bool(state.get("api_limit_reached", False))
    api_limit_error = state.get("api_limit_error", "")

    search_errors = list(state.get("search_errors", []))
    page_reader_errors = list(state.get("page_reader_errors", []))

    # --------------------------------------------------
    # TOOL 1: WEB SEARCH
    # --------------------------------------------------

    if "web_search" in selected_tools:

        print("\nExecuting Web Search...")

        for index, search_query in enumerate(selected_queries, start=1):

            print(f"\nSearch {index}: {search_query}")

            # Guard against irrelevant searches.
            if not extract_keywords(search_query).intersection(
                extract_keywords(state["query"])
            ):
                print("Skipping unrelated search query.")
                continue

            try:
                results = search_web(
                    search_query,
                    max_results=5,
                )

                if not isinstance(results, list):
                    results = []

                for result in results:

                    if not isinstance(result, dict):
                        continue

                    result.setdefault("search_query", search_query)
                    all_results.append(result)

                print("Results collected:", len(results))

            except Exception as error:

                search_errors.append({
                    "query": search_query,
                    "error": str(error),
                })

                print("Search failed:", error)

    all_results = deduplicate_findings(all_results)

    available_urls = [
        item["url"]
        for item in all_results
        if item.get("url")
    ]

    # Historical memory is deliberately NOT merged into current evidence.
    # It may inform tool selection, but only findings collected during this
    # research run can be evaluated, fact-checked, or included in its report.
    existing_findings = deduplicate_findings(
        state.get("findings", [])
    )

    # --------------------------------------------------
    # TOOL 2: ADDITIONAL TOOL SELECTION
    # --------------------------------------------------

    additional_tools = []
    urls_to_read = []

    if available_urls:

        print("\n--- ADDITIONAL TOOL SELECTION ---")

        findings_for_selection = (
            existing_findings + all_results
        )

        findings_summary = "\n".join(
            f"Title: {item.get('title', '')}\n"
            f"Content: {item.get('content', '')[:300]}"
            for item in findings_for_selection[-10:]
        )

        page_selection = select_tools(
            query=state["query"],
            planned_search_queries=[],
            available_urls=available_urls[:10],
            findings_summary=findings_summary,
            memory_available=bool(previous_findings),
            iteration=current_iteration,
        )

        if not isinstance(page_selection, dict):
            page_selection = {}

        additional_tools = normalize_string_list(
            page_selection.get("selected_tools", [])
        )

        proposed_urls = normalize_string_list(
            page_selection.get("urls_to_read", [])
        )

        # Only allow URLs that came from the current search results.
        urls_to_read = [
            url for url in proposed_urls
            if url in available_urls
        ]

        selected_claims = normalize_string_list(
            page_selection.get("claims_to_verify", [])
        )

        claims_to_verify.extend(selected_claims)

        print("Additional selected tools:", additional_tools)
        print("URLs selected for reading:", urls_to_read)
        print("Claims selected for verification:", claims_to_verify)

    # --------------------------------------------------
    # TOOL 3: PAGE READER
    # --------------------------------------------------

    if "page_reader" in additional_tools:

        print("\nExecuting Page Reader...")

        for result in all_results:

            url = result.get("url")

            if url not in urls_to_read:
                continue

            print("\nReading webpage:", url)

            try:
                page_data = read_webpage(url)

                if not isinstance(page_data, dict):
                    raise ValueError(
                        "Page Reader returned an invalid response."
                    )

                if page_data.get("success"):

                    extracted_content = page_data.get("content", "")

                    if (
                        isinstance(extracted_content, str)
                        and extracted_content.strip()
                    ):

                        result["content"] = extracted_content
                        result["content_source"] = "page_reader"
                        result["page_read_success"] = True
                        result["content_type"] = page_data.get(
                            "content_type"
                        )

                        result.pop("page_read_error", None)

                        print("Webpage content extracted successfully!")

                    else:

                        result["page_read_success"] = False
                        result["page_read_error"] = (
                            "Page Reader returned empty content."
                        )

                else:

                    result["page_read_success"] = False

                    result["page_read_error"] = page_data.get(
                        "error",
                        "Unknown extraction error."
                    )

                    print(
                        "Could not read webpage:",
                        result["page_read_error"]
                    )

                    page_reader_errors.append({
                        "url": url,
                        "error": result["page_read_error"],
                    })

            except Exception as error:

                result["page_read_success"] = False
                result["page_read_error"] = str(error)

                page_reader_errors.append({
                    "url": url,
                    "error": str(error),
                })

                print("Page reading failed:", error)

    # --------------------------------------------------
    # MERGE FINDINGS
    # --------------------------------------------------

    updated_findings = deduplicate_findings(
        existing_findings + all_results
    )

    # --------------------------------------------------
    # SAVE CURRENT RESULTS TO SQLITE
    # --------------------------------------------------

    for result in all_results:

        url = result.get("url")

        if not url:
            continue

        try:
            save_finding(
                query=state["query"],
                title=result.get("title", ""),
                url=url,
                content=result.get("content", ""),
                session_id=state["session_id"],
                content_source=result.get("content_source", "unknown"),
                page_read_success=result.get("page_read_success", False),
                content_type=result.get("content_type"),
                page_read_error=result.get("page_read_error"),
            )

        except Exception as error:
            print("Could not save finding:", error)

    # --------------------------------------------------
    # TOOL 4: FACT CHECKER
    # --------------------------------------------------

    already_checked = {
        (item.get("claim") or "").strip().lower()
        for item in fact_check_results
        if isinstance(item, dict)
    }

    claims_to_verify = normalize_string_list(
        claims_to_verify
    )

    # Reject claims unrelated to the research topic.
    relevant_claims = []

    for claim in claims_to_verify:

        if is_claim_relevant(claim, state["query"]):
            relevant_claims.append(claim)

        else:
            print(
                "\nRejected unrelated claim:",
                claim[:150]
            )

    # Preserve all relevant claims explicitly supplied by the state or selector.
    # Do not run these through the sentence-diversity heuristic: concise but
    # valid claims (for example, "AI can identify crop diseases.") can be
    # incorrectly dropped by keyword-count or similarity thresholds.
    # Automatic source-sentence extraction below remains quality-filtered.
    claims_to_verify = normalize_string_list(relevant_claims, max_items=MAX_CLAIMS)

    # If the selector supplies no usable claims, extract relevant factual sentences.
    if not claims_to_verify:
        # Use one high-quality fallback claim when the selector did not
        # explicitly nominate claims. This avoids fact-checking several
        # similar sentences from the same small set of findings.
        fallback_claims = extract_candidate_claims(
            updated_findings,
            research_query=state["query"],
            max_claims=1,
        )

        if fallback_claims:
            print(
                "\nUsing ranked, topic-filtered and diversified "
                "source sentences as fallback claims."
            )
            claims_to_verify = fallback_claims

    new_claims = [
        claim for claim in claims_to_verify
        if claim.strip().lower() not in already_checked
    ][:MAX_CLAIMS]

    if new_claims and updated_findings:

        print("\nExecuting Fact Checker...")

        for claim in new_claims:

            if api_limit_reached:

                fact_check_results.append(
                    make_not_attempted_fact_check(
                        claim,
                        api_limit_error
                        or "An API limit was reached earlier."
                    )
                )

                continue

            print("\nChecking claim:", claim)

            try:
                result = fact_check_claim(
                    claim=claim,
                    existing_findings=updated_findings,
                    search_if_needed=False,
                    max_sources=8,
                )

                is_valid, validation_error = (
                    validate_fact_check_result(result)
                )

                if is_valid:

                    result["status"] = "completed"
                    result.pop("error", None)

                else:

                    failed = make_failed_fact_check(
                        claim,
                        validation_error
                        or "Invalid Fact Checker response."
                    )

                    if isinstance(result, dict):
                        failed["raw_result"] = result

                    result = failed

                fact_check_results.append(result)

            except Exception as error:

                fact_check_results.append(
                    make_failed_fact_check(claim, error)
                )

                print("Fact-check failed:", error)

                if is_api_limit_error(error):

                    api_limit_reached = True
                    api_limit_error = str(error)

                    print(
                        "Provider API limit detected. "
                        "Remaining checks will not be attempted."
                    )

    elif claims_to_verify and not updated_findings:

        for claim in new_claims:

            fact_check_results.append(
                make_not_attempted_fact_check(
                    claim,
                    "No research findings were available."
                )
            )

    print("\nTotal new search results:", len(all_results))
    print("Total unique findings:", len(updated_findings))
    print("Total fact-check results:", len(fact_check_results))

    return {
        "findings": updated_findings,
        "iteration": current_iteration,
        "claims_to_verify": claims_to_verify,
        "fact_check_results": fact_check_results,
        "api_limit_reached": api_limit_reached,
        "api_limit_error": api_limit_error,
        "search_errors": search_errors,
        "page_reader_errors": page_reader_errors,
    }


# ==================================================
# 11. AI EVALUATOR NODE
# ==================================================

def evaluator_node(state: ResearchState):

    print("\n--- AI EVALUATOR NODE ---")

    if state.get("api_limit_reached"):

        reason = (
            "Research evaluation was skipped because the provider "
            "reached an API rate or usage limit."
        )

        print(reason)

        return {
            # Compatibility stop-signal: True tells the graph to stop.
            # research_status remains "incomplete" because sufficiency is unknown.
            "research_complete": True,
            "evaluator_attempts": state.get("evaluator_attempts", 0),
            "evaluation_reasoning": reason,
            "missing_information": (
                "Research sufficiency could not be evaluated."
            ),
            "search_queries": [],
            "evaluator_status": "skipped_api_limit",
            "evaluator_error": state.get("api_limit_error", ""),
            "research_status": "incomplete",
        }

    findings_summary = ""

    for index, finding in enumerate(
        state.get("findings", [])[-8:],
        start=1,
    ):

        findings_summary += f"""
Finding {index}:
Title: {finding.get('title')}
Content: {finding.get('content', '')[:500]}
URL: {finding.get('url')}
"""

    fact_check_summary = json.dumps(
        state.get("fact_check_results", []),
        ensure_ascii=False,
        indent=2,
    )

    search_errors = json.dumps(
        state.get("search_errors", []),
        ensure_ascii=False,
    )

    page_errors = json.dumps(
        state.get("page_reader_errors", []),
        ensure_ascii=False,
    )

    prompt = f"""
You are an expert research quality evaluator.

ORIGINAL RESEARCH QUESTION:
{state['query']}

RESEARCH PLAN:
{state.get('research_plan', '')}

CURRENT ITERATION:
{state.get('iteration', 0)}

COLLECTED EVIDENCE:
{findings_summary}

FACT-CHECKING RESULTS:
{fact_check_summary}

SEARCH ERRORS:
{search_errors}

PAGE READER ERRORS:
{page_errors}

Evaluate whether the collected evidence is sufficient to answer the USER'S ORIGINAL RESEARCH QUESTION.
The original question is the priority. The research plan is a guide, not a checklist that every
subtopic must be exhaustively completed.

DECISION RULES:

1. Decide whether the main question can now be answered with the collected evidence.
2. Prefer a useful, evidence-qualified answer over endless research for perfect coverage.
3. Mark research_complete=true when the main question is reasonably answerable, even if
   secondary topics or optional future directions remain incomplete.
4. Mark research_complete=false only when a key part of the original question cannot yet
   be answered and another targeted search is likely to materially improve the answer.
5. Do not demand regulatory, economic, future-trend, or other dimensions unless they are
   genuinely necessary to answer the original question.
6. Treat source access failures as limitations. They do not automatically require another
   iteration when enough other relevant evidence exists.
7. Do not treat failed or not-attempted fact checks as completed assessments.
8. Do not treat high confidence scores as proof.
9. Do not mark research complete merely because a large number of sources were collected.
10. If another iteration is genuinely necessary, provide no more than 2 highly targeted
    additional queries. Do not repeat searches already completed.
11. If the evidence is adequate but imperfect, mark research_complete=true and describe
    the remaining gaps in missing_information so the final report can disclose them.
12. If the research is incomplete and no useful new query can be proposed, mark
    research_complete=false and return an empty additional_queries list.

Return exactly one valid JSON object:

{{
    "research_complete": true,
    "reasoning": "Explain the evaluation",
    "missing_information": "Describe missing information",
    "additional_queries": []
}}

Return JSON only, without Markdown fences.
"""

    try:

        response = invoke_json(
            prompt,
            EvaluationOutput,
        )

        additional_queries = normalize_string_list(
            response.additional_queries,
            max_items=2,
        )

        # Reject additional queries unrelated to the original topic.
        topic_words = extract_keywords(state["query"])

        additional_queries = [
            item for item in additional_queries
            if topic_words.intersection(extract_keywords(item))
        ]

        # If evaluator says incomplete but provides no next queries,
        # the workflow cannot continue productively.
        if not response.research_complete and not additional_queries:

            print(
                "Evaluator found missing information but did not "
                "provide additional search queries."
            )

            status = "incomplete_no_queries"

        else:
            status = "completed"

        print("\nAI Evaluation:", response.reasoning)
        print("Missing information:", response.missing_information)
        print("Research complete:", response.research_complete)

        return {
            "research_complete": response.research_complete,
            "evaluation_reasoning": response.reasoning,
            "missing_information": response.missing_information,
            "search_queries": additional_queries,
            "evaluator_status": status,
            "evaluator_error": "",
            "evaluator_attempts": state.get("evaluator_attempts", 0) + 1,
            "research_status": (
                "completed"
                if response.research_complete
                else "in_progress"
            ),
        }

    except Exception as error:

        print("\nEvaluator failed:", error)

        if is_content_filter_error(error):
            status = "failed_content_filter"

        elif is_api_limit_error(error):
            status = "failed_api_limit"

        else:
            status = "failed"

        return {
            "research_complete": False,
            "evaluation_reasoning": (
                "The evaluator did not complete successfully. "
                "Collected findings have been preserved."
            ),
            "missing_information": (
                "Research sufficiency could not be established."
            ),
            "search_queries": [],
            "api_limit_reached": (
                True if status == "failed_api_limit" else False
            ),
            "api_limit_error": (
                str(error) if status == "failed_api_limit" else ""
            ),
            "evaluator_status": status,
            "evaluator_error": str(error),
            "evaluator_attempts": state.get("evaluator_attempts", 0) + 1,
            "research_status": "incomplete",
        }


# ==================================================
# 12. RESEARCH DECISION
# ==================================================

def research_decision(state: ResearchState):

    print("\n--- RESEARCH DECISION ---")

    evaluator_status = state.get("evaluator_status", "")
    evaluator_attempts = state.get("evaluator_attempts", 0)

    # Provider limits are terminal for this run. Preserve findings and
    # generate a qualified report.
    if state.get("api_limit_reached") or evaluator_status in {
        "failed_api_limit",
        "skipped_api_limit",
    }:
        print("API limit reached. Proceeding to report.")
        return "generate_report"

    # Retry one ordinary evaluator failure once.
    if evaluator_status == "failed":
        if evaluator_attempts < 2:
            print("Evaluator failed. Retrying evaluation once.")
            return "retry_evaluator"

        print("Evaluator retry failed. Proceeding with limitations.")
        return "generate_report"

    # Do not retry content-filter failures.
    if evaluator_status == "failed_content_filter":
        print("Evaluator was blocked by a content filter. Proceeding to report.")
        return "generate_report"

    if evaluator_status == "incomplete_no_queries":
        print("No useful follow-up query was provided. Proceeding to report.")
        return "generate_report"

    if state.get("iteration", 0) >= MAX_ITERATIONS:
        print("Maximum research iterations reached.")
        return "generate_report"

    if state.get("research_complete"):
        print("Research marked complete.")
        return "generate_report"

    if not state.get("search_queries"):
        print("No additional search queries available.")
        return "generate_report"

    return "research_again"


# ==================================================
# 13. REPORT GENERATOR NODE
# ==================================================

def report_node(state: ResearchState):

    print("\n--- REPORT GENERATOR NODE ---")

    report_error = ""

    try:
        report = generate_report(state)

        if not isinstance(report, str):
            report = str(report)

        if not report.strip():
            raise ValueError("Report Generator returned an empty report.")

    except Exception as error:

        report_error = str(error)

        print("Report generation failed:", error)

        # Preserve findings even if the report model fails.
        report = f"""# Research Report

## Research Question

{state.get('query', '')}

## Research Status

Incomplete — the report generator did not complete successfully.

## Research Plan

{state.get('research_plan', '')}

## Collected Findings

"""

        for index, finding in enumerate(
            state.get("findings", []),
            start=1,
        ):

            report += f"""
### Finding {index}: {finding.get('title', 'Untitled')}

{finding.get('content', '')[:1500]}

Source: {finding.get('url', '')}

"""

    # --------------------------------------------------
    # EXECUTION LIMITATIONS
    # --------------------------------------------------

    failed_checks = [
        item
        for item in state.get("fact_check_results", [])
        if isinstance(item, dict)
        and item.get("status") in {"failed", "not_attempted"}
    ]

    failed_count = sum(
        item.get("status") == "failed"
        for item in failed_checks
    )

    skipped_count = sum(
        item.get("status") == "not_attempted"
        for item in failed_checks
    )

    evaluator_status = state.get("evaluator_status", "")

    notes = []

    if failed_count or skipped_count:

        notes.append(
            f"Fact-checking execution: {failed_count} assessment(s) "
            f"failed and {skipped_count} claim(s) were not attempted. "
            "These claims must not be interpreted as verified "
            "or contradicted."
        )

    if evaluator_status != "completed":

        notes.append(
            "Research evaluation did not complete successfully. "
            "The report may not cover every required research dimension."
        )

    if state.get("search_errors"):

        notes.append(
            f"{len(state['search_errors'])} web search operation(s) failed."
        )

    if state.get("page_reader_errors"):

        notes.append(
            f"{len(state['page_reader_errors'])} webpage extraction "
            "operation(s) failed."
        )

    if report_error:

        notes.append(
            f"Report generation error: {report_error}"
        )

    if notes:

        report = (
            report.rstrip()
            + "\n\n## Research Execution Limitations\n\n"
            + "\n\n".join(f"- {note}" for note in notes)
            + "\n"
        )

    # Determine actual workflow status.
    if report_error:
        final_status = "report_generation_failed"

    elif evaluator_status == "completed" and state.get("research_complete"):
        final_status = "completed"

    else:
        final_status = "incomplete"

    print("\nFinal research status:", final_status)

    if final_status == "completed":
        print("Research completed successfully.")

    else:
        print("Research stopped with limitations. Review the report.")

    return {
        "final_report": report,
        "research_status": final_status,
        "report_error": report_error,
    }


# ==================================================
# 14. BUILD LANGGRAPH WORKFLOW
# ==================================================

graph_builder = StateGraph(ResearchState)

graph_builder.add_node("planner", planner_node)
graph_builder.add_node("tool_selector", tool_selector_node)
graph_builder.add_node("tool_executor", tool_executor_node)
graph_builder.add_node("evaluator", evaluator_node)
# Separate retry node avoids a self-loop in the graph visualization/layout.
graph_builder.add_node("evaluator_retry", evaluator_node)
graph_builder.add_node("report", report_node)

graph_builder.add_edge(START, "planner")
graph_builder.add_edge("planner", "tool_selector")
graph_builder.add_edge("tool_selector", "tool_executor")
graph_builder.add_edge("tool_executor", "evaluator")

decision_routes = {
    "research_again": "tool_selector",
    "retry_evaluator": "evaluator_retry",
    "generate_report": "report",
}

graph_builder.add_conditional_edges(
    "evaluator",
    research_decision,
    decision_routes,
)

# The retry node runs the same evaluator logic without creating a graph
# self-loop. Its decision routes cannot trigger another retry because the
# evaluator_attempts counter is incremented by evaluator_node.
graph_builder.add_conditional_edges(
    "evaluator_retry",
    research_decision,
    {
        "research_again": "tool_selector",
        "retry_evaluator": "report",
        "generate_report": "report",
    },
)

graph_builder.add_edge("report", END)

research_graph = graph_builder.compile()


# ==================================================
# 15. INITIAL RESEARCH STATE
# ==================================================

initial_state = {
    "query": "Impact of Artificial Intelligence on the Indian IT industry",
    "session_id": str(uuid.uuid4()),

    "search_queries": [],
    "research_plan": "",
    "findings": [],

    "iteration": 0,
    "research_complete": False,
    "evaluation_reasoning": "",
    "missing_information": "",
    "final_report": "",

    "selected_tools": [],
    "selected_search_queries": [],
    "tool_selection_reasoning": "",

    "claims_to_verify": [],
    "fact_check_results": [],

    "api_limit_reached": False,
    "api_limit_error": "",

    "evaluator_status": "",
    "evaluator_error": "",
    "evaluator_attempts": 0,

    "search_errors": [],
    "page_reader_errors": [],

    "research_status": "not_started",
    "research_errors": [],
}


# ==================================================
# 16. RUN RESEARCH AGENT
# ==================================================

if __name__ == "__main__":

    result = research_graph.invoke(initial_state)

    print("\n========== AI GENERATED RESEARCH REPORT ==========")

    print(result.get("final_report", "No report generated."))

    print("\nResearch status:", result.get("research_status"))

    with open(
        "research_report.md",
        "w",
        encoding="utf-8",
    ) as file:

        file.write(
            result.get("final_report", "No report generated.")
        )

    print("\nReport saved as research_report.md")
