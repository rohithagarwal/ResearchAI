
import os
import re
import sqlite3
from pathlib import Path
from contextlib import contextmanager
from collections import Counter


# ==================================================
# CONFIGURATION
# ==================================================

DATABASE_NAME = "research_memory.db"
DATABASE_PATH = Path(__file__).resolve().parent.parent / DATABASE_NAME
DEFAULT_SESSION_ID = "default"

TURSO_DATABASE_URL = os.getenv("TURSO_DATABASE_URL", "").strip()
TURSO_AUTH_TOKEN = os.getenv("TURSO_AUTH_TOKEN", "").strip()

STOP_WORDS = {
    "the", "and", "for", "with", "from", "that", "this",
    "what", "when", "where", "which", "who", "how",
    "are", "was", "were", "will", "would", "could",
    "should", "have", "has", "had", "been", "being",
    "about", "into", "their", "there", "these", "those",
    "your", "you", "they", "them", "than", "then",
    "using", "used", "use", "based", "between",
    "research", "current", "latest", "recent"
}


# ==================================================
# LIBSQL TURSO COMPATIBILITY WRAPPERS
# ==================================================

class LibsqlRow(dict):
    """
    Mapping row supporting both key-based access (row['col'])
    and tuple index access (row[0]) for full sqlite3.Row compatibility.
    """
    def __init__(self, cols, values):
        super().__init__(zip(cols, values))
        self._values = tuple(values)

    def __getitem__(self, item):
        if isinstance(item, (int, slice)):
            return self._values[item]
        return super().__getitem__(item)


class LibsqlCursorWrapper:
    """Wraps libsql cursor to return LibsqlRow instances from fetchone and fetchall."""
    def __init__(self, cursor):
        self._cursor = cursor

    def execute(self, sql, params=()):
        return self._cursor.execute(sql, params)

    def executemany(self, sql, seq_of_params):
        return self._cursor.executemany(sql, seq_of_params)

    def executescript(self, sql):
        return self._cursor.executescript(sql)

    def fetchone(self):
        row = self._cursor.fetchone()
        if row is None:
            return None
        cols = [d[0] for d in self._cursor.description]
        return LibsqlRow(cols, row)

    def fetchall(self):
        rows = self._cursor.fetchall()
        if not rows:
            return []
        cols = [d[0] for d in self._cursor.description]
        return [LibsqlRow(cols, r) for r in rows]

    def __iter__(self):
        return iter(self.fetchall())

    def __getattr__(self, name):
        return getattr(self._cursor, name)


class LibsqlConnectionWrapper:
    """Wraps libsql connection to support cursor wrapping and context management."""
    def __init__(self, connection):
        self._conn = connection

    def cursor(self):
        return LibsqlCursorWrapper(self._conn.cursor())

    def execute(self, sql, params=()):
        cur = self.cursor()
        cur.execute(sql, params)
        return cur

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is not None:
            self.rollback()
        else:
            self.commit()
        self.close()

    def __getattr__(self, name):
        return getattr(self._conn, name)


# ==================================================
# 1. DATABASE CONNECTION
# ==================================================

@contextmanager
def get_connection():
    """
    Connects to Turso cloud database if TURSO_DATABASE_URL and TURSO_AUTH_TOKEN
    are present in the environment; otherwise seamlessly falls back to the
    local SQLite database file (DATABASE_PATH).
    """
    turso_url = os.getenv("TURSO_DATABASE_URL", "").strip()
    turso_token = os.getenv("TURSO_AUTH_TOKEN", "").strip()

    if turso_url and turso_token:
        import libsql
        raw_conn = libsql.connect(database=turso_url, auth_token=turso_token)
        wrapped_conn = LibsqlConnectionWrapper(raw_conn)
        try:
            yield wrapped_conn
            wrapped_conn.commit()
        except Exception:
            wrapped_conn.rollback()
            raise
        finally:
            wrapped_conn.close()
    else:
        connection = sqlite3.connect(
            str(DATABASE_PATH),
            timeout=10
        )
        connection.row_factory = sqlite3.Row
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()


# ==================================================
# 2. CREATE OR MIGRATE MEMORY TABLE
# ==================================================

def create_memory_table():

    with get_connection() as connection:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name = 'research_memory'
        """)

        table_exists = cursor.fetchone() is not None

        if not table_exists:
            cursor.execute("""
                CREATE TABLE research_memory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    query TEXT NOT NULL,
                    title TEXT,
                    url TEXT,
                    content TEXT,
                    content_source TEXT DEFAULT 'unknown',
                    page_read_success INTEGER DEFAULT 0,
                    content_type TEXT,
                    page_read_error TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(session_id, query, url)
                )
            """)

        else:
            cursor.execute("PRAGMA table_info(research_memory)")
            columns = {
                row["name"] for row in cursor.fetchall()
            }

            if "session_id" not in columns:
                print("Migrating old research memory table...")

                cursor.execute("""
                    ALTER TABLE research_memory
                    ADD COLUMN session_id TEXT NOT NULL
                    DEFAULT 'default'
                """)

                columns.add("session_id")

            migrations = {
                "content_source": (
                    "ALTER TABLE research_memory "
                    "ADD COLUMN content_source TEXT DEFAULT 'unknown'"
                ),
                "page_read_success": (
                    "ALTER TABLE research_memory "
                    "ADD COLUMN page_read_success INTEGER DEFAULT 0"
                ),
                "content_type": (
                    "ALTER TABLE research_memory "
                    "ADD COLUMN content_type TEXT"
                ),
                "page_read_error": (
                    "ALTER TABLE research_memory "
                    "ADD COLUMN page_read_error TEXT"
                )
            }

            for column_name, sql in migrations.items():
                if column_name not in columns:
                    cursor.execute(sql)
                    print(f"Added memory column: {column_name}")

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_memory_session_query
            ON research_memory(session_id, query)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_memory_url
            ON research_memory(url)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_memory_page_read
            ON research_memory(session_id, query, page_read_success)
        """)

    print("Research memory table is ready!")


# ==================================================
# 3. CONVERT DATABASE ROW TO DICTIONARY
# ==================================================

def row_to_finding(row):
    return {
        "id": row["id"],
        "session_id": row["session_id"],
        "query": row["query"],
        "title": row["title"],
        "url": row["url"],
        "content": row["content"],
        "content_source": row["content_source"] or "unknown",
        "page_read_success": bool(row["page_read_success"]),
        "content_type": row["content_type"],
        "page_read_error": row["page_read_error"],
        "created_at": row["created_at"]
    }


# ==================================================
# 4. SAVE OR UPDATE A RESEARCH FINDING
# ==================================================

def save_finding(
    query,
    title,
    url,
    content,
    session_id=DEFAULT_SESSION_ID,
    content_source="unknown",
    page_read_success=False,
    content_type=None,
    page_read_error=None
):

    if not isinstance(query, str) or not query.strip():
        print("Cannot save finding: query is missing.")
        return False

    if not isinstance(url, str) or not url.strip():
        print("Cannot save finding: URL is missing.")
        return False

    if not isinstance(session_id, str) or not session_id.strip():
        print("Cannot save finding: session ID is missing.")
        return False

    if not isinstance(page_read_success, bool):
        raise ValueError("page_read_success must be a boolean.")

    if content is not None and not isinstance(content, str):
        content = str(content)

    if not isinstance(content_source, str) or not content_source.strip():
        content_source = "unknown"

    with get_connection() as connection:
        cursor = connection.cursor()

        # Check whether the record already exists.
        cursor.execute("""
            SELECT id, content, page_read_success,
                   content_source, content_type, page_read_error
            FROM research_memory
            WHERE session_id = ?
              AND query = ?
              AND url = ?
            LIMIT 1
        """, (
            session_id.strip(),
            query.strip(),
            url.strip()
        ))

        existing = cursor.fetchone()

        if existing:
            new_content = (
                content
                if page_read_success and content
                else (
                    content
                    if content and not existing["content"]
                    else existing["content"]
                )
            )

            new_source = (
                "page_reader"
                if page_read_success
                else (
                    content_source
                    if existing["content_source"] in (None, "unknown")
                    else existing["content_source"]
                )
            )

            new_page_success = (
                bool(existing["page_read_success"])
                or page_read_success
            )

            new_error = (
                None
                if page_read_success
                else (
                    page_read_error
                    if page_read_error
                    else existing["page_read_error"]
                )
            )

            cursor.execute("""
                UPDATE research_memory
                SET title = COALESCE(NULLIF(?, ''), title),
                    content = ?,
                    content_source = ?,
                    page_read_success = ?,
                    content_type = COALESCE(?, content_type),
                    page_read_error = ?
                WHERE id = ?
            """, (
                title,
                new_content,
                new_source,
                int(new_page_success),
                content_type,
                new_error,
                existing["id"]
            ))

        else:
            cursor.execute("""
                INSERT INTO research_memory (
                    session_id,
                    query,
                    title,
                    url,
                    content,
                    content_source,
                    page_read_success,
                    content_type,
                    page_read_error
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                session_id.strip(),
                query.strip(),
                title,
                url.strip(),
                content,
                content_source.strip(),
                int(page_read_success),
                content_type,
                page_read_error
            ))

    print("Research finding saved or updated successfully!")
    return True


# ==================================================
# 5. RETRIEVE CURRENT SESSION FINDINGS
# ==================================================

def get_findings(
    query,
    session_id=DEFAULT_SESSION_ID,
    limit=100
):

    if not isinstance(query, str) or not query.strip():
        return []

    if not isinstance(session_id, str) or not session_id.strip():
        return []

    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
        raise ValueError("limit must be a positive integer.")

    with get_connection() as connection:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT *
            FROM research_memory
            WHERE query = ?
              AND session_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT ?
        """, (
            query.strip(),
            session_id.strip(),
            limit
        ))

        rows = cursor.fetchall()

    return [row_to_finding(row) for row in rows]


# ==================================================
# 6. CROSS-SESSION RELEVANT MEMORY RETRIEVAL
# ==================================================

def _normalize_keyword(word):
    """Normalize common English plurals for safer keyword matching."""
    if len(word) > 5 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 4 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def extract_keywords(query):
    if not isinstance(query, str):
        return []

    words = re.findall(r"[a-zA-Z0-9]+", query.lower())

    keywords = [
        _normalize_keyword(word)
        for word in words
        if len(word) >= 3 and word not in STOP_WORDS
    ]

    return list(dict.fromkeys(keywords))


def _text_keywords(text):
    """Return normalized whole-word tokens from a text field."""
    if not isinstance(text, str):
        return set()

    words = re.findall(r"[a-zA-Z0-9]+", text.lower())

    return {
        _normalize_keyword(word)
        for word in words
        if len(word) >= 3 and word not in STOP_WORDS
    }


def get_related_findings(
    query,
    exclude_session_id=None,
    limit=10,
    min_matches=2
):
    """
    Retrieve relevant findings from previous research sessions.

    Retrieval is intentionally conservative:
    - Uses whole-word token matches, not substring matches.
    - Requires a topic match in the historical query or title.
    - Requires sufficient overlap across the historical query/title/content.
    - Ranks by topic overlap before recency.

    This function does not modify, merge, or delete stored sessions.
    """

    if not isinstance(query, str) or not query.strip():
        return []

    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
        raise ValueError("limit must be a positive integer.")

    if (
        not isinstance(min_matches, int)
        or isinstance(min_matches, bool)
        or min_matches < 1
    ):
        raise ValueError("min_matches must be a positive integer.")

    keywords = extract_keywords(query)

    if not keywords:
        return []

    conditions = []
    parameters = []

    # Candidate discovery remains broad; strict relevance checks happen below.
    for keyword in keywords:
        pattern = f"%{keyword}%"
        conditions.append("""
            (
                LOWER(query) LIKE ?
                OR LOWER(COALESCE(title, '')) LIKE ?
                OR LOWER(COALESCE(content, '')) LIKE ?
            )
        """)
        parameters.extend([pattern, pattern, pattern])

    sql = """
        SELECT *
        FROM research_memory
        WHERE (
            """ + " OR ".join(conditions) + """
        )
    """

    if exclude_session_id:
        sql += " AND session_id <> ? "
        parameters.append(exclude_session_id)

    sql += """
        ORDER BY created_at DESC, id DESC
        LIMIT 1000
    """

    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute(sql, parameters)
        rows = cursor.fetchall()

    query_words = set(keywords)
    required_matches = min(min_matches, len(query_words))
    scored = []

    for row in rows:
        finding = row_to_finding(row)

        historical_query_words = _text_keywords(
            finding.get("query") or ""
        )
        title_words = _text_keywords(
            finding.get("title") or ""
        )
        content_words = _text_keywords(
            finding.get("content") or ""
        )

        # A historical record must match the topic in its own query/title.
        # Content-only overlap is too permissive and caused cross-topic leakage.
        topic_matches = query_words.intersection(
            historical_query_words.union(title_words)
        )

        if not topic_matches:
            continue

        content_matches = query_words.intersection(content_words)
        all_matches = topic_matches.union(content_matches)

        if len(all_matches) < required_matches:
            continue

        # One broad topic/title match is not enough by itself.
        # In that case, require at least two additional matching content terms.
        if len(topic_matches) < min(2, len(query_words)):
            if len(content_matches) < 2:
                continue

        # Weight original query/title matches more heavily than body mentions.
        topic_score = len(topic_matches) / len(query_words)
        content_score = len(content_matches) / len(query_words)
        combined_score = (0.75 * topic_score) + (0.25 * content_score)

        # Exact historical research-question matches receive a modest boost.
        if (
            finding.get("query", "").strip().casefold()
            == query.strip().casefold()
        ):
            combined_score += 0.25

        scored.append((combined_score, finding))

    scored.sort(
        key=lambda item: (
            item[0],
            item[1].get("created_at") or "",
            item[1].get("id") or 0,
        ),
        reverse=True,
    )

    return [
        finding
        for _, finding in scored[:limit]
    ]


# ==================================================
# 7. COUNT STORED FINDINGS
# ==================================================

def count_findings(
    query=None,
    session_id=DEFAULT_SESSION_ID
):

    if not isinstance(session_id, str) or not session_id.strip():
        return 0

    with get_connection() as connection:
        cursor = connection.cursor()

        if query:
            cursor.execute("""
                SELECT COUNT(*)
                FROM research_memory
                WHERE query = ?
                  AND session_id = ?
            """, (
                query.strip(),
                session_id.strip()
            ))

        else:
            cursor.execute("""
                SELECT COUNT(*)
                FROM research_memory
                WHERE session_id = ?
            """, (session_id.strip(),))

        return cursor.fetchone()[0]


# ==================================================
# 8. COUNT SUCCESSFULLY READ PAGES
# ==================================================

def count_pages_read(
    query=None,
    session_id=DEFAULT_SESSION_ID
):

    if not isinstance(session_id, str) or not session_id.strip():
        return 0

    with get_connection() as connection:
        cursor = connection.cursor()

        if query:
            cursor.execute("""
                SELECT COUNT(*)
                FROM research_memory
                WHERE query = ?
                  AND session_id = ?
                  AND page_read_success = 1
            """, (
                query.strip(),
                session_id.strip()
            ))

        else:
            cursor.execute("""
                SELECT COUNT(*)
                FROM research_memory
                WHERE session_id = ?
                  AND page_read_success = 1
            """, (session_id.strip(),))

        return cursor.fetchone()[0]


# ==================================================
# 9. CHECK DATABASE TABLES AND COLUMNS
# ==================================================

def check_memory_table():

    with get_connection() as connection:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
        """)

        tables = cursor.fetchall()

        cursor.execute("PRAGMA table_info(research_memory)")
        columns = cursor.fetchall()

    print("\nDatabase location:", DATABASE_PATH)

    print("\nDatabase Tables:")
    for table in tables:
        print(table["name"])

    print("\nResearch Memory Columns:")
    for column in columns:
        print(column["name"])

    return {
        "tables": [table["name"] for table in tables],
        "columns": [column["name"] for column in columns]
    }


# ==================================================
# 10. INITIALIZE DATABASE
# ==================================================

create_memory_table()


# ==================================================
# 11. STANDALONE EXECUTION
# ==================================================

if __name__ == "__main__":

    check_memory_table()

    print("\nTotal stored findings:", count_findings(
        session_id=DEFAULT_SESSION_ID
    ))

    print("\nMemory module loaded successfully.")
