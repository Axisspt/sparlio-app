"""
Live usability report from submitted surveys.

Metrics follow Sparlio_Usability_Auswertung: task success for T1-T8,
questionnaire means F01-F16, and principle averages. Sample workbook rows
are not used. The current survey stores total minutes, not seconds per task.
"""
from __future__ import annotations

import json
import logging
from io import BytesIO
from typing import Any, Dict, List, Optional, Tuple

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Font

from services.admin_store import admin_store

logger = logging.getLogger("sparlio.usability_report")

TASKS = [
    ("T1", "Einkaufsliste mit 5 Artikeln erstellen"),
    ("T2", "Zwei Märkte anhand der Liste vergleichen"),
    ("T3", "Angebot für einen Artikel finden"),
    ("T4", "Artikel löschen und wiederherstellen"),
    ("T5", "Schriftgröße verändern"),
    ("T6", "Rezept für 2 Personen finden"),
    ("T7", "Alternative Zutat finden"),
    ("T8", "Abholung und Zahlungsart auswählen"),
]
PRINCIPLES = [
    ("Aufgabenangemessenheit", 1, 2),
    ("Selbstbeschreibungsfähigkeit", 3, 4),
    ("Erwartungskonformität", 5, 6),
    ("Erlernbarkeit", 7, 8),
    ("Steuerbarkeit", 9, 10),
    ("Robustheit gegen Benutzungsfehler", 11, 12),
    ("Benutzerbindung", 13, 14),
    ("Individualisierbarkeit (Zusatz)", 15, 16),
]


def _score(value: Any) -> Optional[int]:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    if 1 <= number <= 5:
        return number
    return None


def _tasks(survey: Dict[str, Any]) -> List[bool]:
    raw = survey.get("tasks") or []
    flags = [bool(item) for item in list(raw)[:8]]
    while len(flags) < 8:
        flags.append(False)
    return flags


def _normalize(survey: Dict[str, Any], created_at: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(survey, dict):
        return None
    scores = [_score(survey.get(f"q{i}")) for i in range(1, 17)]
    tasks = _tasks(survey)
    minutes = survey.get("minutes")
    try:
        minutes_n = int(minutes) if minutes is not None and minutes != "" else None
    except (TypeError, ValueError):
        minutes_n = None
    if minutes_n is not None:
        minutes_n = max(0, min(240, minutes_n))
    try:
        stamp = float(created_at or survey.get("created_at") or 0)
    except (TypeError, ValueError):
        stamp = 0.0
    if not any(tasks) and not any(scores) and minutes_n is None and not survey.get("completed"):
        # Keep partial rows that answered at least one scored field.
        if not any(survey.get(key) for key in ("d1", "d2", "d3", "d4", "participant_id")):
            return None
    return {
        "created_at": stamp,
        "tasks": tasks,
        "scores": scores,
        "minutes": minutes_n,
        "extra_task": bool((survey.get("tasks") or [None] * 9)[8]) if len(survey.get("tasks") or []) > 8 else False,
    }


def _dedupe_key(row: Dict[str, Any]) -> Tuple[Any, ...]:
    return (
        round(float(row.get("created_at") or 0), 2),
        tuple(row.get("tasks") or []),
        tuple(row.get("scores") or []),
        row.get("minutes"),
    )


def _from_store() -> List[Dict[str, Any]]:
    rows = []
    for item in admin_store.list_usability_feedback():
        normalized = _normalize(item.get("survey") or {}, item.get("created_at"))
        if normalized:
            rows.append(normalized)
    return rows


def _from_pg() -> List[Dict[str, Any]]:
    try:
        from auth_api import DATABASE_URL, _is_pg, get_conn
    except Exception:
        return []
    if not _is_pg() or not DATABASE_URL:
        return []
    conn = None
    try:
        conn = get_conn()
        cur = conn.cursor()
        cur.execute(
            """
            SELECT created_at, minutes, answers_json,
                   q1, q2, q3, q4, q5, q6, q7, q8, q9, q10, q11, q12, q13, q14, q15, q16
            FROM usability_tests
            ORDER BY created_at ASC
            """
        )
        rows = []
        for raw in cur.fetchall():
            if isinstance(raw, dict):
                item = raw
            else:
                cols = [d[0] for d in cur.description]
                item = dict(zip(cols, raw))
            survey: Dict[str, Any] = {}
            blob = item.get("answers_json")
            if blob:
                try:
                    parsed = json.loads(blob) if isinstance(blob, str) else blob
                    if isinstance(parsed, dict):
                        survey.update(parsed)
                except Exception:
                    survey = {}
            for i in range(1, 17):
                if survey.get(f"q{i}") is None and item.get(f"q{i}") is not None:
                    survey[f"q{i}"] = item.get(f"q{i}")
            if survey.get("minutes") is None:
                survey["minutes"] = item.get("minutes")
            normalized = _normalize(survey, item.get("created_at"))
            if normalized:
                rows.append(normalized)
        cur.close()
        return rows
    except Exception as exc:
        logger.warning("usability report postgres read skipped: %s", exc)
        return []
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def load_surveys() -> List[Dict[str, Any]]:
    merged: Dict[Tuple[Any, ...], Dict[str, Any]] = {}
    for row in _from_pg() + _from_store():
        merged[_dedupe_key(row)] = row
    return sorted(merged.values(), key=lambda item: item.get("created_at") or 0)


def _mean(values: List[float]) -> Optional[float]:
    if not values:
        return None
    return sum(values) / len(values)


def build_report(surveys: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    rows = list(surveys if surveys is not None else load_surveys())
    n = len(rows)
    task_stats = []
    successes = 0
    attempts = 0
    for index, (task_id, label) in enumerate(TASKS):
        ok = sum(1 for row in rows if row["tasks"][index])
        task_stats.append(
            {
                "id": task_id,
                "label": label,
                "successes": ok,
                "attempts": n,
                "failures": max(0, n - ok),
                "rate": (ok / n) if n else None,
            }
        )
        successes += ok
        attempts += n
    principles = []
    for name, start, end in PRINCIPLES:
        values: List[float] = []
        agree = 0
        for row in rows:
            for q in range(start, end + 1):
                score = row["scores"][q - 1]
                if score is not None:
                    values.append(float(score))
                    if score >= 4:
                        agree += 1
        principles.append(
            {
                "name": name,
                "questions": f"F{start:02d}–F{end:02d}",
                "answers": len(values),
                "mean": _mean(values),
                "agree_rate": (agree / len(values)) if values else None,
            }
        )
    question_means = []
    for q in range(1, 17):
        values = [float(row["scores"][q - 1]) for row in rows if row["scores"][q - 1] is not None]
        question_means.append({"id": f"F{q:02d}", "answers": len(values), "mean": _mean(values)})
    intent_answers = [row["scores"][13] for row in rows if row["scores"][13] is not None]
    intent_yes = sum(1 for score in intent_answers if score >= 4)
    minutes = [row["minutes"] for row in rows if row.get("minutes") is not None]
    extra_ok = sum(1 for row in rows if row.get("extra_task"))
    updated = max((row.get("created_at") or 0) for row in rows) if rows else None
    return {
        "ok": True,
        "participants": n,
        "attempts": attempts,
        "successes": successes,
        "failures": max(0, attempts - successes),
        "success_rate": (successes / attempts) if attempts else None,
        "avg_minutes": _mean([float(v) for v in minutes]),
        "timed_surveys": len(minutes),
        "intent_yes": intent_yes,
        "intent_answers": len(intent_answers),
        "intent_rate": (intent_yes / len(intent_answers)) if intent_answers else None,
        "tasks": task_stats,
        "principles": principles,
        "questions": question_means,
        "extra_task_successes": extra_ok,
        "updated_at": updated,
        "rows": [
            {
                "id": f"P{index + 1:02d}",
                "tasks": [1 if flag else 0 for flag in row["tasks"]],
                "scores": row["scores"],
                "minutes": row.get("minutes"),
            }
            for index, row in enumerate(rows)
        ],
        "note": (
            "Nur abgeschickte Usability-Tests. Die Beispielzeilen der Excel-Datei sind nicht enthalten. "
            "Die aktuelle Umfrage speichert die Gesamtzeit in Minuten, keine Sekunden je Aufgabe."
        ),
    }


def workbook_bytes(surveys: Optional[List[Dict[str, Any]]] = None) -> bytes:
    rows = list(surveys if surveys is not None else load_surveys())
    report = build_report(rows)
    wb = Workbook()

    overview = wb.active
    overview.title = "Übersicht"
    overview["A1"] = "sparlio.  |  Usability-Analyse · Live-Auswertung"
    overview["A2"] = "Nur abgeschickte Usability-Tests. Beispielzahlen der Ausgangsdatei sind nicht enthalten."
    overview["A5"] = "Kennzahl"
    overview["B5"] = "Definition"
    overview["C5"] = "Ergebnis"
    overview["D5"] = "Einheit"
    overview_rows = [
        ("Stichprobe", "Anzahl abgeschickter Tests", report["participants"], "Personen"),
        ("Versuche", "T1–T8 aller Tests", report["attempts"], "Aufgaben"),
        ("Erfolge", "Als erledigt markiert", report["successes"], "Aufgaben"),
        ("Quote", "Erfolge / Versuche", report["success_rate"], "Anteil"),
        ("Misserfolge", "Nicht als erledigt markiert", report["failures"], "Aufgaben"),
        ("Ø Gesamtzeit", "Mittel der gespeicherten Gesamtzeit", report["avg_minutes"], "Minuten"),
        ("Nutzungsabsicht", "F14: Zustimmung ≥ 4", report["intent_yes"], "Personen"),
        ("Anteil", "Zustimmung / gültige F14-Antworten", report["intent_rate"], "Anteil"),
    ]
    for offset, item in enumerate(overview_rows):
        for col, value in enumerate(item, start=1):
            overview.cell(6 + offset, col, value)
    overview["A16"] = "ID"
    overview["B16"] = "Testaufgabe"
    overview["C16"] = "Erfolge"
    overview["D16"] = "Versuche"
    overview["E16"] = "Erfolgsquote"
    for index, task in enumerate(report["tasks"]):
        overview.cell(17 + index, 1, task["id"])
        overview.cell(17 + index, 2, task["label"])
        overview.cell(17 + index, 3, task["successes"])
        overview.cell(17 + index, 4, task["attempts"])
        overview.cell(17 + index, 5, task["rate"])
    overview["B27"] = "Interaktionsprinzip"
    overview["C27"] = "Ø"
    for index, principle in enumerate(report["principles"]):
        overview.cell(28 + index, 2, principle["name"])
        overview.cell(28 + index, 3, None if principle["mean"] is None else round(principle["mean"], 2))
    overview["A37"] = report["note"]

    tasks = wb.create_sheet("Aufgabentest")
    tasks["A1"] = "sparlio.  |  Methode 1 · Aufgabenerfolg"
    tasks["A2"] = "1 = als erledigt markiert, 0 = nicht als erledigt markiert. IDs sind anonym."
    headers = ["Person"] + [item[0] for item in TASKS] + ["Erfolge", "Erfolgsquote"]
    for col, header in enumerate(headers, start=1):
        tasks.cell(5, col, header)
    last = 5 + max(len(rows), 1)
    for index, row in enumerate(rows):
        excel_row = 6 + index
        tasks.cell(excel_row, 1, f"P{index + 1:02d}")
        for task_index, flag in enumerate(row["tasks"]):
            tasks.cell(excel_row, 2 + task_index, 1 if flag else 0)
        tasks.cell(excel_row, 10, f"=SUM(B{excel_row}:I{excel_row})")
        tasks.cell(excel_row, 11, f"=IFERROR(J{excel_row}/COUNT(B{excel_row}:I{excel_row}),0)")
    if not rows:
        last = 5
    summary_start = last + 2
    tasks.cell(summary_start, 1, "Erfolge")
    tasks.cell(summary_start + 1, 1, "Versuche")
    tasks.cell(summary_start + 2, 1, "Nicht erfolgreich")
    tasks.cell(summary_start + 3, 1, "Erfolgsquote")
    for col in range(2, 10):
        letter = chr(64 + col)
        if rows:
            tasks.cell(summary_start, col, f"=SUM({letter}6:{letter}{last})")
            tasks.cell(summary_start + 1, col, f"=COUNT({letter}6:{letter}{last})")
        else:
            tasks.cell(summary_start, col, 0)
            tasks.cell(summary_start + 1, col, 0)
        tasks.cell(summary_start + 2, col, f"={letter}{summary_start + 1}-{letter}{summary_start}")
        tasks.cell(summary_start + 3, col, f"=IFERROR({letter}{summary_start}/{letter}{summary_start + 1},0)")
    if rows:
        chart = BarChart()
        chart.title = "Erfolgsquote T1–T8"
        chart.y_axis.title = "Anteil"
        data = Reference(tasks, min_col=2, max_col=9, min_row=summary_start + 3, max_row=summary_start + 3)
        cats = Reference(tasks, min_col=2, max_col=9, min_row=5, max_row=5)
        chart.add_data(data, from_rows=True, titles_from_data=False)
        chart.set_categories(cats)
        chart.shape = 4
        chart.legend = None
        tasks.add_chart(chart, "A" + str(summary_start + 6))

    times = wb.create_sheet("Bearbeitungszeit")
    times["A1"] = "sparlio.  |  Gesamtzeit der abgeschickten Tests"
    times["A2"] = "Die aktuelle Umfrage speichert Minuten insgesamt, keine Sekunden je Aufgabe."
    times["A5"] = "Person"
    times["B5"] = "Gesamtzeit (Min.)"
    for index, row in enumerate(rows):
        times.cell(6 + index, 1, f"P{index + 1:02d}")
        times.cell(6 + index, 2, row.get("minutes"))
    time_last = 5 + len(rows)
    times.cell(time_last + 2, 1, "Ø Gesamtzeit (Min.)")
    if rows:
        times.cell(time_last + 2, 2, f"=IFERROR(AVERAGE(B6:B{time_last}),\"\")")
    else:
        times.cell(time_last + 2, 2, None)

    questions = wb.create_sheet("Fragebogen")
    questions["A1"] = "sparlio.  |  Methode 1 · Fragebogen"
    questions["A2"] = "16 Aussagen · Skala 1–5. Leere Zelle = keine Antwort."
    questions["A5"] = "Person"
    for q in range(1, 17):
        questions.cell(5, 1 + q, f"F{q:02d}")
    for index, row in enumerate(rows):
        excel_row = 6 + index
        questions.cell(excel_row, 1, f"P{index + 1:02d}")
        for q, score in enumerate(row["scores"], start=1):
            questions.cell(excel_row, 1 + q, score)
    q_last = 5 + len(rows)
    questions.cell(q_last + 2, 1, "Ø Bewertung")
    for q in range(1, 17):
        letter = chr(64 + 1 + q) if q < 26 else "A"
        # columns B-Q
        letter = chr(ord("A") + q)
        if rows:
            questions.cell(q_last + 2, 1 + q, f"=IFERROR(AVERAGE({letter}6:{letter}{q_last}),\"\")")

    criteria = wb.create_sheet("Kriterien")
    criteria["A1"] = "sparlio.  |  Methode 1 · Bewertung nach Interaktionsprinzipien"
    criteria["A5"] = "Interaktionsprinzip"
    criteria["B5"] = "Fragen"
    criteria["C5"] = "Antworten"
    criteria["D5"] = "Ø"
    criteria["E5"] = "Zustimmung ≥ 4"
    for index, principle in enumerate(report["principles"]):
        criteria.cell(6 + index, 1, principle["name"])
        criteria.cell(6 + index, 2, principle["questions"])
        criteria.cell(6 + index, 3, principle["answers"])
        criteria.cell(6 + index, 4, None if principle["mean"] is None else round(principle["mean"], 2))
        criteria.cell(6 + index, 5, principle["agree_rate"])
    if rows:
        chart = BarChart()
        chart.title = "Mittelwerte der Interaktionsprinzipien"
        chart.y_axis.title = "Ø 1–5"
        data = Reference(criteria, min_col=4, max_col=4, min_row=5, max_row=13)
        cats = Reference(criteria, min_col=1, min_row=6, max_row=13)
        chart.add_data(data, titles_from_data=True)
        chart.set_categories(cats)
        chart.shape = 4
        chart.legend = None
        criteria.add_chart(chart, "A16")

    for sheet in wb.worksheets:
        sheet["A1"].font = Font(bold=True, size=14)
        sheet.column_dimensions["A"].width = 36
        sheet.column_dimensions["B"].width = 42

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
