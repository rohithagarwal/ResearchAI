
import os
from urllib.parse import urlsplit, urlunsplit

from dotenv import load_dotenv
from tavily import TavilyClient


# ==========================================
# 1. INITIALIZATION
# ==========================================

load_dotenv()


def get_tavily_client():
    """
    Create the Tavily client only when a search is requested.
    Importing this module will not make an API call or
    require the API key.
    """

    api_key = os.getenv("TAVILY_API_KEY")

    if not api_key:
        raise ValueError(
            "TAVILY_API_KEY not found. Check your .env file."
        )

    return TavilyClient(api_key=api_key)


# ==========================================
# 2. URL NORMALIZATION
# ==========================================

def normalize_url(url: str) -> str:
    """
    Normalize URLs for duplicate detection.
    """

    if not url:
        return ""

    try:
        parts = urlsplit(url.strip())

        normalized_path = parts.path.rstrip("/")

        normalized = urlunsplit((
            parts.scheme.lower(),
            parts.netloc.lower(),
            normalized_path,
            parts.query,
            ""
        ))

        return normalized

    except ValueError:
        return url.strip()


# ==========================================
# 3. CLEAN SEARCH RESULTS
# ==========================================

def clean_search_results(results: list) -> list:
    """
    Standardize Tavily search results.

    Search-result content is explicitly identified
    as a search snippet, not a successfully read page.
    """

    cleaned_results = []
    seen_urls = set()

    for result in results:

        if not isinstance(result, dict):
            continue

        title = result.get("title") or ""
        url = result.get("url") or ""

        content = (
            result.get("content")
            or result.get("raw_content")
            or ""
        )

        published_date = (
            result.get("published_date")
            or result.get("date")
        )

        score = result.get("score")

        if not url:
            continue

        normalized_url = normalize_url(url)

        if not normalized_url or normalized_url in seen_urls:
            continue

        seen_urls.add(normalized_url)

        cleaned_results.append({
            "title": str(title).strip(),
            "url": str(url).strip(),

            # Available search-result text
            "content": str(content).strip(),

            # Explicit content tracking
            "content_source": (
                "search_snippet" if str(content).strip() else "none"
            ),

            # A search result is not a successful page read
            "page_read_success": False,

            # Page Reader will populate this later
            "content_type": None,

            "published_date": published_date,
            "score": score
        })

    return cleaned_results


# ==========================================
# 4. WEB SEARCH FUNCTION
# ==========================================

def search_web(
    query: str,
    max_results: int = 5,
    search_depth: str = "basic"
) -> list:
    """
    Search the internet using Tavily.

    Returns standardized search results.
    """

    if not isinstance(query, str) or not query.strip():
        print("Search skipped: query is empty.")
        return []

    if not isinstance(max_results, int) or not 1 <= max_results <= 20:
        raise ValueError(
            "max_results must be an integer between 1 and 20."
        )

    if search_depth not in ("basic", "advanced"):
        raise ValueError(
            "search_depth must be 'basic' or 'advanced'."
        )

    print(f"\nSearching Tavily for: {query}")

    try:
        # Client is created only when this function is called.
        tavily = get_tavily_client()

        response = tavily.search(
            query=query.strip(),
            search_depth=search_depth,
            max_results=max_results
        )

        raw_results = response.get("results", [])

        cleaned_results = clean_search_results(raw_results)

        print(
            f"Search successful: "
            f"{len(cleaned_results)} unique results found."
        )

        return cleaned_results

    except Exception as error:
        print(f"Tavily search failed: {error}")
        return []


# ==========================================
# 5. STANDALONE TEST
# ==========================================

if __name__ == "__main__":

    # WARNING: Running this standalone test makes a live Tavily API call.
    # Do not run it during the current offline migration.

    test_query = "Climate change impact on global agriculture"

    results = search_web(
        query=test_query,
        max_results=3,
        search_depth="basic"
    )

    print("\n========== SEARCH RESULTS ==========")

    for index, result in enumerate(results, start=1):

        print(f"\nResult {index}")

        print("Title:", result["title"])
        print("URL:", result["url"])
        print("Published Date:", result["published_date"])
        print("Score:", result["score"])
        print("Content Source:", result["content_source"])
        print("Page Read Success:", result["page_read_success"])
        print("Content Type:", result["content_type"])

        print(
            "Content:",
            result["content"][:300]
        )

    print("\nTotal unique results:", len(results))
