from .base import AgentResult
from .. import db


def run(
    query: str,
    capability: str | None = None,
) -> AgentResult:

    try:

        if capability == "database_connectivity":
            return database_connectivity(query)

        if capability == "sql_query":
            return sql_query(query)

        if capability == "database_error":
            return database_error(query)

        if capability == "database_records":
            return database_records(query)

        if capability == "database_schema":
            return database_schema(query)

        return AgentResult(
            agent="db_agent",
            capability=capability,
            success=False,
            summary="Unsupported database capability.",
            evidence=[],
            confidence=0.0,
            error=f"Unsupported capability: {capability}",
        )

    except Exception as exc:

        return AgentResult(
            agent="db_agent",
            capability=capability,
            success=False,
            summary="Database agent failed while processing the request.",
            evidence=[],
            confidence=0.0,
            error=str(exc),
        )


def database_connectivity(query: str) -> AgentResult:

    try:

        connection = db.get_connection()
        connection.execute("SELECT 1")
        connection.close()

        return AgentResult(
            agent="db_agent",
            capability="database_connectivity",
            success=True,
            summary="Database connection is working correctly.",
            evidence=[
                {
                    "type": "database",
                    "check": "SELECT 1",
                    "status": "success",
                }
            ],
            confidence=1.0,
        )

    except Exception as exc:

        return AgentResult(
            agent="db_agent",
            capability="database_connectivity",
            success=False,
            summary="Database connectivity check failed.",
            evidence=[],
            confidence=0.0,
            error=str(exc),
        )


def sql_query(query: str) -> AgentResult:

    return AgentResult(
        agent="db_agent",
        capability="sql_query",
        success=True,
        summary=(
            "The database agent can analyze SQL-related requests. "
            "No arbitrary SQL execution was performed."
        ),
        evidence=[
            {
                "type": "query",
                "text": query,
            }
        ],
        confidence=0.8,
    )


def database_error(query: str) -> AgentResult:

    return AgentResult(
        agent="db_agent",
        capability="database_error",
        success=True,
        summary="Database error request received for analysis.",
        evidence=[
            {
                "type": "database_error_query",
                "text": query,
            }
        ],
        confidence=0.8,
    )


def database_records(query: str) -> AgentResult:

    try:

        connection = db.get_connection()

        tables = connection.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type='table'
            ORDER BY name
            """
        ).fetchall()

        connection.close()

        table_names = [
            row["name"] if hasattr(row, "keys") else row[0]
            for row in tables
        ]

        return AgentResult(
            agent="db_agent",
            capability="database_records",
            success=True,
            summary="Database tables were retrieved successfully.",
            evidence=[
                {
                    "type": "tables",
                    "tables": table_names,
                }
            ],
            confidence=0.95,
            raw_data=table_names,
        )

    except Exception as exc:

        return AgentResult(
            agent="db_agent",
            capability="database_records",
            success=False,
            summary="Could not retrieve database information.",
            evidence=[],
            confidence=0.0,
            error=str(exc),
        )


def database_schema(query: str) -> AgentResult:

    try:

        connection = db.get_connection()

        tables = connection.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type='table'
            ORDER BY name
            """
        ).fetchall()

        schema = []

        for row in tables:

            table_name = (
                row["name"]
                if hasattr(row, "keys")
                else row[0]
            )

            columns = connection.execute(
                f'PRAGMA table_info("{table_name}")'
            ).fetchall()

            schema.append(
                {
                    "table": table_name,
                    "columns": [
                        dict(column)
                        if hasattr(column, "keys")
                        else list(column)
                        for column in columns
                    ],
                }
            )

        connection.close()

        return AgentResult(
            agent="db_agent",
            capability="database_schema",
            success=True,
            summary="Database schema retrieved successfully.",
            evidence=schema,
            confidence=0.95,
            raw_data=schema,
        )

    except Exception as exc:

        return AgentResult(
            agent="db_agent",
            capability="database_schema",
            success=False,
            summary="Could not retrieve database schema.",
            evidence=[],
            confidence=0.0,
            error=str(exc),
        )
