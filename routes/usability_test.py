"""
Usability-test submissions from the public feedback chip.

Stored in the Creator Ops inbox (admin_store) and, when DATABASE_URL is
Postgres, also in public.usability_tests. Reading stays on the creator desk.
"""
from __future__ import annotations

import json
import logging
import time
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from services.admin_store import admin_store
from services.client_ip import client_ip
from services.rate_limit import public_write_limiter

logger = logging.getLogger("sparlio.usability")

router = APIRouter(prefix="/api", tags=["usability"])

_COMPLETED = {"yes", "partial", "no"}


class UsabilityIn(BaseModel):
    participant_id: str = Field("", max_length=80)
    completed: str = ""
    minutes: Optional[int] = Field(None, ge=0, le=240)
    q1: Optional[int] = Field(None, ge=1, le=5)
    q2: Optional[int] = Field(None, ge=1, le=5)
    q3: Optional[int] = Field(None, ge=1, le=5)
    q4: Optional[int] = Field(None, ge=1, le=5)
    q5: Optional[int] = Field(None, ge=1, le=5)
    q6: Optional[int] = Field(None, ge=1, le=5)
    q7: Optional[int] = Field(None, ge=1, le=5)
    q8: Optional[int] = Field(None, ge=1, le=5)
    q9: Optional[int] = Field(None, ge=1, le=5)
    q10: Optional[int] = Field(None, ge=1, le=5)
    q11: Optional[int] = Field(None, ge=1, le=5)
    q12: Optional[int] = Field(None, ge=1, le=5)
    q13: Optional[int] = Field(None, ge=1, le=5)
    q14: Optional[int] = Field(None, ge=1, le=5)
    q15: Optional[int] = Field(None, ge=1, le=5)
    q16: Optional[int] = Field(None, ge=1, le=5)
    d1: str = Field("", max_length=800)
    d2: str = Field("", max_length=800)
    d2_note: str = Field("", max_length=400)
    d3: str = Field("", max_length=800)
    d4: str = Field("", max_length=800)
    d4_why: str = Field("", max_length=400)
    tasks: List[bool] = Field(default_factory=list)
    task_notes: List[str] = Field(default_factory=list)
    language: str = ""
    opened_at: Optional[float] = None
    page: str = ""
    user_email: str = ""
    honeypot: str = ""


def _choice(value: str, allowed: set) -> str:
    raw = (value or "").strip().lower()
    return raw if raw in allowed else ""


def _minutes(body: UsabilityIn, created_at: float) -> Optional[int]:
    opened = body.opened_at
    if isinstance(opened, (int, float)) and opened > 0:
        span = created_at - float(opened)
        if 0 <= span <= 86400 * 3:
            return max(0, min(240, int(round(span / 60.0))))
    return body.minutes


def _task_notes(body: UsabilityIn) -> List[str]:
    notes = [str(item or "").strip()[:240] for item in list(body.task_notes or [])[:9]]
    while len(notes) < 9:
        notes.append("")
    return notes


def _tasks(body: UsabilityIn) -> List[bool]:
    flags = [bool(item) for item in list(body.tasks or [])[:9]]
    while len(flags) < 9:
        flags.append(False)
    return flags


def _survey_dict(body: UsabilityIn, created_at: float) -> Dict[str, Any]:
    tasks = _tasks(body)
    scores = {f"q{i}": getattr(body, f"q{i}") for i in range(1, 17)}
    return {
        "participant_id": (body.participant_id or "").strip()[:80],
        "completed": _choice(body.completed, _COMPLETED),
        "minutes": _minutes(body, created_at),
        "tasks": tasks,
        "task_notes": _task_notes(body),
        **scores,
        "d1": (body.d1 or "").strip()[:800],
        "d2": (body.d2 or "").strip()[:800],
        "d3": (body.d3 or "").strip()[:800],
        "d4": (body.d4 or "").strip()[:800],
        "language": (body.language or "").strip().lower()[:12],
        "opened_at": body.opened_at,
        "created_at": created_at,
    }


def _has_answer(survey: Dict[str, Any]) -> bool:
    if survey.get("participant_id") or survey.get("completed"):
        return True
    if survey.get("minutes") is not None:
        return True
    if any(survey.get(f"q{i}") for i in range(1, 17)):
        return True
    if any(survey.get("tasks") or []):
        return True
    if any(survey.get("task_notes") or []):
        return True
    return any(survey.get(k) for k in ("d1", "d2", "d3", "d4"))


def _summary(survey: Dict[str, Any]) -> str:
    scores = " ".join(
        f"Q{i}={survey.get(f'q{i}') if survey.get(f'q{i}') is not None else '-'}"
        for i in range(1, 17)
    )
    lines = [
        f"Usability test {survey.get('participant_id') or '(no id)'}",
        f"language={survey.get('language') or '-'}",
        f"minutes={survey.get('minutes') if survey.get('minutes') is not None else '-'}",
        "tasks=" + "".join("Y" if flag else "N" for flag in (survey.get("tasks") or [])),
        "notes=" + " | ".join(
            f"T{i + 1}:{note}" for i, note in enumerate(survey.get("task_notes") or []) if note
        ),
        scores,
        f"D1: {survey.get('d1') or '-'}",
        f"D2: {survey.get('d2') or '-'}",
        f"D3: {survey.get('d3') or '-'}",
        f"D4: {survey.get('d4') or '-'}",
    ]
    return "\n".join(lines)[:3900]


def _store_pg(survey: Dict[str, Any], user_email: str, page: str) -> Optional[str]:
    try:
        from auth_api import DATABASE_URL, get_conn, _is_pg
    except Exception:
        return None
    if not _is_pg() or not DATABASE_URL:
        return None
    row_id = str(uuid.uuid4())
    conn = None
    try:
        conn = get_conn()
        cur = conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS usability_tests (
              id TEXT PRIMARY KEY,
              created_at DOUBLE PRECISION NOT NULL,
              language TEXT,
              participant_id TEXT,
              completed TEXT,
              minutes INTEGER,
              q1 SMALLINT, q2 SMALLINT, q3 SMALLINT, q4 SMALLINT,
              q5 SMALLINT, q6 SMALLINT, q7 SMALLINT, q8 SMALLINT,
              q9 SMALLINT, q10 SMALLINT, q11 SMALLINT, q12 SMALLINT,
              q13 SMALLINT, q14 SMALLINT, q15 SMALLINT, q16 SMALLINT,
              d1 TEXT, d2 TEXT, d2_note TEXT, d3 TEXT, d4 TEXT, d4_why TEXT,
              page TEXT, user_email TEXT, answers_json TEXT
            )
            """
        )
        try:
            cur.execute("SAVEPOINT usability_rls")
            cur.execute("ALTER TABLE usability_tests ENABLE ROW LEVEL SECURITY")
            cur.execute("REVOKE ALL ON TABLE usability_tests FROM anon, authenticated")
            cur.execute("GRANT INSERT ON TABLE usability_tests TO anon, authenticated")
            cur.execute(
                """
                DO $$
                BEGIN
                  IF NOT EXISTS (
                    SELECT 1 FROM pg_policies
                    WHERE schemaname = 'public'
                      AND tablename = 'usability_tests'
                      AND policyname = 'usability_tests_insert'
                  ) THEN
                    CREATE POLICY usability_tests_insert
                      ON usability_tests
                      FOR INSERT
                      TO anon, authenticated
                      WITH CHECK (true);
                  END IF;
                END $$;
                """
            )
            cur.execute("RELEASE SAVEPOINT usability_rls")
        except Exception as exc:
            logger.warning("usability rls setup skipped: %s", exc)
            try:
                cur.execute("ROLLBACK TO SAVEPOINT usability_rls")
            except Exception:
                pass
        for col in range(8, 17):
            cur.execute(f"ALTER TABLE usability_tests ADD COLUMN IF NOT EXISTS q{col} SMALLINT")
        cur.execute(
            """
            INSERT INTO usability_tests (
              id, created_at, language, participant_id, completed, minutes,
              q1, q2, q3, q4, q5, q6, q7, q8, q9, q10, q11, q12, q13, q14, q15, q16,
              d1, d2, d3, d4,
              page, user_email, answers_json
            ) VALUES (
              %s,%s,%s,%s,%s,%s,
              %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,
              %s,%s,%s,%s,
              %s,%s,%s
            )
            """,
            (
                row_id,
                survey["created_at"],
                survey.get("language") or None,
                survey.get("participant_id") or None,
                survey.get("completed") or None,
                survey.get("minutes"),
                survey.get("q1"),
                survey.get("q2"),
                survey.get("q3"),
                survey.get("q4"),
                survey.get("q5"),
                survey.get("q6"),
                survey.get("q7"),
                survey.get("q8"),
                survey.get("q9"),
                survey.get("q10"),
                survey.get("q11"),
                survey.get("q12"),
                survey.get("q13"),
                survey.get("q14"),
                survey.get("q15"),
                survey.get("q16"),
                survey.get("d1") or None,
                survey.get("d2") or None,
                survey.get("d3") or None,
                survey.get("d4") or None,
                (page or "")[:200],
                (user_email or "")[:320],
                json.dumps(survey, ensure_ascii=False)[:16000],
            ),
        )
        conn.commit()
        try:
            cur.close()
            conn.close()
        except Exception:
            pass
        return row_id
    except Exception as exc:
        logger.warning("usability postgres insert failed: %s", exc)
        try:
            if conn is not None:
                conn.close()
        except Exception:
            pass
        return None


@router.post("/usability-test")
async def submit_usability(body: UsabilityIn, request: Request):
    if (body.honeypot or "").strip():
        return {"ok": True, "stored": False}

    allowed, retry_after = public_write_limiter.allow("usability:" + client_ip(request))
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Too many submissions. Please wait a moment.",
            headers={"Retry-After": str(retry_after)},
        )

    created_at = time.time()
    survey = _survey_dict(body, created_at)
    if not _has_answer(survey):
        raise HTTPException(400, "Add at least one answer.")

    email = (body.user_email or "").strip().lower()[:320]
    page = (body.page or "usability-test")[:200]
    meta = {
        "kind": "usability",
        "source": "usability-test",
        "survey": survey,
        "user_email": email,
        "page_url": page,
        "language": survey.get("language") or "",
        "ip_hash": str(abs(hash(client_ip(request))) % 10_000_000),
    }
    row = admin_store.add_feedback(
        message=_summary(survey),
        rating=None,
        page=page,
        meta=meta,
    )
    pg_id = _store_pg(survey, email, page)
    return {
        "ok": True,
        "stored": True,
        "id": row.get("id") or pg_id,
        "participant_id": survey.get("participant_id") or "",
        "created_at": created_at,
        "stored_pg": bool(pg_id),
    }
