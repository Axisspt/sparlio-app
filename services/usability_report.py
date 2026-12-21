"""
Live usability report.

Starts with the labeled presentation example dataset (n = 10, simulated)
and adds submitted surveys. Task success and questionnaire figures update
when new surveys arrive. Per-task seconds stay with the example dataset;
the live survey stores total minutes only.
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
from services.usability_baseline import (
    BASELINE_NOTE,
    DEBRIEF,
    INSPECTION,
    MEASURES,
    SEVERITY,
    baseline_rows,
)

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
        if not any(survey.get(key) for key in ("d1", "d2", "d3", "d4", "participant_id")):
            return None
    return {
        "created_at": stamp,
        "kind": "live",
        "tasks": tasks,
        "scores": scores,
        "minutes": minutes_n,
        "seconds": [None] * 8,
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


def report_rows() -> List[Dict[str, Any]]:
    return baseline_rows() + load_surveys()


def _mean(values: List[float]) -> Optional[float]:
    if not values:
        return None
    return sum(values) / len(values)


def build_report(surveys: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    rows = list(surveys if surveys is not None else report_rows())
    n = len(rows)
    baseline_n = sum(1 for row in rows if row.get("kind") == "beispiel")
    live_n = n - baseline_n
    task_stats = []
    successes = 0
    attempts = 0
    timed_seconds: List[float] = []
    for index, (task_id, label) in enumerate(TASKS):
        ok = sum(1 for row in rows if row["tasks"][index])
        seconds = [
            float(row["seconds"][index])
            for row in rows
            if row.get("seconds") and row["seconds"][index] is not None
        ]
        timed_seconds.extend(seconds)
        task_stats.append(
            {
                "id": task_id,
                "label": label,
                "successes": ok,
                "attempts": n,
                "failures": max(0, n - ok),
                "rate": (ok / n) if n else None,
                "avg_seconds": _mean(seconds),
                "time_count": len(seconds),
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
    live_stamps = [row.get("created_at") or 0 for row in rows if row.get("kind") == "live"]
    updated = max(live_stamps) if live_stamps else None
    rates = {task["id"]: task["rate"] for task in task_stats}
    severity_counts = []
    for level, label in SEVERITY:
        count = sum(1 for item in INSPECTION if item[2] == level)
        severity_counts.append(
            {
                "level": level,
                "label": label,
                "count": count,
                "share": count / len(INSPECTION) if INSPECTION else None,
            }
        )
    return {
        "ok": True,
        "participants": n,
        "baseline_participants": baseline_n,
        "live_participants": live_n,
        "attempts": attempts,
        "successes": successes,
        "failures": max(0, attempts - successes),
        "success_rate": (successes / attempts) if attempts else None,
        "avg_seconds": _mean(timed_seconds),
        "timed_tasks": len(timed_seconds),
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
                "kind": row.get("kind") or "live",
                "source": "Beispiel" if row.get("kind") == "beispiel" else "Live",
                "tasks": [1 if flag else 0 for flag in row["tasks"]],
                "scores": row["scores"],
                "minutes": row.get("minutes"),
                "seconds": row.get("seconds") or [None] * 8,
            }
            for index, row in enumerate(rows)
        ],
        "debrief": [
            {"topic": topic, "quote": quote, "principle": principle, "measure": measure}
            for topic, quote, principle, measure in DEBRIEF
        ],
        "inspection": [
            {
                "principle": principle,
                "finding": finding,
                "severity": severity,
                "label": label,
                "idea": idea,
            }
            for principle, finding, severity, label, idea in INSPECTION
        ],
        "severity": severity_counts,
        "measures": [
            {
                "priority": priority,
                "measure": measure,
                "task": task,
                "rate": rates.get(task),
                "severity": severity,
                "reason": reason,
                "status": "Offen",
            }
            for priority, measure, task, severity, reason in MEASURES
        ],
        "note": BASELINE_NOTE,
    }


def _style_header(sheet) -> None:
    sheet["A1"].font = Font(bold=True, size=14)
    sheet.column_dimensions["A"].width = 36
    sheet.column_dimensions["B"].width = 42


def workbook_bytes(surveys: Optional[List[Dict[str, Any]]] = None) -> bytes:
    rows = list(surveys if surveys is not None else report_rows())
    report = build_report(rows)
    wb = Workbook()

    overview = wb.active
    overview.title = "Übersicht"
    overview["A1"] = "sparlio.  |  Usability-Analyse · Live-Auswertung"
    overview["A2"] = report["note"]
    overview["A5"] = "Kennzahl"
    overview["B5"] = "Definition"
    overview["C5"] = "Ergebnis"
    overview["D5"] = "Einheit"
    overview_rows = [
        ("Stichprobe", "Beispieldaten plus abgeschickte Tests", report["participants"], "Personen"),
        ("davon Beispiel", "Präsentationsdatensatz, simuliert", report["baseline_participants"], "Personen"),
        ("davon Live", "Abgeschickte Usability-Tests", report["live_participants"], "Personen"),
        ("Versuche", "T1–T8 aller Personen", report["attempts"], "Aufgaben"),
        ("Erfolge", "Als erledigt bzw. erfolgreich", report["successes"], "Aufgaben"),
        ("Quote", "Erfolge / Versuche", report["success_rate"], "Anteil"),
        ("Misserfolge", "Nicht erfolgreich", report["failures"], "Aufgaben"),
        ("Ø Zeit", "Mittel der Beispiel-Sekunden erfolgreicher Aufgaben", report["avg_seconds"], "Sekunden"),
        ("Ø Gesamtzeit Live", "Mittel der gespeicherten Gesamtzeit neuer Tests", report["avg_minutes"], "Minuten"),
        ("Nutzungsabsicht", "F14: Zustimmung ≥ 4", report["intent_yes"], "Personen"),
        ("Anteil", "Zustimmung / gültige F14-Antworten", report["intent_rate"], "Anteil"),
    ]
    for offset, item in enumerate(overview_rows):
        for col, value in enumerate(item, start=1):
            overview.cell(6 + offset, col, value)
    overview["A19"] = "ID"
    overview["B19"] = "Testaufgabe"
    overview["C19"] = "Erfolge"
    overview["D19"] = "Versuche"
    overview["E19"] = "Erfolgsquote"
    overview["F19"] = "Ø Zeit Beispiel (s)"
    for index, task in enumerate(report["tasks"]):
        overview.cell(20 + index, 1, task["id"])
        overview.cell(20 + index, 2, task["label"])
        overview.cell(20 + index, 3, task["successes"])
        overview.cell(20 + index, 4, task["attempts"])
        overview.cell(20 + index, 5, task["rate"])
        overview.cell(20 + index, 6, None if task["avg_seconds"] is None else round(task["avg_seconds"], 1))
    overview["B30"] = "Interaktionsprinzip"
    overview["C30"] = "Ø"
    for index, principle in enumerate(report["principles"]):
        overview.cell(31 + index, 2, principle["name"])
        overview.cell(31 + index, 3, None if principle["mean"] is None else round(principle["mean"], 2))
    if rows:
        chart = BarChart()
        chart.title = "Erfolgsquote T1–T8"
        chart.y_axis.title = "Anteil"
        data = Reference(overview, min_col=5, max_col=5, min_row=19, max_row=27)
        cats = Reference(overview, min_col=1, min_row=20, max_row=27)
        chart.add_data(data, titles_from_data=True)
        chart.set_categories(cats)
        chart.shape = 4
        chart.legend = None
        overview.add_chart(chart, "A40")
        chart2 = BarChart()
        chart2.title = "Mittelwerte der Interaktionsprinzipien"
        chart2.y_axis.title = "Ø 1–5"
        data2 = Reference(overview, min_col=3, max_col=3, min_row=30, max_row=38)
        cats2 = Reference(overview, min_col=2, min_row=31, max_row=38)
        chart2.add_data(data2, titles_from_data=True)
        chart2.set_categories(cats2)
        chart2.shape = 4
        chart2.legend = None
        overview.add_chart(chart2, "E40")

    tasks = wb.create_sheet("Aufgabentest")
    tasks["A1"] = "sparlio.  |  Methode 1 · Aufgabenerfolg"
    tasks["A2"] = "1 = erfolgreich, 0 = nicht erfolgreich. P01–P10 sind Beispieldaten. Spätere IDs sind anonyme Live-Tests."
    headers = ["Person", "Quelle"] + [item[0] for item in TASKS] + ["Erfolge", "Erfolgsquote"]
    for col, header in enumerate(headers, start=1):
        tasks.cell(5, col, header)
    first = 6
    last = 5 + len(rows)
    for index, row in enumerate(rows):
        excel_row = first + index
        tasks.cell(excel_row, 1, f"P{index + 1:02d}")
        tasks.cell(excel_row, 2, "Beispiel" if row.get("kind") == "beispiel" else "Live")
        for task_index, flag in enumerate(row["tasks"]):
            tasks.cell(excel_row, 3 + task_index, 1 if flag else 0)
        tasks.cell(excel_row, 11, f"=SUM(C{excel_row}:J{excel_row})")
        tasks.cell(excel_row, 12, f"=IFERROR(K{excel_row}/COUNT(C{excel_row}:J{excel_row}),0)")
    summary_start = last + 2
    tasks.cell(summary_start, 1, "Erfolge")
    tasks.cell(summary_start + 1, 1, "Versuche")
    tasks.cell(summary_start + 2, 1, "Nicht erfolgreich")
    tasks.cell(summary_start + 3, 1, "Erfolgsquote")
    for col in range(3, 11):
        letter = chr(64 + col)
        tasks.cell(summary_start, col, f"=SUM({letter}{first}:{letter}{last})")
        tasks.cell(summary_start + 1, col, f"=COUNT({letter}{first}:{letter}{last})")
        tasks.cell(summary_start + 2, col, f"={letter}{summary_start + 1}-{letter}{summary_start}")
        tasks.cell(summary_start + 3, col, f"=IFERROR({letter}{summary_start}/{letter}{summary_start + 1},0)")
    chart = BarChart()
    chart.title = "Erfolgsquote T1–T8"
    chart.y_axis.title = "Anteil"
    data = Reference(tasks, min_col=3, max_col=10, min_row=summary_start + 3, max_row=summary_start + 3)
    cats = Reference(tasks, min_col=3, max_col=10, min_row=5, max_row=5)
    chart.add_data(data, from_rows=True, titles_from_data=False)
    chart.set_categories(cats)
    chart.shape = 4
    chart.legend = None
    tasks.add_chart(chart, "A" + str(summary_start + 6))

    times = wb.create_sheet("Bearbeitungszeit")
    times["A1"] = "sparlio.  |  Methode 1 · Bearbeitungszeit"
    times["A2"] = "Sekunden je erfolgreicher Aufgabe im Beispieldatensatz. Neue Tests speichern nur die Gesamtzeit in Minuten."
    times["A5"] = "Person"
    times["B5"] = "Quelle"
    for index, (task_id, _label) in enumerate(TASKS):
        times.cell(5, 3 + index, task_id)
    times["K5"] = "Ø Zeit (s)"
    baseline = [row for row in rows if row.get("kind") == "beispiel"]
    for index, row in enumerate(baseline):
        excel_row = 6 + index
        times.cell(excel_row, 1, f"P{index + 1:02d}")
        times.cell(excel_row, 2, "Beispiel")
        seconds = row.get("seconds") or [None] * 8
        for task_index, value in enumerate(seconds):
            times.cell(excel_row, 3 + task_index, value)
        times.cell(excel_row, 11, f"=IFERROR(AVERAGE(C{excel_row}:J{excel_row}),\"\")")
    time_last = 5 + len(baseline)
    times.cell(time_last + 2, 1, "Ø Zeit (s)")
    for col in range(3, 11):
        letter = chr(64 + col)
        times.cell(time_last + 2, col, f"=IFERROR(AVERAGE({letter}6:{letter}{time_last}),\"\")")
    times.cell(time_last + 2, 11, None if report["avg_seconds"] is None else round(report["avg_seconds"], 1))
    live_rows = [(index, row) for index, row in enumerate(rows) if row.get("kind") != "beispiel"]
    live_start = time_last + 5
    times.cell(live_start, 1, "Live-Tests · Gesamtzeit")
    times.cell(live_start + 1, 1, "Person")
    times.cell(live_start + 1, 2, "Gesamtzeit (Min.)")
    for offset, (index, row) in enumerate(live_rows):
        times.cell(live_start + 2 + offset, 1, f"P{index + 1:02d}")
        times.cell(live_start + 2 + offset, 2, row.get("minutes"))
    if report["tasks"]:
        chart = BarChart()
        chart.title = "Ø Zeit je Aufgabe (Beispieldatensatz)"
        chart.y_axis.title = "Sekunden"
        # values are written as formulas; also write numeric averages for the chart
        chart_row = time_last + 4 + max(len(live_rows), 1) + 3
        times.cell(chart_row, 1, "Aufgabe")
        times.cell(chart_row, 2, "Ø Sekunden")
        for index, task in enumerate(report["tasks"]):
            times.cell(chart_row + 1 + index, 1, task["id"])
            times.cell(chart_row + 1 + index, 2, None if task["avg_seconds"] is None else round(task["avg_seconds"], 1))
        data = Reference(times, min_col=2, max_col=2, min_row=chart_row, max_row=chart_row + 8)
        cats = Reference(times, min_col=1, min_row=chart_row + 1, max_row=chart_row + 8)
        chart.add_data(data, titles_from_data=True)
        chart.set_categories(cats)
        chart.shape = 4
        chart.legend = None
        times.add_chart(chart, "D" + str(chart_row))

    questions = wb.create_sheet("Fragebogen")
    questions["A1"] = "sparlio.  |  Methode 1 · Fragebogen"
    questions["A2"] = "16 Aussagen · Skala 1–5. P01–P10 sind Beispieldaten."
    questions["A5"] = "Person"
    questions["B5"] = "Quelle"
    for q in range(1, 17):
        questions.cell(5, 2 + q, f"F{q:02d}")
    for index, row in enumerate(rows):
        excel_row = 6 + index
        questions.cell(excel_row, 1, f"P{index + 1:02d}")
        questions.cell(excel_row, 2, "Beispiel" if row.get("kind") == "beispiel" else "Live")
        for q, score in enumerate(row["scores"], start=1):
            questions.cell(excel_row, 2 + q, score)
    q_last = 5 + len(rows)
    questions.cell(q_last + 2, 1, "Ø Bewertung")
    for q in range(1, 17):
        letter = chr(ord("B") + q)
        questions.cell(q_last + 2, 2 + q, f"=IFERROR(AVERAGE({letter}6:{letter}{q_last}),\"\")")

    criteria = wb.create_sheet("Kriterien")
    criteria["A1"] = "sparlio.  |  Methode 1 · Bewertung nach Interaktionsprinzipien"
    criteria["A2"] = "Mittelwerte aus Beispieldaten und abgeschickten Tests."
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

    debrief = wb.create_sheet("Nachbesprechung")
    debrief["A1"] = "sparlio.  |  Methode 1 · Nachbesprechung"
    debrief["A2"] = "Qualitative Beispielantworten der Präsentation. Keine Live-Freitexte."
    for col, header in enumerate(["Thema", "Beispielantwort", "Zuordnung", "Abgeleitete Maßnahme"], start=1):
        debrief.cell(5, col, header)
    for index, item in enumerate(report["debrief"]):
        debrief.cell(6 + index, 1, item["topic"])
        debrief.cell(6 + index, 2, item["quote"])
        debrief.cell(6 + index, 3, item["principle"])
        debrief.cell(6 + index, 4, item["measure"])

    inspection = wb.create_sheet("Inspektion")
    inspection["A1"] = "sparlio.  |  Methode 2 · Normorientierte Inspektion"
    inspection["A2"] = "Beispielbefunde der Präsentation. Schweregrade 0–4."
    for col, header in enumerate(["Interaktionsprinzip", "Möglicher Befund", "Schweregrad", "Einstufung", "Prüf- / Verbesserungsidee"], start=1):
        inspection.cell(5, col, header)
    for index, item in enumerate(report["inspection"]):
        inspection.cell(6 + index, 1, item["principle"])
        inspection.cell(6 + index, 2, item["finding"])
        inspection.cell(6 + index, 3, item["severity"])
        inspection.cell(6 + index, 4, item["label"])
        inspection.cell(6 + index, 5, item["idea"])
    inspection["A15"] = "Schweregrad"
    inspection["B15"] = "Definition"
    inspection["C15"] = "Anzahl"
    inspection["D15"] = "Anteil"
    for index, item in enumerate(report["severity"]):
        inspection.cell(16 + index, 1, item["level"])
        inspection.cell(16 + index, 2, item["label"])
        inspection.cell(16 + index, 3, item["count"])
        inspection.cell(16 + index, 4, item["share"])

    measures = wb.create_sheet("Maßnahmen")
    measures["A1"] = "sparlio.  |  Zusammenführung · Verbesserungsmaßnahmen"
    measures["A2"] = "Prioritäten der Präsentation. Erfolgsquoten folgen der aktuellen Auswertung."
    for col, header in enumerate(["Priorität", "Maßnahme", "Testbezug", "Erfolgsquote", "Schweregrad", "Begründung", "Status"], start=1):
        measures.cell(5, col, header)
    for index, item in enumerate(report["measures"]):
        measures.cell(6 + index, 1, item["priority"])
        measures.cell(6 + index, 2, item["measure"])
        measures.cell(6 + index, 3, item["task"])
        measures.cell(6 + index, 4, item["rate"])
        measures.cell(6 + index, 5, item["severity"])
        measures.cell(6 + index, 6, item["reason"])
        measures.cell(6 + index, 7, item["status"])

    for sheet in wb.worksheets:
        _style_header(sheet)

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
