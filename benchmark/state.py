"""SQLite-backed state store for resumable benchmark runs."""

import json
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

TERMINAL_STATUSES = ("completed", "quota_exceeded", "error", "timeout")

# Bots can embed signed action links (e.g. Greptile's retrigger URL) that work
# for anyone holding them. Never persist the signature.
_SIGNED = re.compile(r"([?&](?:amp;)?(?:sig|signature|token)=)[A-Za-z0-9%._~-]+")


def redact_signed_links(text: str) -> str:
    """Replace the signature in signed action URLs with REDACTED."""
    return _SIGNED.sub(r"\1REDACTED", text)


def utc_now() -> str:
    """Return an ISO-8601 UTC timestamp."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(frozen=True)
class Attempt:
    """Single provider-case observation."""

    run_id: str
    provider_id: str
    case_id: str
    context_condition: str
    repo: str
    pr_number: int | None
    pr_url: str | None
    base_sha: str | None
    head_sha: str | None
    status: str
    review_url: str | None
    raw_comments_json: str | None
    error_message: str | None
    score: str | None
    score_notes: str | None
    created_at: str
    updated_at: str


class BenchmarkStore:
    """Persists benchmark attempts and grades in SQLite."""

    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self._init_schema()

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> "BenchmarkStore":
        return self

    def __exit__(self, *args) -> None:
        self.close()

    def _init_schema(self) -> None:
        with self.conn:
            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS attempts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    provider_id TEXT NOT NULL,
                    case_id TEXT NOT NULL,
                    context_condition TEXT NOT NULL,
                    repo TEXT NOT NULL,
                    pr_number INTEGER,
                    pr_url TEXT,
                    base_sha TEXT,
                    head_sha TEXT,
                    status TEXT NOT NULL,
                    review_url TEXT,
                    raw_comments_json TEXT,
                    error_message TEXT,
                    score TEXT,
                    score_notes TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(provider_id, case_id, context_condition, run_id)
                )
                """
            )

    def get_latest_attempt(
        self,
        provider_id: str,
        case_id: str,
        context_condition: str,
        run_id: str,
    ) -> Attempt | None:
        """Return the recorded attempt for a run, if any."""
        row = self.conn.execute(
            """
            SELECT * FROM attempts
            WHERE provider_id = ? AND case_id = ? AND context_condition = ? AND run_id = ?
            """,
            (provider_id, case_id, context_condition, run_id),
        ).fetchone()
        return self._row_to_attempt(row) if row else None

    def upsert_attempt(
        self,
        *,
        run_id: str,
        provider_id: str,
        case_id: str,
        context_condition: str,
        repo: str,
        status: str,
        pr_number: int | None = None,
        pr_url: str | None = None,
        base_sha: str | None = None,
        head_sha: str | None = None,
        review_url: str | None = None,
        raw_comments: list[dict] | None = None,
        error_message: str | None = None,
    ) -> None:
        """Insert or update an attempt so interrupted runs can resume cleanly."""
        now = utc_now()
        raw_json = redact_signed_links(json.dumps(raw_comments)) if raw_comments is not None else None
        with self.conn:
            self.conn.execute(
                """
                INSERT INTO attempts (
                    run_id, provider_id, case_id, context_condition, repo,
                    pr_number, pr_url, base_sha, head_sha, status,
                    review_url, raw_comments_json, error_message,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(provider_id, case_id, context_condition, run_id) DO UPDATE SET
                    repo = excluded.repo,
                    pr_number = COALESCE(excluded.pr_number, attempts.pr_number),
                    pr_url = COALESCE(excluded.pr_url, attempts.pr_url),
                    base_sha = COALESCE(excluded.base_sha, attempts.base_sha),
                    head_sha = COALESCE(excluded.head_sha, attempts.head_sha),
                    status = excluded.status,
                    review_url = COALESCE(excluded.review_url, attempts.review_url),
                    raw_comments_json = COALESCE(excluded.raw_comments_json, attempts.raw_comments_json),
                    error_message = excluded.error_message,
                    updated_at = excluded.updated_at
                """,
                (
                    run_id,
                    provider_id,
                    case_id,
                    context_condition,
                    repo,
                    pr_number,
                    pr_url,
                    base_sha,
                    head_sha,
                    status,
                    review_url,
                    raw_json,
                    error_message,
                    now,
                    now,
                ),
            )

    def record_score(
        self,
        *,
        run_id: str,
        provider_id: str,
        case_id: str,
        context_condition: str,
        score: str,
        notes: str,
    ) -> None:
        """Attach a human grade and rationale to a captured attempt."""
        with self.conn:
            cur = self.conn.execute(
                """
                UPDATE attempts
                SET score = ?, score_notes = ?, updated_at = ?
                WHERE run_id = ? AND provider_id = ? AND case_id = ? AND context_condition = ?
                """,
                (score, notes, utc_now(), run_id, provider_id, case_id, context_condition),
            )
        if cur.rowcount == 0:
            raise ValueError(
                f"No attempt found for run={run_id}, provider={provider_id}, "
                f"case={case_id}, context={context_condition}"
            )

    def list_attempts(self, run_id: str | None = None) -> list[Attempt]:
        """Return all attempts, optionally filtered by run_id."""
        if run_id:
            rows = self.conn.execute(
                "SELECT * FROM attempts WHERE run_id = ? ORDER BY provider_id, case_id",
                (run_id,),
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM attempts ORDER BY created_at, provider_id, case_id"
            ).fetchall()
        return [self._row_to_attempt(r) for r in rows]

    @staticmethod
    def _row_to_attempt(row: sqlite3.Row) -> Attempt:
        data = dict(row)
        data.pop("id", None)
        return Attempt(**data)
