"""Small local SQLite store for interaction history and memory sync status."""

import hashlib
import os
import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_DATABASE_PATH = Path(__file__).resolve().parent.parent / "data" / "dealmind.sqlite3"
LEGACY_QUESTION_PREFIX = "Customer question: "
LEGACY_RECOMMENDATION_MARKER = (
    "DealMind recommendation (AI-generated suggestion, not a customer fact):"
)


def database_path() -> Path:
    configured = os.environ.get("DEALMIND_DB_PATH", "").strip()
    return Path(configured).expanduser() if configured else DEFAULT_DATABASE_PATH


@contextmanager
def _connect(path: Path | None = None) -> Generator[sqlite3.Connection, None, None]:
    target = path or database_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(target, timeout=10)
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize_store(path: Path | None = None) -> None:
    with _connect(path) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS interactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id TEXT NOT NULL,
                interaction_type TEXT NOT NULL,
                content TEXT NOT NULL,
                content_hash TEXT NOT NULL,
                created_at TEXT NOT NULL,
                memory_status TEXT NOT NULL DEFAULT 'pending'
                    CHECK (memory_status IN ('pending', 'synced', 'failed')),
                memory_error TEXT,
                source_type TEXT NOT NULL DEFAULT 'legacy_unverified',
                UNIQUE(customer_id, content_hash)
            )
            """
        )
        columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(interactions)")
        }
        if "source_type" not in columns:
            connection.execute(
                """
                ALTER TABLE interactions
                ADD COLUMN source_type TEXT NOT NULL DEFAULT 'legacy_unverified'
                """
            )
        connection.execute(
            """
            UPDATE interactions
            SET source_type = 'ai_generated'
            WHERE interaction_type = 'assistant_exchange'
              AND source_type = 'legacy_unverified'
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS ai_suggestions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id TEXT NOT NULL,
                question TEXT NOT NULL,
                recommendation TEXT NOT NULL,
                source_type TEXT NOT NULL DEFAULT 'ai_generated'
                    CHECK (source_type = 'ai_generated'),
                created_at TEXT NOT NULL,
                legacy_interaction_id INTEGER UNIQUE
            )
            """
        )
        legacy_rows = connection.execute(
            """
            SELECT id, customer_id, content, created_at
            FROM interactions
            WHERE interaction_type = 'assistant_exchange'
              AND source_type = 'ai_generated'
            """
        ).fetchall()
        for row in legacy_rows:
            question, recommendation = _split_legacy_exchange(row["content"])
            connection.execute(
                """
                INSERT OR IGNORE INTO ai_suggestions
                    (customer_id, question, recommendation, created_at,
                     legacy_interaction_id)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    row["customer_id"],
                    question,
                    recommendation,
                    row["created_at"],
                    row["id"],
                ),
            )


def _split_legacy_exchange(content: str) -> tuple[str, str]:
    if LEGACY_RECOMMENDATION_MARKER not in content:
        return "Legacy AI exchange", content

    question_part, recommendation = content.split(
        LEGACY_RECOMMENDATION_MARKER, maxsplit=1
    )
    question = question_part.removeprefix(LEGACY_QUESTION_PREFIX).strip()
    return question or "Legacy AI exchange", recommendation.strip()


def record_interaction(
    customer_id: str,
    interaction_type: str,
    content: str,
    path: Path | None = None,
    *,
    source_type: str = "unverified",
) -> dict[str, Any]:
    normalized = " ".join(content.split())
    normalized_type = interaction_type.strip()
    if not customer_id.strip():
        raise ValueError("Customer ID must not be empty.")
    if not normalized_type:
        raise ValueError("Interaction type must not be empty.")
    if not normalized:
        raise ValueError("Interaction content must not be empty.")
    if source_type not in {
        "user_confirmed",
        "unverified",
        "legacy_unverified",
        "ai_generated",
    }:
        raise ValueError("Unknown interaction source type.")

    content_hash = hashlib.sha256(
        f"{normalized_type}\0{normalized}".encode("utf-8")
    ).hexdigest()
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    initialize_store(path)
    with _connect(path) as connection:
        cursor = connection.execute(
            """
            INSERT OR IGNORE INTO interactions
                (customer_id, interaction_type, content, content_hash, created_at,
                 source_type)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                customer_id,
                normalized_type,
                normalized,
                content_hash,
                created_at,
                source_type,
            ),
        )
        created = cursor.rowcount == 1
        if not created and source_type == "user_confirmed":
            connection.execute(
                """
                UPDATE interactions
                SET source_type = 'user_confirmed', memory_status = 'pending',
                    memory_error = NULL
                WHERE customer_id = ? AND content_hash = ?
                  AND source_type != 'user_confirmed'
                """,
                (customer_id, content_hash),
            )
        row = connection.execute(
            """
            SELECT id, customer_id, interaction_type, content, content_hash,
                   created_at, memory_status, memory_error, source_type
            FROM interactions
            WHERE customer_id = ? AND content_hash = ?
            """,
            (customer_id, content_hash),
        ).fetchone()
    if row is None:
        raise RuntimeError("The saved interaction could not be read back.")
    result = dict(row)
    result["created"] = created
    return result


def record_ai_suggestion(
    customer_id: str,
    question: str,
    recommendation: str,
    path: Path | None = None,
) -> dict[str, Any]:
    normalized_question = " ".join(question.split())
    normalized_recommendation = recommendation.strip()
    if not customer_id.strip():
        raise ValueError("Customer ID must not be empty.")
    if not normalized_question:
        raise ValueError("AI suggestion question must not be empty.")
    if not normalized_recommendation:
        raise ValueError("AI recommendation must not be empty.")

    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    initialize_store(path)
    with _connect(path) as connection:
        cursor = connection.execute(
            """
            INSERT INTO ai_suggestions
                (customer_id, question, recommendation, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                customer_id,
                normalized_question,
                normalized_recommendation,
                created_at,
            ),
        )
        row = connection.execute(
            """
            SELECT id, customer_id, question, recommendation, source_type, created_at
            FROM ai_suggestions
            WHERE id = ?
            """,
            (cursor.lastrowid,),
        ).fetchone()
    if row is None:
        raise RuntimeError("The AI suggestion could not be read back.")
    return dict(row)


def update_memory_status(
    interaction_id: int,
    status: str,
    error: str | None = None,
    path: Path | None = None,
) -> None:
    if status not in {"pending", "synced", "failed"}:
        raise ValueError("Memory status must be pending, synced, or failed.")
    initialize_store(path)
    with _connect(path) as connection:
        cursor = connection.execute(
            """
            UPDATE interactions
            SET memory_status = ?, memory_error = ?
            WHERE id = ?
            """,
            (status, error, interaction_id),
        )
    if cursor.rowcount != 1:
        raise LookupError(f"Interaction {interaction_id} was not found.")


def list_interactions(
    customer_id: str | None = None,
    limit: int = 50,
    status: str | None = None,
    path: Path | None = None,
    source_type: str | None = None,
) -> list[dict[str, Any]]:
    if limit < 1:
        raise ValueError("Interaction limit must be positive.")
    if not (path or database_path()).is_file():
        return []
    initialize_store(path)
    clauses: list[str] = []
    parameters: list[Any] = []
    if customer_id is not None:
        clauses.append("customer_id = ?")
        parameters.append(customer_id)
    if status is not None:
        if status not in {"pending", "synced", "failed"}:
            raise ValueError("Unknown memory sync status.")
        clauses.append("memory_status = ?")
        parameters.append(status)
    if source_type is not None:
        if source_type not in {
            "user_confirmed",
            "unverified",
            "legacy_unverified",
            "ai_generated",
        }:
            raise ValueError("Unknown interaction source type.")
        clauses.append("source_type = ?")
        parameters.append(source_type)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    parameters.append(limit)
    with _connect(path) as connection:
        rows = connection.execute(
            f"""
            SELECT id, customer_id, interaction_type, content, content_hash,
                   created_at, memory_status, memory_error, source_type
            FROM interactions
            {where}
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """,
            parameters,
        ).fetchall()
    return [dict(row) for row in rows]


def list_ai_suggestions(
    customer_id: str, limit: int = 50, path: Path | None = None
) -> list[dict[str, Any]]:
    if limit < 1:
        raise ValueError("Suggestion limit must be positive.")
    if not (path or database_path()).is_file():
        return []
    initialize_store(path)
    with _connect(path) as connection:
        rows = connection.execute(
            """
            SELECT id, customer_id, question, recommendation, source_type, created_at
            FROM ai_suggestions
            WHERE customer_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """,
            (customer_id, limit),
        ).fetchall()
    return [dict(row) for row in rows]


def count_interactions(
    customer_id: str | None = None,
    path: Path | None = None,
    source_type: str | None = None,
) -> int:
    if not (path or database_path()).is_file():
        return 0
    initialize_store(path)
    clauses: list[str] = []
    parameters: list[Any] = []
    if customer_id is not None:
        clauses.append("customer_id = ?")
        parameters.append(customer_id)
    if source_type is not None:
        if source_type not in {
            "user_confirmed",
            "unverified",
            "legacy_unverified",
            "ai_generated",
        }:
            raise ValueError("Unknown interaction source type.")
        clauses.append("source_type = ?")
        parameters.append(source_type)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with _connect(path) as connection:
        row = connection.execute(
            f"SELECT COUNT(*) AS count FROM interactions {where}",
            parameters,
        ).fetchone()
    return int(row["count"])


def count_ai_suggestions(customer_id: str) -> int:
    if not database_path().is_file():
        return 0
    initialize_store()
    with _connect() as connection:
        row = connection.execute(
            "SELECT COUNT(*) AS count FROM ai_suggestions WHERE customer_id = ?",
            (customer_id,),
        ).fetchone()
    return int(row["count"])
