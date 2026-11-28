import os
import time
import sqlite3
import ipaddress
from uuid import uuid4
from collections import defaultdict
from threading import Lock

from fastapi import FastAPI, HTTPException, Query, Request, Security, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security.api_key import APIKeyHeader
from pydantic import BaseModel, Field, field_validator

from app.research_graph import research_graph, initial_state
from app.memory_tool import DATABASE_PATH, get_connection


# ==========================================
# 1. INITIALIZE FASTAPI
# ==========================================

app = FastAPI(
    title="ResearchAI API",
    description="API for the autonomous LangGraph Research Agent",
    version="1.1.0"
)


# ==========================================
# 2. SECURITY & RATE LIMITING CONFIGURATION
# ==========================================

# A. Admin API Key Authentication for Private Endpoints
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

def verify_admin_key(api_key: str = Security(api_key_header)):
    """
    Enforces secret API key authentication on private endpoints.
    Protects stored research memory from unauthenticated public access.
    """
    admin_key = os.getenv("ADMIN_API_KEY", "").strip()
    if not admin_key:
        raise HTTPException(
            status_code=401,
            detail="Unauthorized: Admin access is not configured on this server."
        )
    if not api_key or api_key.strip() != admin_key:
        raise HTTPException(
            status_code=401,
            detail="Unauthorized: Invalid or missing X-API-Key header."
        )
    return True


# B. In-Memory Sliding-Window Rate Limiter for Metered Endpoints
#
# NOTE ON RATE LIMITING ARCHITECTURE (DEMO SAFEGUARD vs PRODUCTION):
# This in-memory sliding-window limiter is a lightweight demonstration safeguard
# designed to protect free-tier LLM/search API quotas against accidental query bursts
# on a single-instance deployment (e.g. Render free tier).
# Because counters are stored in process memory:
#   - State is ephemeral and resets if the service restarts or re-deploys.
#   - It does not share state across multiple worker processes or horizontal replicas.
# For distributed multi-instance production environments, this should be upgraded
# to an external shared datastore (such as Redis with a token bucket / sliding window
# algorithm) or enforced at an edge API gateway (e.g., Cloudflare Rate Limiting).

RATE_LIMIT_WINDOW_SECONDS = 600  # 10 minutes
MAX_RESEARCH_PER_WINDOW = 5       # Max 5 queries per client per window

_rate_limit_lock = Lock()
_client_requests = defaultdict(list)

def get_client_ip(request: Request) -> str:
    """
    Extracts the client IP address safely, mitigating blind header spoofing.
    
    Security & Anti-Spoofing:
    When running behind reverse proxies (e.g., Render, Cloudflare), incoming requests
    may carry an 'X-Forwarded-For' header. Because untrusted clients can inject arbitrary
    spoofed headers (e.g. 'X-Forwarded-For: 1.1.1.1'), trusting the leftmost IP is insecure.
    Standard reverse proxies append the connecting peer's IP to the end of the chain.
    We parse the IPs from right-to-left, validating each candidate via `ipaddress.ip_address`.
    If no valid IP is found in the header, or if the header is absent, we fall back to
    `request.client.host`.
    """
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        candidates = [p.strip() for p in forwarded.split(",") if p.strip()]
        # Traverse right-to-left: the last entry was appended by the immediate edge proxy
        for candidate in reversed(candidates):
            try:
                ip_obj = ipaddress.ip_address(candidate)
                return str(ip_obj)
            except ValueError:
                continue

    if request.client and request.client.host:
        try:
            return str(ipaddress.ip_address(request.client.host))
        except ValueError:
            pass

    return "127.0.0.1"

def check_research_rate_limit(request: Request):
    """
    Guards the research execution endpoint against quota exhaustion and abuse.
    Enforces a sliding window per client IP.
    """
    client_ip = get_client_ip(request)
    now = time.time()

    with _rate_limit_lock:
        timestamps = [
            t for t in _client_requests[client_ip]
            if now - t < RATE_LIMIT_WINDOW_SECONDS
        ]

        if len(timestamps) >= MAX_RESEARCH_PER_WINDOW:
            retry_after = int(RATE_LIMIT_WINDOW_SECONDS - (now - timestamps[0])) + 1
            raise HTTPException(
                status_code=429,
                detail=(
                    f"Rate limit exceeded. A maximum of {MAX_RESEARCH_PER_WINDOW} "
                    f"research queries are allowed per 10 minutes. "
                    f"Please wait {retry_after} seconds before trying again."
                )
            )

        timestamps.append(now)
        _client_requests[client_ip] = timestamps


# ==========================================
# 2. ENABLE REACT FRONTEND ACCESS
# ==========================================

allowed_origins = [
    "http://localhost:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:5174",
]

extra_origins = os.getenv("ALLOWED_ORIGINS", "")
if extra_origins:
    allowed_origins.extend([
        origin.strip()
        for origin in extra_origins.split(",")
        if origin.strip()
    ])

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==========================================
# 3. REQUEST MODEL
# ==========================================

class ResearchRequest(BaseModel):

    query: str = Field(
        ...,
        min_length=10,
        max_length=1000,
        description="Enter a meaningful research question."
    )

    @field_validator("query", mode="before")
    @classmethod
    def validate_query(cls, value):

        if not isinstance(value, str):
            raise ValueError("Research query must be text.")

        cleaned = value.strip()

        if cleaned.lower() == "string":
            raise ValueError(
                "Please enter an actual research question, not 'string'."
            )

        if len(cleaned) < 10:
            raise ValueError(
                "Research question must contain at least 10 characters."
            )

        return cleaned


# ==========================================
# 4. HEALTH CHECK
# ==========================================

@app.get("/")
def home():
    return {
        "message": "ResearchAI API is running",
        "status": "healthy"
    }


# ==========================================
# 5. START RESEARCH
# ==========================================

@app.post("/api/research")
def start_research(request: ResearchRequest, req: Request):

    # Enforce client rate limiting to guard paid/limited model quotas
    check_research_rate_limit(req)

    query = request.query.strip()

    if not query:
        raise HTTPException(
            status_code=400,
            detail="Research query cannot be empty."
        )

    try:
        print("\n================================")
        print("NEW RESEARCH REQUEST")
        print("================================")
        print("Query:", query)

        state = {
            **initial_state,
            "query": query,
            "session_id": str(uuid4()),
            "search_queries": [],
            "findings": [],
            "iteration": 0,
            "research_complete": False,
            "final_report": "",
            "evaluation_reasoning": "",
            "missing_information": "",
            "selected_tools": [],
            "selected_search_queries": [],
            "tool_selection_reasoning": "",
            "claims_to_verify": [],
            "fact_check_results": []
        }

        result = research_graph.invoke(state)

        # Respect the final status produced by the research graph.
        # Do not label incomplete research or report failures as successful.
        research_status = result.get("research_status") or (
            "completed" if result.get("research_complete", False) else "incomplete"
        )

        if research_status == "completed":
            print("\nResearch completed successfully!")
        elif research_status == "incomplete":
            print("\nResearch finished with incomplete results.")
        else:
            print(f"\nResearch finished with status: {research_status}")

        return {
            "status": research_status,
            "research_status": research_status,
            "session_id": state["session_id"],
            "query": result.get("query", query),
            "research_plan": result.get("research_plan", ""),
            "findings": result.get("findings", []),
            "iteration": result.get("iteration", 0),
            "research_complete": result.get("research_complete", False),
            "evaluation_reasoning": result.get(
                "evaluation_reasoning", ""
            ),
            "missing_information": result.get(
                "missing_information", ""
            ),
            "selected_tools": result.get("selected_tools", []),
            "fact_check_results": result.get(
                "fact_check_results", []
            ),
            "final_report": result.get("final_report", "")
        }

    except Exception as error:

        print("\nResearch execution failed:", str(error))

        raise HTTPException(
            status_code=500,
            detail=f"Research execution failed: {str(error)}"
        )


# ==========================================
# 6. RESEARCH MEMORY DASHBOARD API
# ==========================================

@app.get("/api/memory")
def get_memory_dashboard(
    search: str = Query(default="", max_length=500),
    session_id: str = Query(default="", max_length=100),
    limit: int = Query(default=200, ge=1, le=500),
    authorized: bool = Depends(verify_admin_key)
):
    """
    Read-only dashboard endpoint for SQLite research memory.

    This endpoint does not call the LLM, Tavily, or any external service.
    It returns summary counts, session summaries, and recent findings.
    """

    try:
        has_turso = bool(os.getenv("TURSO_DATABASE_URL") and os.getenv("TURSO_AUTH_TOKEN"))
        if not DATABASE_PATH.exists() and not has_turso:
            return {
                "status": "success",
                "summary": {
                    "total_findings": 0,
                    "total_sessions": 0,
                    "pages_read": 0,
                    "search_snippets": 0
                },
                "sessions": [],
                "findings": []
            }

        search_term = search.strip()
        selected_session = session_id.strip()

        with get_connection() as connection:
            cursor = connection.cursor()

            cursor.execute("""
                SELECT
                    COUNT(*) AS total_findings,
                    COUNT(DISTINCT session_id) AS total_sessions,
                    COALESCE(SUM(
                        CASE WHEN page_read_success = 1 THEN 1 ELSE 0 END
                    ), 0) AS pages_read,
                    COALESCE(SUM(
                        CASE WHEN content_source = 'search_snippet'
                             THEN 1 ELSE 0 END
                    ), 0) AS search_snippets
                FROM research_memory
            """)

            summary_row = cursor.fetchone()

            cursor.execute("""
                SELECT
                    session_id,
                    query,
                    COUNT(*) AS finding_count,
                    SUM(
                        CASE WHEN page_read_success = 1 THEN 1 ELSE 0 END
                    ) AS pages_read,
                    MAX(created_at) AS latest_activity
                FROM research_memory
                GROUP BY session_id, query
                ORDER BY MAX(created_at) DESC
                LIMIT 100
            """)

            session_rows = cursor.fetchall()

            where_parts = []
            params = []

            if selected_session:
                where_parts.append("session_id = ?")
                params.append(selected_session)

            if search_term:
                like_term = f"%{search_term}%"
                where_parts.append("""
                    (
                        query LIKE ?
                        OR COALESCE(title, '') LIKE ?
                        OR COALESCE(url, '') LIKE ?
                        OR COALESCE(content, '') LIKE ?
                    )
                """)
                params.extend([
                    like_term,
                    like_term,
                    like_term,
                    like_term
                ])

            where_sql = (
                "WHERE " + " AND ".join(where_parts)
                if where_parts else ""
            )

            cursor.execute(f"""
                SELECT
                    id,
                    session_id,
                    query,
                    title,
                    url,
                    content,
                    content_source,
                    page_read_success,
                    content_type,
                    page_read_error,
                    created_at
                FROM research_memory
                {where_sql}
                ORDER BY created_at DESC, id DESC
                LIMIT ?
            """, (*params, limit))

            finding_rows = cursor.fetchall()

        summary = {
            "total_findings": summary_row["total_findings"] or 0,
            "total_sessions": summary_row["total_sessions"] or 0,
            "pages_read": summary_row["pages_read"] or 0,
            "search_snippets": summary_row["search_snippets"] or 0
        }

        sessions = [
            {
                "session_id": row["session_id"],
                "query": row["query"],
                "finding_count": row["finding_count"] or 0,
                "pages_read": row["pages_read"] or 0,
                "latest_activity": row["latest_activity"]
            }
            for row in session_rows
        ]

        findings = [
            {
                "id": row["id"],
                "session_id": row["session_id"],
                "query": row["query"],
                "title": row["title"] or "Untitled source",
                "url": row["url"],
                "content": (row["content"] or "")[:1000],
                "content_source": row["content_source"] or "unknown",
                "page_read_success": bool(row["page_read_success"]),
                "content_type": row["content_type"],
                "page_read_error": row["page_read_error"],
                "created_at": row["created_at"]
            }
            for row in finding_rows
        ]

        return {
            "status": "success",
            "summary": summary,
            "sessions": sessions,
            "findings": findings
        }

    except sqlite3.Error as error:
        print("Research memory dashboard database error:", error)
        raise HTTPException(
            status_code=500,
            detail="Could not retrieve research memory from SQLite."
        )

    except Exception as error:
        print("Research memory dashboard error:", error)
        raise HTTPException(
            status_code=500,
            detail=f"Could not load research memory: {str(error)}"
        )
