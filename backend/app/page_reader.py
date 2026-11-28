
import requests
from io import BytesIO
from urllib.parse import urlparse

from bs4 import BeautifulSoup
from requests.exceptions import RequestException
from pypdf import PdfReader

from app.search_tool import search_web


# ==========================================
# 1. CONFIGURATION
# ==========================================

REQUEST_TIMEOUT = 15
MAX_CONTENT_LENGTH = 20000
MAX_PDF_PAGES = 30

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; AIResearchAgent/1.0)"
}


# ==========================================
# 2. URL VALIDATION
# ==========================================

def validate_url(url: str) -> bool:
    """
    Allow only HTTP and HTTPS URLs.
    """

    if not isinstance(url, str) or not url.strip():
        return False

    try:
        parsed = urlparse(url)

        return (
            parsed.scheme in ("http", "https")
            and bool(parsed.netloc)
        )

    except ValueError:
        return False


# ==========================================
# 3. HTML CONTENT EXTRACTION
# ==========================================

def extract_html_content(html: str) -> str:
    """
    Extract readable text from an HTML document.
    """

    soup = BeautifulSoup(html, "html.parser")

    # Remove unnecessary elements
    for element in soup([
        "script",
        "style",
        "nav",
        "footer",
        "header",
        "aside",
        "noscript",
        "svg",
        "form"
    ]):
        element.decompose()

    # Remove common advertisement and navigation containers
    for element in soup.select(
        ".advertisement, .ads, .sidebar, .cookie-banner, "
        ".navigation, .social-share"
    ):
        element.decompose()

    page_text = soup.get_text(
        separator=" ",
        strip=True
    )

    return page_text[:MAX_CONTENT_LENGTH]


# ==========================================
# 4. PDF CONTENT EXTRACTION
# ==========================================

def extract_pdf_content(pdf_bytes: bytes) -> str:
    """
    Extract readable text from a PDF document.

    Reads at most MAX_PDF_PAGES to prevent excessive processing.
    """

    pdf_file = BytesIO(pdf_bytes)

    reader = PdfReader(pdf_file)

    extracted_pages = []

    total_pages = min(
        len(reader.pages),
        MAX_PDF_PAGES
    )

    for page_number in range(total_pages):

        try:
            page = reader.pages[page_number]

            page_text = page.extract_text() or ""

            if page_text.strip():

                extracted_pages.append(
                    f"\n--- Page {page_number + 1} ---\n"
                    f"{page_text}"
                )

        except Exception as error:

            print(
                f"Could not extract PDF page "
                f"{page_number + 1}: {error}"
            )

    content = "\n".join(extracted_pages)

    return content[:MAX_CONTENT_LENGTH]


# ==========================================
# 5. WEB PAGE READER
# ==========================================

def read_webpage(url: str) -> dict:
    """
    Read a webpage or PDF and extract its text.

    Returns a consistent dictionary containing:
    - url
    - content
    - success
    - content_type
    - error (when applicable)
    """

    if not validate_url(url):

        return {
            "url": url,
            "content": "",
            "success": False,
            "content_type": None,
            "error": "Invalid URL. Only HTTP and HTTPS are supported."
        }

    try:

        response = requests.get(
            url,
            timeout=REQUEST_TIMEOUT,
            headers=HEADERS
        )

        response.raise_for_status()

        content_type = (
            response.headers.get("Content-Type", "")
            .lower()
        )

        # Check whether the response is a PDF
        is_pdf = (
            "application/pdf" in content_type
            or response.content[:5] == b"%PDF-"
            or url.lower().split("?")[0].endswith(".pdf")
        )

        # ==================================
        # PDF PROCESSING
        # ==================================

        if is_pdf:

            print("PDF detected. Extracting PDF text...")

            page_text = extract_pdf_content(response.content)

            if not page_text.strip():

                return {
                    "url": url,
                    "content": "",
                    "success": False,
                    "content_type": "pdf",
                    "error": (
                        "No readable PDF text found. "
                        "The PDF may be scanned or image-based."
                    )
                }

            return {
                "url": url,
                "content": page_text,
                "success": True,
                "content_type": "pdf"
            }

        # ==================================
        # HTML PROCESSING
        # ==================================

        if "html" not in content_type and not response.text.strip():

            return {
                "url": url,
                "content": "",
                "success": False,
                "content_type": content_type,
                "error": "The webpage returned no readable content."
            }

        print("HTML webpage detected. Extracting text...")

        page_text = extract_html_content(response.text)

        if not page_text.strip():

            return {
                "url": url,
                "content": "",
                "success": False,
                "content_type": "html",
                "error": "No readable text found on the webpage."
            }

        return {
            "url": url,
            "content": page_text,
            "success": True,
            "content_type": "html"
        }

    except requests.exceptions.Timeout:

        return {
            "url": url,
            "content": "",
            "success": False,
            "content_type": None,
            "error": "Request timed out."
        }

    except requests.exceptions.HTTPError as error:

        return {
            "url": url,
            "content": "",
            "success": False,
            "content_type": None,
            "error": f"HTTP error: {error}"
        }

    except RequestException as error:

        return {
            "url": url,
            "content": "",
            "success": False,
            "content_type": None,
            "error": f"Network error: {error}"
        }

    except Exception as error:

        return {
            "url": url,
            "content": "",
            "success": False,
            "content_type": None,
            "error": f"Content extraction failed: {error}"
        }


# ==========================================
# 6. SEARCH AND READ
# ==========================================

def search_and_read(query: str, max_pages: int = 3):
    """
    Search the web and read selected result pages.

    This helper uses Tavily and then reads the first
    max_pages results.
    """

    if not query or not query.strip():

        print("Search skipped: query is empty.")

        return []

    if not isinstance(max_pages, int) or not 1 <= max_pages <= 10:

        raise ValueError(
            "max_pages must be an integer between 1 and 10."
        )

    print("\nSearching the web...")

    try:

        search_results = search_web(
            query,
            max_results=max_pages
        )

    except Exception as error:

        print("Search failed:", error)

        return []

    research_pages = []

    for result in search_results[:max_pages]:

        url = result.get("url")

        if not url:
            continue

        print("\nReading:", url)

        page_data = read_webpage(url)

        if page_data["success"]:

            research_pages.append({
                "title": result.get("title", ""),
                "url": url,
                "content": page_data["content"],
                "content_type": page_data["content_type"],
                "published_date": result.get("published_date"),
                "score": result.get("score")
            })

            print(
                "Successfully extracted:",
                page_data["content_type"]
            )

        else:

            print(
                "Could not read this page:",
                page_data.get("error")
            )

    return research_pages


# ==========================================
# 7. STANDALONE TEST
# ==========================================

if __name__ == "__main__":

    # Direct PDF test: does not consume Tavily credits
    test_url = (
        "https://www.fao.org/fileadmin/user_upload/"
        "rome2007/docs/Climate%20Change%20and%20Agr.pdf"
    )

    print("\n========== PAGE READER TEST ==========")

    result = read_webpage(test_url)

    print("\nSuccess:", result["success"])
    print("Content type:", result["content_type"])

    if result["success"]:

        print("\nExtracted content:")
        print(result["content"][:1500])

    else:

        print("\nError:", result.get("error"))
