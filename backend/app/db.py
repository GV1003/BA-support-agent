import json
import sqlite3
from datetime import datetime, timezone
from typing import Any

from .config import settings


# ============================================================
# DATABASE CONNECTION
# ============================================================

def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(
        settings.database_path
    )

    conn.row_factory = sqlite3.Row

    conn.execute(
        "PRAGMA foreign_keys = ON"
    )

    return conn


def utc_now() -> str:
    return datetime.now(
        timezone.utc
    ).isoformat()


# ============================================================
# DATABASE HELPERS
# ============================================================

def _table_columns(
    conn: sqlite3.Connection,
    table_name: str,
) -> set[str]:

    rows = conn.execute(
        f"PRAGMA table_info({table_name})"
    ).fetchall()

    return {
        row["name"]
        for row in rows
    }


def _add_column_if_missing(
    conn: sqlite3.Connection,
    table_name: str,
    column_name: str,
    definition: str,
) -> None:

    columns = _table_columns(
        conn,
        table_name,
    )

    if column_name not in columns:

        conn.execute(
            f"""
            ALTER TABLE {table_name}
            ADD COLUMN {column_name} {definition}
            """
        )


# ============================================================
# INITIALIZE DATABASE
# ============================================================

def init_db() -> None:

    conn = get_connection()

    try:

        conn.executescript(
            """
            -- =================================================
            -- DOCUMENTS
            -- =================================================

            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                created_at TEXT NOT NULL
            );


            -- =================================================
            -- DOCUMENT CHUNKS
            -- =================================================

            CREATE TABLE IF NOT EXISTS chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id INTEGER NOT NULL,
                chunk_index INTEGER NOT NULL,
                text TEXT NOT NULL,
                embedding TEXT NOT NULL,

                FOREIGN KEY(document_id)
                    REFERENCES documents(id)
                    ON DELETE CASCADE
            );


            -- =================================================
            -- SUPPORT CASES
            -- =================================================

            CREATE TABLE IF NOT EXISTS support_cases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                query TEXT NOT NULL,

                query_embedding TEXT NOT NULL,

                level TEXT NOT NULL,

                selected_agents TEXT NOT NULL,

                findings TEXT NOT NULL,

                answer TEXT NOT NULL,

                created_at TEXT NOT NULL
            );


            -- =================================================
            -- USERS
            -- =================================================

            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                username TEXT NOT NULL UNIQUE,

                password_hash TEXT NOT NULL,

                role TEXT NOT NULL CHECK (
                    role IN (
                        'ADMIN',
                        'SUPPORT',
                        'USER'
                    )
                ),

                is_active INTEGER NOT NULL DEFAULT 1,

                created_at TEXT NOT NULL
            );


            -- =================================================
            -- CHAT SESSIONS / CONVERSATIONS
            -- =================================================

            CREATE TABLE IF NOT EXISTS chat_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                user_id INTEGER NOT NULL,

                title TEXT NOT NULL
                    DEFAULT 'New Chat',

                created_at TEXT NOT NULL,

                updated_at TEXT NOT NULL,

                FOREIGN KEY(user_id)
                    REFERENCES users(id)
                    ON DELETE CASCADE
            );


            -- =================================================
            -- CHAT MESSAGES
            -- =================================================

            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                session_id INTEGER NOT NULL,

                role TEXT NOT NULL CHECK (
                    role IN (
                        'user',
                        'assistant',
                        'system'
                    )
                ),

                content TEXT NOT NULL,

                level TEXT,

                route TEXT,

                metadata TEXT,

                created_at TEXT NOT NULL,

                FOREIGN KEY(session_id)
                    REFERENCES chat_sessions(id)
                    ON DELETE CASCADE
            );


            -- =================================================
            -- INCIDENTS / TICKETS
            -- =================================================

            CREATE TABLE IF NOT EXISTS incidents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                user_id INTEGER,

                query TEXT NOT NULL,

                severity TEXT NOT NULL,

                status TEXT NOT NULL DEFAULT 'OPEN',

                selected_agents TEXT NOT NULL,

                findings TEXT NOT NULL,

                created_at TEXT NOT NULL,

                resolved_at TEXT,

                FOREIGN KEY(user_id)
                    REFERENCES users(id)
                    ON DELETE SET NULL
            );


            -- =================================================
            -- INCIDENT RESOLUTIONS
            -- =================================================

            CREATE TABLE IF NOT EXISTS incident_resolutions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                incident_id INTEGER NOT NULL,

                resolved_by INTEGER NOT NULL,

                agent_name TEXT NOT NULL,

                capability_name TEXT NOT NULL,

                resolution TEXT NOT NULL,

                created_at TEXT NOT NULL,

                FOREIGN KEY(incident_id)
                    REFERENCES incidents(id)
                    ON DELETE CASCADE,

                FOREIGN KEY(resolved_by)
                    REFERENCES users(id)
                    ON DELETE CASCADE
            );


            -- =================================================
            -- AGENT PROFILES
            -- =================================================

            CREATE TABLE IF NOT EXISTS agent_profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                agent_name TEXT NOT NULL UNIQUE,

                description TEXT NOT NULL,

                embedding TEXT NOT NULL,

                enabled INTEGER NOT NULL DEFAULT 1,

                created_at TEXT NOT NULL,

                updated_at TEXT NOT NULL
            );


            -- =================================================
            -- AGENT CAPABILITIES
            -- =================================================

            CREATE TABLE IF NOT EXISTS agent_capabilities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                agent_name TEXT NOT NULL,

                capability_name TEXT NOT NULL,

                description TEXT NOT NULL,

                embedding TEXT NOT NULL,

                enabled INTEGER NOT NULL DEFAULT 1,

                created_at TEXT NOT NULL,

                updated_at TEXT NOT NULL,

                UNIQUE(
                    agent_name,
                    capability_name
                )
            );


            -- =================================================
            -- LEARNED CASES
            -- =================================================

            CREATE TABLE IF NOT EXISTS learned_cases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                query TEXT NOT NULL,

                query_embedding TEXT NOT NULL,

                agent_name TEXT NOT NULL,

                capability_name TEXT NOT NULL,

                resolution TEXT NOT NULL,

                source_incident_id INTEGER,

                created_by INTEGER,

                created_at TEXT NOT NULL,

                FOREIGN KEY(source_incident_id)
                    REFERENCES incidents(id)
                    ON DELETE SET NULL,

                FOREIGN KEY(created_by)
                    REFERENCES users(id)
                    ON DELETE SET NULL
            );


            -- =================================================
            -- OLD COMPATIBILITY CONVERSATIONS TABLE
            -- =================================================

            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                query TEXT NOT NULL,

                level TEXT NOT NULL,

                route TEXT,

                answer TEXT NOT NULL,

                created_at TEXT NOT NULL
            );
            """
        )

        # ======================================================
        # MIGRATIONS
        # ======================================================

        _add_column_if_missing(
            conn,
            "agent_profiles",
            "enabled",
            "INTEGER NOT NULL DEFAULT 1",
        )

        _add_column_if_missing(
            conn,
            "agent_capabilities",
            "enabled",
            "INTEGER NOT NULL DEFAULT 1",
        )

        # Existing databases created before user-specific
        # tickets existed will receive this column.
        _add_column_if_missing(
            conn,
            "incidents",
            "user_id",
            "INTEGER",
        )

        conn.commit()

    finally:

        conn.close()


# ============================================================
# DOCUMENTS / RAG
# ============================================================

def insert_document(
    filename: str,
) -> int:

    conn = get_connection()

    try:

        cursor = conn.execute(
            """
            INSERT INTO documents (
                filename,
                created_at
            )
            VALUES (?, ?)
            """,
            (
                filename,
                utc_now(),
            ),
        )

        document_id = cursor.lastrowid

        conn.commit()

        return int(
            document_id
        )

    finally:

        conn.close()


def insert_chunks(
    document_id: int,
    chunks: list[str],
    embeddings: list[list[float]],
) -> None:

    conn = get_connection()

    try:

        for index, (
            text,
            embedding,
        ) in enumerate(
            zip(
                chunks,
                embeddings,
            )
        ):

            conn.execute(
                """
                INSERT INTO chunks (
                    document_id,
                    chunk_index,
                    text,
                    embedding
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    document_id,
                    index,
                    text,
                    json.dumps(
                        embedding
                    ),
                ),
            )

        conn.commit()

    finally:

        conn.close()


def get_all_chunks() -> list[dict]:

    conn = get_connection()

    try:

        rows = conn.execute(
            """
            SELECT
                c.id,
                c.document_id,
                c.chunk_index,
                c.text,
                c.embedding,
                d.filename
            FROM chunks c
            JOIN documents d
                ON d.id = c.document_id
            ORDER BY c.id
            """
        ).fetchall()

        return [
            {
                "chunk_id": row["id"],
                "document_id": row["document_id"],
                "chunk_index": row["chunk_index"],
                "text": row["text"],
                "embedding": json.loads(
                    row["embedding"]
                ),
                "document": row["filename"],
            }

            for row in rows
        ]

    finally:

        conn.close()


def get_documents() -> list[dict]:

    conn = get_connection()

    try:

        rows = conn.execute(
            """
            SELECT
                d.id,
                d.filename,
                d.created_at,
                COUNT(c.id) AS chunks
            FROM documents d

            LEFT JOIN chunks c
                ON c.document_id = d.id

            GROUP BY
                d.id,
                d.filename,
                d.created_at

            ORDER BY d.id DESC
            """
        ).fetchall()

        return [
            {
                "id": row["id"],
                "filename": row["filename"],
                "created_at": row["created_at"],
                "chunks": row["chunks"],
            }

            for row in rows
        ]

    finally:

        conn.close()


def list_documents() -> list[dict]:
    return get_documents()


# ============================================================
# SUPPORT CASES
# ============================================================

def insert_support_case(
    query: str,
    query_embedding: list[float],
    level: str,
    selected_agents: list[str],
    findings: list[dict],
    answer: str,
) -> int:

    conn = get_connection()

    try:

        cursor = conn.execute(
            """
            INSERT INTO support_cases (
                query,
                query_embedding,
                level,
                selected_agents,
                findings,
                answer,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                query,
                json.dumps(
                    query_embedding
                ),
                level,
                json.dumps(
                    selected_agents
                ),
                json.dumps(
                    findings
                ),
                answer,
                utc_now(),
            ),
        )

        case_id = cursor.lastrowid

        conn.commit()

        return int(
            case_id
        )

    finally:

        conn.close()


def get_support_cases(
    limit: int = 100,
) -> list[dict]:

    conn = get_connection()

    try:

        rows = conn.execute(
            """
            SELECT *
            FROM support_cases
            ORDER BY id DESC
            LIMIT ?
            """,
            (
                limit,
            ),
        ).fetchall()

        return [
            {
                "id": row["id"],
                "query": row["query"],
                "query_embedding": json.loads(
                    row["query_embedding"]
                ),
                "level": row["level"],
                "selected_agents": json.loads(
                    row["selected_agents"]
                ),
                "findings": json.loads(
                    row["findings"]
                ),
                "answer": row["answer"],
                "created_at": row["created_at"],
            }

            for row in rows
        ]

    finally:

        conn.close()


# ============================================================
# INCIDENTS / TICKETS
# ============================================================

def create_incident(
    query: str,
    severity: str,
    selected_agents: list[str],
    findings: list[dict],
    user_id: int | None = None,
) -> int:

    conn = get_connection()

    try:

        cursor = conn.execute(
            """
            INSERT INTO incidents (
                user_id,
                query,
                severity,
                status,
                selected_agents,
                findings,
                created_at
            )
            VALUES (
                ?,
                ?,
                ?,
                'OPEN',
                ?,
                ?,
                ?
            )
            """,
            (
                user_id,
                query,
                severity,
                json.dumps(
                    selected_agents
                ),
                json.dumps(
                    findings
                ),
                utc_now(),
            ),
        )

        incident_id = cursor.lastrowid

        conn.commit()

        return int(
            incident_id
        )

    finally:

        conn.close()


def _incident_to_dict(
    row,
) -> dict:

    return {
        "id": row["id"],

        "user_id": row["user_id"]
        if "user_id" in row.keys()
        else None,

        "query": row["query"],

        "severity": row["severity"],

        "status": row["status"],

        "selected_agents": json.loads(
            row["selected_agents"]
            or "[]"
        ),

        "findings": json.loads(
            row["findings"]
            or "[]"
        ),

        "created_at": row["created_at"],

        "resolved_at": row["resolved_at"],
    }


def get_incidents(
    status: str | None = None,
) -> list[dict]:

    conn = get_connection()

    try:

        if (
            status
            and status != "ALL"
        ):

            rows = conn.execute(
                """
                SELECT *
                FROM incidents
                WHERE status = ?
                ORDER BY id DESC
                """,
                (
                    status,
                ),
            ).fetchall()

        else:

            rows = conn.execute(
                """
                SELECT *
                FROM incidents
                ORDER BY id DESC
                """
            ).fetchall()

        return [
            _incident_to_dict(row)
            for row in rows
        ]

    finally:

        conn.close()


def get_user_incidents(
    user_id: int,
    status: str | None = None,
) -> list[dict]:

    conn = get_connection()

    try:

        if (
            status
            and status != "ALL"
        ):

            rows = conn.execute(
                """
                SELECT *
                FROM incidents
                WHERE user_id = ?
                  AND status = ?
                ORDER BY id DESC
                """,
                (
                    user_id,
                    status,
                ),
            ).fetchall()

        else:

            rows = conn.execute(
                """
                SELECT *
                FROM incidents
                WHERE user_id = ?
                ORDER BY id DESC
                """,
                (
                    user_id,
                ),
            ).fetchall()

        return [
            _incident_to_dict(row)
            for row in rows
        ]

    finally:

        conn.close()


def get_incident(
    incident_id: int,
) -> dict | None:

    conn = get_connection()

    try:

        row = conn.execute(
            """
            SELECT *
            FROM incidents
            WHERE id = ?
            """,
            (
                incident_id,
            ),
        ).fetchone()

        if row is None:

            return None

        return _incident_to_dict(
            row
        )

    finally:

        conn.close()


def get_user_incident(
    incident_id: int,
    user_id: int,
) -> dict | None:

    conn = get_connection()

    try:

        row = conn.execute(
            """
            SELECT *
            FROM incidents
            WHERE id = ?
              AND user_id = ?
            """,
            (
                incident_id,
                user_id,
            ),
        ).fetchone()

        if row is None:

            return None

        return _incident_to_dict(
            row
        )

    finally:

        conn.close()


def resolve_incident(
    incident_id: int,
    resolved_by: int | None = None,
) -> None:

    conn = get_connection()

    try:

        conn.execute(
            """
            UPDATE incidents
            SET
                status = 'RESOLVED',
                resolved_at = ?
            WHERE id = ?
            """,
            (
                utc_now(),
                incident_id,
            ),
        )

        conn.commit()

    finally:

        conn.close()


def insert_incident_resolution(
    incident_id: int,
    resolved_by: int,
    agent_name: str,
    capability_name: str,
    resolution: str,
) -> int:

    conn = get_connection()

    try:

        cursor = conn.execute(
            """
            INSERT INTO incident_resolutions (
                incident_id,
                resolved_by,
                agent_name,
                capability_name,
                resolution,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                incident_id,
                resolved_by,
                agent_name,
                capability_name,
                resolution,
                utc_now(),
            ),
        )

        resolution_id = cursor.lastrowid

        conn.commit()

        return int(
            resolution_id
        )

    finally:

        conn.close()


# ============================================================
# USERS
# ============================================================

def create_user(
    username: str,
    password_hash: str,
    role: str,
) -> int:

    role = role.upper()

    conn = get_connection()

    try:

        cursor = conn.execute(
            """
            INSERT INTO users (
                username,
                password_hash,
                role,
                created_at
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                username.strip(),
                password_hash,
                role,
                utc_now(),
            ),
        )

        user_id = cursor.lastrowid

        conn.commit()

        return int(
            user_id
        )

    finally:

        conn.close()


def get_user_by_username(
    username: str,
) -> dict | None:

    conn = get_connection()

    try:

        row = conn.execute(
            """
            SELECT *
            FROM users
            WHERE username = ?
            """,
            (
                username.strip(),
            ),
        ).fetchone()

        if row is None:

            return None

        return dict(
            row
        )

    finally:

        conn.close()


def get_user_by_id(
    user_id: int,
) -> dict | None:

    conn = get_connection()

    try:

        row = conn.execute(
            """
            SELECT *
            FROM users
            WHERE id = ?
            """,
            (
                user_id,
            ),
        ).fetchone()

        if row is None:

            return None

        return dict(
            row
        )

    finally:

        conn.close()


def get_users() -> list[dict]:

    conn = get_connection()

    try:

        rows = conn.execute(
            """
            SELECT
                id,
                username,
                role,
                is_active,
                created_at
            FROM users
            ORDER BY id
            """
        ).fetchall()

        return [
            dict(row)
            for row in rows
        ]

    finally:

        conn.close()


def set_user_active(
    user_id: int,
    is_active: bool,
) -> None:

    conn = get_connection()

    try:

        conn.execute(
            """
            UPDATE users
            SET is_active = ?
            WHERE id = ?
            """,
            (
                1 if is_active
                else 0,
                user_id,
            ),
        )

        conn.commit()

    finally:

        conn.close()


def update_user_role(
    user_id: int,
    role: str,
) -> None:

    role = role.upper()

    if role not in {
        "ADMIN",
        "SUPPORT",
        "USER",
    }:

        raise ValueError(
            "Invalid user role."
        )

    conn = get_connection()

    try:

        conn.execute(
            """
            UPDATE users
            SET role = ?
            WHERE id = ?
            """,
            (
                role,
                user_id,
            ),
        )

        conn.commit()

    finally:

        conn.close()


# ============================================================
# CHAT SESSIONS
# ============================================================

def create_chat_session(
    user_id: int,
    title: str = "New Chat",
) -> int:

    now = utc_now()

    conn = get_connection()

    try:

        cursor = conn.execute(
            """
            INSERT INTO chat_sessions (
                user_id,
                title,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                user_id,
                title,
                now,
                now,
            ),
        )

        session_id = cursor.lastrowid

        conn.commit()

        return int(
            session_id
        )

    finally:

        conn.close()


def get_chat_sessions(
    user_id: int,
) -> list[dict]:

    conn = get_connection()

    try:

        rows = conn.execute(
            """
            SELECT
                id,
                user_id,
                title,
                created_at,
                updated_at
            FROM chat_sessions
            WHERE user_id = ?
            ORDER BY updated_at DESC
            """,
            (
                user_id,
            ),
        ).fetchall()

        return [
            dict(row)
            for row in rows
        ]

    finally:

        conn.close()


def get_all_chat_sessions() -> list[dict]:

    conn = get_connection()

    try:

        rows = conn.execute(
            """
            SELECT
                id,
                user_id,
                title,
                created_at,
                updated_at
            FROM chat_sessions
            ORDER BY updated_at DESC
            """
        ).fetchall()

        return [
            dict(row)
            for row in rows
        ]

    finally:

        conn.close()


def get_chat_session(
    session_id: int,
    user_id: int,
) -> dict | None:

    conn = get_connection()

    try:

        row = conn.execute(
            """
            SELECT *
            FROM chat_sessions
            WHERE id = ?
              AND user_id = ?
            """,
            (
                session_id,
                user_id,
            ),
        ).fetchone()

        if row is None:

            return None

        return dict(
            row
        )

    finally:

        conn.close()


def get_chat_session_by_id(
    session_id: int,
) -> dict | None:

    conn = get_connection()

    try:

        row = conn.execute(
            """
            SELECT *
            FROM chat_sessions
            WHERE id = ?
            """,
            (
                session_id,
            ),
        ).fetchone()

        if row is None:

            return None

        return dict(
            row
        )

    finally:

        conn.close()


def update_chat_title(
    session_id: int,
    user_id: int,
    title: str,
) -> None:

    conn = get_connection()

    try:

        conn.execute(
            """
            UPDATE chat_sessions
            SET
                title = ?,
                updated_at = ?
            WHERE id = ?
              AND user_id = ?
            """,
            (
                title,
                utc_now(),
                session_id,
                user_id,
            ),
        )

        conn.commit()

    finally:

        conn.close()


# ============================================================
# CHAT MESSAGES
# ============================================================

def add_chat_message(
    session_id: int,
    role: str,
    content: str,
    level: str | None = None,
    route: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
) -> int:

    if role not in {
        "user",
        "assistant",
        "system",
    }:

        raise ValueError(
            "Invalid message role."
        )

    conn = get_connection()

    try:

        cursor = conn.execute(
            """
            INSERT INTO chat_messages (
                session_id,
                role,
                content,
                level,
                route,
                metadata,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                role,
                content,
                level,
                json.dumps(
                    route or []
                ),
                json.dumps(
                    metadata or {}
                ),
                utc_now(),
            ),
        )

        message_id = cursor.lastrowid

        conn.execute(
            """
            UPDATE chat_sessions
            SET updated_at = ?
            WHERE id = ?
            """,
            (
                utc_now(),
                session_id,
            ),
        )

        conn.commit()

        return int(
            message_id
        )

    finally:

        conn.close()


def get_chat_messages(
    session_id: int,
) -> list[dict]:

    conn = get_connection()

    try:

        rows = conn.execute(
            """
            SELECT *
            FROM chat_messages
            WHERE session_id = ?
            ORDER BY id ASC
            """,
            (
                session_id,
            ),
        ).fetchall()

        result = []

        for row in rows:

            result.append(
                {
                    "id": row["id"],

                    "session_id": row[
                        "session_id"
                    ],

                    "role": row["role"],

                    "content": row[
                        "content"
                    ],

                    "level": row[
                        "level"
                    ],

                    "route": json.loads(
                        row["route"]
                        or "[]"
                    ),

                    "metadata": json.loads(
                        row["metadata"]
                        or "{}"
                    ),

                    "created_at": row[
                        "created_at"
                    ],
                }
            )

        return result

    finally:

        conn.close()


def get_recent_chat_messages(
    session_id: int,
    limit: int = 10,
) -> list[dict]:

    conn = get_connection()

    try:

        rows = conn.execute(
            """
            SELECT *
            FROM chat_messages
            WHERE session_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (
                session_id,
                limit,
            ),
        ).fetchall()

        rows = list(
            reversed(rows)
        )

        result = []

        for row in rows:

            result.append(
                {
                    "id": row["id"],

                    "session_id": row[
                        "session_id"
                    ],

                    "role": row["role"],

                    "content": row[
                        "content"
                    ],

                    "level": row[
                        "level"
                    ],

                    "route": json.loads(
                        row["route"]
                        or "[]"
                    ),

                    "metadata": json.loads(
                        row["metadata"]
                        or "{}"
                    ),

                    "created_at": row[
                        "created_at"
                    ],
                }
            )

        return result

    finally:

        conn.close()


# ============================================================
# AGENT PROFILES
# ============================================================

def upsert_agent_profile(
    agent_name: str,
    description: str,
    embedding: list[float],
) -> None:

    now = utc_now()

    conn = get_connection()

    try:

        conn.execute(
            """
            INSERT INTO agent_profiles (
                agent_name,
                description,
                embedding,
                enabled,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, 1, ?, ?)

            ON CONFLICT(agent_name)
            DO UPDATE SET
                description = excluded.description,
                embedding = excluded.embedding,
                enabled = 1,
                updated_at = excluded.updated_at
            """,
            (
                agent_name,
                description,
                json.dumps(
                    embedding
                ),
                now,
                now,
            ),
        )

        conn.commit()

    finally:

        conn.close()


def get_agent_profiles() -> list[dict]:

    conn = get_connection()

    try:

        rows = conn.execute(
            """
            SELECT
                id,
                agent_name,
                description,
                embedding,
                enabled,
                created_at,
                updated_at
            FROM agent_profiles
            WHERE enabled = 1
            ORDER BY agent_name
            """
        ).fetchall()

        result = []

        for row in rows:

            result.append(
                {
                    "id": row["id"],

                    "agent_name": row[
                        "agent_name"
                    ],

                    "name": row[
                        "agent_name"
                    ],

                    "description": row[
                        "description"
                    ],

                    "embedding": json.loads(
                        row["embedding"]
                    ),

                    "enabled": bool(
                        row["enabled"]
                    ),

                    "created_at": row[
                        "created_at"
                    ],

                    "updated_at": row[
                        "updated_at"
                    ],
                }
            )

        return result

    finally:

        conn.close()


# ============================================================
# AGENT CAPABILITIES
# ============================================================

def upsert_capability(
    agent_name: str,
    capability_name: str,
    description: str,
    embedding: list[float],
) -> None:

    now = utc_now()

    conn = get_connection()

    try:

        conn.execute(
            """
            INSERT INTO agent_capabilities (
                agent_name,
                capability_name,
                description,
                embedding,
                enabled,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, 1, ?, ?)

            ON CONFLICT(
                agent_name,
                capability_name
            )
            DO UPDATE SET
                description = excluded.description,
                embedding = excluded.embedding,
                enabled = 1,
                updated_at = excluded.updated_at
            """,
            (
                agent_name,
                capability_name,
                description,
                json.dumps(
                    embedding
                ),
                now,
                now,
            ),
        )

        conn.commit()

    finally:

        conn.close()


def get_capabilities(
    agent_name: str | None = None,
) -> list[dict]:

    conn = get_connection()

    try:

        if agent_name:

            rows = conn.execute(
                """
                SELECT
                    id,
                    agent_name,
                    capability_name,
                    description,
                    embedding,
                    enabled,
                    created_at,
                    updated_at
                FROM agent_capabilities
                WHERE agent_name = ?
                  AND enabled = 1
                ORDER BY capability_name
                """,
                (
                    agent_name,
                ),
            ).fetchall()

        else:

            rows = conn.execute(
                """
                SELECT
                    id,
                    agent_name,
                    capability_name,
                    description,
                    embedding,
                    enabled,
                    created_at,
                    updated_at
                FROM agent_capabilities
                WHERE enabled = 1
                ORDER BY
                    agent_name,
                    capability_name
                """
            ).fetchall()

        result = []

        for row in rows:

            result.append(
                {
                    "id": row["id"],

                    "agent_name": row[
                        "agent_name"
                    ],

                    "capability_name": row[
                        "capability_name"
                    ],

                    "description": row[
                        "description"
                    ],

                    "embedding": json.loads(
                        row["embedding"]
                    ),

                    "enabled": bool(
                        row["enabled"]
                    ),

                    "created_at": row[
                        "created_at"
                    ],

                    "updated_at": row[
                        "updated_at"
                    ],
                }
            )

        return result

    finally:

        conn.close()


# ============================================================
# LEARNED CASES
# ============================================================

def insert_learned_case(
    query: str,
    query_embedding: list[float],
    agent_name: str,
    capability_name: str,
    resolution: str,
    source_incident_id: int | None = None,
    created_by: int | None = None,
) -> int:

    conn = get_connection()

    try:

        cursor = conn.execute(
            """
            INSERT INTO learned_cases (
                query,
                query_embedding,
                agent_name,
                capability_name,
                resolution,
                source_incident_id,
                created_by,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                query,

                json.dumps(
                    query_embedding
                ),

                agent_name,

                capability_name,

                resolution,

                source_incident_id,

                created_by,

                utc_now(),
            ),
        )

        learned_case_id = cursor.lastrowid

        conn.commit()

        return int(
            learned_case_id
        )

    finally:

        conn.close()


def get_learned_cases(
    agent_name: str | None = None,
) -> list[dict]:

    conn = get_connection()

    try:

        if agent_name:

            rows = conn.execute(
                """
                SELECT *
                FROM learned_cases
                WHERE agent_name = ?
                ORDER BY id DESC
                """,
                (
                    agent_name,
                ),
            ).fetchall()

        else:

            rows = conn.execute(
                """
                SELECT *
                FROM learned_cases
                ORDER BY id DESC
                """
            ).fetchall()

        return [
            {
                "id": row["id"],

                "query": row["query"],

                "query_embedding": json.loads(
                    row["query_embedding"]
                ),

                "agent_name": row[
                    "agent_name"
                ],

                "capability_name": row[
                    "capability_name"
                ],

                "resolution": row[
                    "resolution"
                ],

                "source_incident_id": row[
                    "source_incident_id"
                ],

                "created_by": row[
                    "created_by"
                ],

                "created_at": row[
                    "created_at"
                ],
            }

            for row in rows
        ]

    finally:

        conn.close()


def find_similar_cases(
    query_embedding: list[float],
    similarity_function,
    limit: int = 5,
) -> list[dict]:

    cases = get_learned_cases()

    results = []

    for case in cases:

        case_embedding = case.get(
            "query_embedding"
        )

        if not case_embedding:

            continue

        try:

            score = similarity_function(
                query_embedding,
                case_embedding,
            )

            results.append(
                {
                    **case,

                    "score": float(
                        score
                    ),

                    "selected_agents": [
                        case["agent_name"]
                    ],
                }
            )

        except Exception:

            continue

    results.sort(
        key=lambda item: item[
            "score"
        ],
        reverse=True,
    )

    return results[
        :limit
    ]


# ============================================================
# LEGACY CONVERSATIONS
# ============================================================

def save_conversation(
    query: str,
    level: str,
    route: str,
    answer: str,
) -> None:

    conn = get_connection()

    try:

        conn.execute(
            """
            INSERT INTO conversations (
                query,
                level,
                route,
                answer,
                created_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                query,
                level,
                route,
                answer,
                utc_now(),
            ),
        )

        conn.commit()

    finally:

        conn.close()


def get_recent_conversations(
    limit: int = 8,
) -> list[dict]:

    conn = get_connection()

    try:

        rows = conn.execute(
            """
            SELECT
                id,
                query,
                level,
                route,
                answer,
                created_at
            FROM conversations
            ORDER BY id DESC
            LIMIT ?
            """,
            (
                limit,
            ),
        ).fetchall()

        rows = list(
            reversed(rows)
        )

        return [
            {
                "id": row["id"],
                "query": row["query"],
                "level": row["level"],
                "route": row["route"],
                "answer": row["answer"],
                "created_at": row[
                    "created_at"
                ],
            }

            for row in rows
        ]

    finally:

        conn.close()


# ============================================================
# STATISTICS
# ============================================================

def get_stats() -> dict:

    conn = get_connection()

    try:

        documents = conn.execute(
            """
            SELECT COUNT(*) AS count
            FROM documents
            """
        ).fetchone()["count"]

        chunks = conn.execute(
            """
            SELECT COUNT(*) AS count
            FROM chunks
            """
        ).fetchone()["count"]

        support_cases = conn.execute(
            """
            SELECT COUNT(*) AS count
            FROM support_cases
            """
        ).fetchone()["count"]

        incidents = conn.execute(
            """
            SELECT COUNT(*) AS count
            FROM incidents
            """
        ).fetchone()["count"]

        users = conn.execute(
            """
            SELECT COUNT(*) AS count
            FROM users
            """
        ).fetchone()["count"]

        chat_sessions = conn.execute(
            """
            SELECT COUNT(*) AS count
            FROM chat_sessions
            """
        ).fetchone()["count"]

        chat_messages = conn.execute(
            """
            SELECT COUNT(*) AS count
            FROM chat_messages
            """
        ).fetchone()["count"]

        agent_profiles = conn.execute(
            """
            SELECT COUNT(*) AS count
            FROM agent_profiles
            """
        ).fetchone()["count"]

        capabilities = conn.execute(
            """
            SELECT COUNT(*) AS count
            FROM agent_capabilities
            """
        ).fetchone()["count"]

        learned_cases = conn.execute(
            """
            SELECT COUNT(*) AS count
            FROM learned_cases
            """
        ).fetchone()["count"]

        open_incidents = conn.execute(
            """
            SELECT COUNT(*) AS count
            FROM incidents
            WHERE status = 'OPEN'
            """
        ).fetchone()["count"]

        resolved_incidents = conn.execute(
            """
            SELECT COUNT(*) AS count
            FROM incidents
            WHERE status = 'RESOLVED'
            """
        ).fetchone()["count"]

        return {

            "documents": documents,

            "chunks": chunks,

            "support_cases":
                support_cases,

            "incidents":
                incidents,

            "open_incidents":
                open_incidents,

            "resolved_incidents":
                resolved_incidents,

            "users":
                users,

            "chat_sessions":
                chat_sessions,

            "chat_messages":
                chat_messages,

            "agent_profiles":
                agent_profiles,

            "capabilities":
                capabilities,

            "learned_cases":
                learned_cases,
        }

    finally:

        conn.close()


# ============================================================
# COMPATIBILITY HELPERS
# ============================================================

def stats() -> dict:

    return get_stats()


def list_incidents(
    status: str | None = None,
) -> list[dict]:

    return get_incidents(
        status
    )
