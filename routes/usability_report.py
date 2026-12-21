"""Public live usability report. Aggregates only — no names, emails, or free text."""
from __future__ import annotations

import json

from fastapi import APIRouter, Response

from services.usability_report import build_report, workbook_bytes

router = APIRouter(tags=["usability-report"])


@router.get("/api/usability-report")
async def usability_report():
    payload = build_report()
    return Response(
        content=json.dumps(payload, ensure_ascii=False),
        media_type="application/json",
        headers={"Cache-Control": "no-store"},
    )


@router.get("/api/usability-report.xlsx")
async def usability_report_xlsx():
    data = workbook_bytes()
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": 'attachment; filename="sparlio-usability-auswertung-live.xlsx"',
        },
    )
