"""Presentation example dataset for the usability analysis.

These 10 rows are the simulated Beispieldatensatz from
Sparlio_Usability_Auswertung / the analysis slides. They are not live surveys.
"""
from __future__ import annotations

from typing import Any, Dict, List

BASELINE_NOTE = (
    "P01–P10 sind der Beispieldatensatz der Präsentation (n = 10, simuliert). "
    "Ab der nächsten Person stehen die abgeschickten Usability-Tests. "
    "Neue Tests aktualisieren Aufgabenerfolg und Fragebogen. "
    "Die Sekunden je Aufgabe gehören nur zum Beispieldatensatz; "
    "die aktuelle Umfrage speichert die Gesamtzeit in Minuten."
)

# 1 = selbstständig erfolgreich. Times are seconds, empty when the task failed.
_TASKS = [
    [1, 1, 1, 1, 1, 1, 1, 1],
    [1, 1, 1, 0, 1, 1, 1, 1],
    [1, 1, 1, 1, 1, 1, 0, 1],
    [1, 1, 1, 1, 1, 1, 1, 0],
    [1, 1, 1, 0, 0, 1, 1, 1],
    [1, 1, 0, 1, 1, 1, 1, 1],
    [1, 1, 1, 0, 1, 1, 0, 1],
    [1, 1, 1, 1, 0, 1, 1, 1],
    [1, 0, 1, 1, 1, 1, 1, 0],
    [1, 1, 1, 0, 1, 0, 1, 1],
]
_SECONDS = [
    [48, 35, 25, 22, 18, 35, 30, 40],
    [55, 42, 29, None, 22, 41, 36, 45],
    [61, 45, 34, 27, 25, 46, None, 52],
    [64, 48, 37, 32, 30, 50, 43, None],
    [70, 53, 42, None, None, 56, 48, 60],
    [72, 60, None, 38, 34, 60, 54, 66],
    [78, 62, 46, None, 39, 65, None, 74],
    [82, 70, 49, 44, None, 72, 60, 83],
    [89, None, 58, 55, 45, 85, 69, None],
    [101, 79, 66, None, 52, None, 80, 95],
]
_SCORES = [
    [5, 4, 4, 4, 4, 4, 5, 4, 4, 4, 3, 3, 5, 5, 5, 4],
    [4, 4, 4, 3, 5, 4, 4, 4, 4, 4, 2, 3, 4, 4, 4, 4],
    [5, 5, 5, 4, 4, 4, 4, 4, 5, 3, 4, 4, 4, 4, 4, 3],
    [4, 4, 3, 3, 4, 3, 4, 3, 4, 4, 3, 2, 4, 3, 3, 3],
    [5, 4, 4, 4, 4, 4, 5, 4, 4, 4, 3, 3, 5, 5, 4, 4],
    [4, 4, 4, 4, 3, 4, 4, 4, 4, 3, 4, 3, 4, 4, 4, 4],
    [4, 5, 3, 3, 4, 4, 4, 3, 4, 4, 2, 3, 4, 4, 5, 4],
    [5, 4, 4, 4, 5, 4, 4, 4, 4, 4, 3, 4, 5, 4, 4, 4],
    [4, 4, 4, 4, 4, 4, 5, 4, 5, 4, 4, 3, 4, 4, 4, 3],
    [4, 4, 5, 4, 4, 5, 4, 4, 4, 4, 3, 3, 4, 5, 4, 4],
]

DEBRIEF = [
    ("Positiver Nutzen", "„Die Einkaufsliste und der Marktvergleich sind für mich praktisch.“", "Aufgabenangemessenheit", "Kernfunktionen beibehalten"),
    ("Fehlerkorrektur", "„Ich habe einen Artikel gelöscht und wusste nicht, wie ich ihn zurückbekomme.“", "Robustheit gegen Benutzungsfehler", "Rückgängig-Funktion sichtbarer machen"),
    ("Orientierung", "„Die Schriftgröße hätte ich lieber direkt in den Einstellungen gefunden.“", "Steuerbarkeit / Individualisierbarkeit", "Schriftgröße leichter zugänglich machen"),
    ("Vertrauen", "„Ich möchte wissen, ob die Preise und Bestände wirklich aktuell sind.“", "Selbstbeschreibungsfähigkeit / Benutzerbindung", "Datenquelle und Aktualität anzeigen"),
]

INSPECTION = [
    ("Aufgabenangemessenheit", "Kernfunktionen sind gebündelt; keine Auffälligkeit angenommen.", 0, "Kein Problem", "Kernabläufe prüfen"),
    ("Selbstbeschreibungsfähigkeit", "Aktualität von Preisen und Beständen nicht eindeutig.", 3, "Erhebliche Beeinträchtigung", "Datenquelle und Zeitstand sichtbar machen"),
    ("Erwartungskonformität", "Symbole oder Bezeichnungen können unterschiedlich wirken.", 2, "Leichte Beeinträchtigung", "Beschriftungen vereinheitlichen"),
    ("Erlernbarkeit", "KI-Zusatzfunktionen benötigen ggf. eine kurze Erklärung.", 2, "Leichte Beeinträchtigung", "Kurze Erläuterung zur KI"),
    ("Steuerbarkeit", "Schriftgrößenanpassung könnte leichter auffindbar sein.", 2, "Leichte Beeinträchtigung", "Einstellungen zentral zugänglich machen"),
    ("Robustheit gegen Benutzungsfehler", "Wiederherstellung gelöschter Artikel ggf. nicht offensichtlich.", 3, "Erhebliche Beeinträchtigung", "Rückgängig-Funktion überprüfen"),
    ("Benutzerbindung", "Unklare Herkunft der Daten kann Vertrauen beeinträchtigen.", 3, "Erhebliche Beeinträchtigung", "Demo-Status und Datenherkunft kennzeichnen"),
]

SEVERITY = [
    (0, "Kein Problem"),
    (1, "Kosmetische Auffälligkeit"),
    (2, "Leichte Beeinträchtigung"),
    (3, "Erhebliche Beeinträchtigung"),
    (4, "Aufgabe nicht sinnvoll abschließbar"),
]

MEASURES = [
    ("P1 · hoch", "Löschvorgang mit Rückgängig-Funktion", "T4", 3, "Wiederherstellung ohne Hilfe ermöglichen."),
    ("P1 · hoch", "Preise und Bestände kennzeichnen", "–", 3, "Datenquelle, Zeitstand und Demo-Status sichtbar machen."),
    ("P2 · mittel", "Schriftgröße leichter zugänglich machen", "T5", 2, "Einstellung schnell auffindbar machen."),
    ("P2 · mittel", "KI-Funktionen verständlich erläutern", "T7", 2, "Zweck und Grenzen klar benennen."),
    ("P3 · niedrig", "Beschriftungen vereinheitlichen", "–", 2, "Gleiche Aktionen erhalten gleiche Bezeichnungen."),
]


def baseline_rows() -> List[Dict[str, Any]]:
    rows = []
    for tasks, seconds, scores in zip(_TASKS, _SECONDS, _SCORES):
        rows.append(
            {
                "created_at": 0.0,
                "kind": "beispiel",
                "tasks": [bool(flag) for flag in tasks],
                "scores": list(scores),
                "minutes": None,
                "seconds": list(seconds),
                "extra_task": False,
            }
        )
    return rows
