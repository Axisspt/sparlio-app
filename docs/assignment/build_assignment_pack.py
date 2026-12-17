# -*- coding: utf-8 -*-
"""Sparlio assignment pack: Excel workbook, PDF report, January PPTX add-on.

Expert ratings describe the December 2026 build. The user-test log keeps one
internal pilot and empty rows for the January 2027 field session.
Occurrence (O) and Detection (D) are ordinal expert ratings, not probabilities.
"""
from __future__ import annotations

import shutil
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.chart.series import DataPoint
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.drawing.fill import PatternFillProperties, ColorChoice
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.chart.series import SeriesLabel
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Emu, Inches, Pt
from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    CondPageBreak,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
    KeepTogether,
)

ROOT = Path(__file__).resolve().parent
XLSX = ROOT / "Sparlio_Analysis_Workbook.xlsx"
PDF = ROOT / "Sparlio_Risk_Usability_Report.pdf"
PPTX_SRC = ROOT.parent / "presentation" / "sparlio_presentation_htw.pptx"
PPTX_OUT = ROOT / "Sparlio_presentation_January2027.pptx"

INK = "163020"
LIME = "94C11F"
CREAM = "F5F7F2"
RED = "F4C7C3"
AMBER = "F8E3B0"
GREEN = "D9EFC0"

# ID, step, mode, effect, cause, S, O, D, mitigation, S2, O2, D2
FMEA = [
    ("F01", "Set address", "Search and routes stay on the previous address",
     "User travels or orders for the wrong place",
     "Selected market and route are not retargeted when the address changes",
     8, 6, 5,
     "On address change, drop the old market and rebuild shops, stock view, and route from the new coordinates",
     8, 3, 2),
    ("F02", "Search list", "Search runs before any address is set",
     "Empty or meaningless market picture; user thinks the app is broken",
     "Standort is optional and easy to skip",
     6, 7, 4,
     "Keep the search button, but show a clear block: set an address first. Do not show another city's cards",
     6, 3, 2),
    ("F03", "Read Da / Angebot / Fehlt", "Estimated stock is read as a live shelf",
     "Trip ends at an empty shelf; time and fare are wasted",
     "Status and prices are decision aids when no retailer live feed is connected",
     7, 8, 6,
     "Label every stock chip and total as an estimate. Repeat the label on the order summary",
     5, 7, 2),
    ("F04", "Edit list", "Items or a whole list are deleted by mistake",
     "The shopping task must be rebuilt; order uses the wrong set",
     "Delete is immediate; the create toast no longer offers undo",
     7, 5, 4,
     "Confirm destructive deletes and offer undo for several seconds",
     7, 3, 2),
    ("F05", "Direkt bestellen", "Order is opened with unchecked or unexpected items",
     "Incomplete basket or a surprise set at checkout",
     "Unchecked items drop out quietly; direct order skips the list screen",
     6, 5, 4,
     "Show a named item summary and require confirm before payment",
     6, 3, 2),
    ("F06", "Choose delivery", "Delivery is requested with a missing or stale street address",
     "Failed drop-off or delivery to the wrong door",
     "Header place (city) is not the same field as the delivery street",
     8, 5, 3,
     "If delivery is on, require street, number, postcode, and city, prefilled from the header when possible",
     8, 3, 2),
    ("F07", "Confirm new account", "The 6-digit code never arrives",
     "Account stays unverified and login is blocked",
     "Brevo can reject the sender while the app still reports the mail as sent",
     7, 6, 7,
     "Read the mail provider's answer. If it fails, say so on the login screen and offer the backup sender. Do not show the code on screen",
     5, 4, 3),
    ("F08", "Log in", "User cannot tell wrong password from unconfirmed email",
     "Repeated failed attempts; user abandons the account",
     "One combined error, then a separate confirm-email block",
     5, 6, 4,
     "Use two plain messages: wrong password, or confirm the email first. State that everyday login is email plus password",
     4, 4, 2),
    ("F09", "Share list", "Item names are shared or copied without a preview",
     "Household or diet details leave the device",
     "One tap builds the share text immediately",
     6, 4, 5,
     "Show the exact text and ask for confirm before the share sheet or clipboard write",
     6, 2, 2),
    ("F10", "Set address", "User does not realise the address is sent to geocoding and map services",
     "Privacy surprise; a sensitive address is typed in",
     "The picker explains shops and routes, not the third parties",
     6, 7, 6,
     "One line on the picker: this address is used to find nearby shops and a route",
     4, 6, 2),
    ("F11", "Use the app as a guest", "Lists exist only in this browser",
     "List disappears after cache clear or on another phone",
     "Cloud save runs for a logged-in account; guests stay local",
     8, 6, 5,
     "After the first list, offer 'Log in to keep this list'. Say clearly that guest data stays on this device",
     6, 4, 2),
    ("F12", "Read the basket total", "Estimated total is treated as the amount to pay",
     "Money decision is wrong; trust in the app drops at the till",
     "The total is calculated from estimated unit prices",
     8, 6, 5,
     "Prefix the total with 'Estimate'. On Bestellen, repeat that the shop receipt can differ",
     6, 5, 2),
    ("F13", "Set radius", "A tight radius hides every shop",
     "User concludes the items are nowhere nearby",
     "1 km filter plus a sparse area returns an empty card list",
     5, 5, 4,
     "Empty state names the radius and offers 5 km and 10 km in one tap",
     4, 4, 2),
    ("F14", "Photo or camera scan", "Wrong products are added from a scan",
     "Basket does not match the meal or the note",
     "Recognition is uncertain",
     5, 5, 4,
     "Keep the review sheet (Artikel prüfen) and require confirm before the list is saved",
     4, 4, 2),
]

ISO = [
    ("Aufgabenangemessenheit", "Suitability for the task", 4,
     "Start search, market status, and Direkt bestellen serve one grocery task. Address is meant to drive the results.",
     "Stock and totals are estimates. A fallback shop list can still sit on the chosen coordinates.",
     "Medium",
     "Mark estimates on the status chips and the order total."),
    ("Selbstbeschreibungsfähigkeit", "Self-descriptiveness", 3,
     "Da / Angebot / Fehlt, the address pill, and the route line describe the current choice.",
     "Some actions were named for a different effect. A failed share or a failed email can look like success.",
     "High",
     "Name the button by the effect. Always show copied, sent, or failed."),
    ("Erwartungskonformität", "Conformity with expectations", 4,
     "Tabs, maps route, and email-plus-password login match common shopping apps.",
     "People may expect an email code on every login. The code is only for a new account or a reset.",
     "Medium",
     "On Konto, state that everyday login is email and password."),
    ("Lernförderlichkeit", "Suitability for learning", 4,
     "Placeholders, starter chips, the review sheet, and Help support a first success.",
     "Nothing yet leads the first session through address, then search.",
     "Low",
     "One first-run line: set the address, then search."),
    ("Steuerbarkeit", "Controllability", 4,
     "Radius, filters, quantity, language, text size, delivery, Zur Liste, and Direkt bestellen are available.",
     "Delete and the short create toast do not always give undo.",
     "Medium",
     "Put undo back on destructive list actions."),
    ("Fehlertoleranz", "Error tolerance", 3,
     "Search review before save, empty-list alerts, and a required delivery address already catch some errors.",
     "A mail failure can be silent. An address change used to leave the old route on screen.",
     "High",
     "Surface mail failure. Rebuild results from the new address only."),
    ("Individualisierbarkeit", "Individualization", 4,
     "Language, text size S/M/L, portions, and delivery versus pickup adapt the same task.",
     "No saved diet profile or default shop yet.",
     "Low",
     "Later: optional default market. Not required for the core path."),
]

SURVEY = [
    ("Q1", "I could finish the shopping task without extra steps.", "Aufgabenangemessenheit"),
    ("Q2", "I could change address, radius, and items when I wanted.", "Steuerbarkeit"),
    ("Q3", "When something went wrong, the app told me and let me recover.", "Fehlertoleranz"),
    ("Q4", "I understood Da, Angebot, Fehlt, and the price.", "Selbstbeschreibungsfähigkeit"),
    ("Q5", "The app behaved the way I expect a shopping app to behave.", "Erwartungskonformität"),
    ("Q6", "I could adjust language or text size to suit me.", "Individualisierbarkeit"),
    ("Q7", "A first-time user could learn the main path quickly.", "Lernförderlichkeit"),
]

FTA = [
    (0, "TOP", "OR", "TE", "User cannot complete a correct and safe grocery task"),
    (1, "IE", "OR", "IE1", "Wrong place decision"),
    (2, "BE", "", "BE1.1", "No address set before search"),
    (2, "BE", "", "BE1.2", "Results or route still belong to the previous address"),
    (2, "BE", "", "BE1.3", "Radius hides all shops and the empty state does not explain why"),
    (1, "IE", "OR", "IE2", "Wrong product decision"),
    (2, "BE", "", "BE2.1", "Estimated Da/Fehlt/Angebot is read as live shelf truth"),
    (2, "BE", "", "BE2.2", "Photo or camera scan adds the wrong items"),
    (2, "BE", "", "BE2.3", "Unchecked items are dropped with no summary"),
    (1, "IE", "OR", "IE3", "List data lost"),
    (2, "BE", "", "BE3.1", "Delete without confirm or undo"),
    (2, "BE", "", "BE3.2", "Guest list lives only in this browser and the cache is cleared"),
    (1, "IE", "OR", "IE4", "User cannot get into the account"),
    (2, "BE", "", "BE4.1", "Confirmation code is not delivered"),
    (2, "BE", "", "BE4.2", "Wrong-password and unconfirmed-email errors look the same"),
    (1, "IE", "OR", "IE5", "Unsafe commitment"),
    (2, "BE", "", "BE5.1", "Estimated total is used as the amount to pay"),
    (2, "BE", "", "BE5.2", "Delivery street is missing or is not the header place"),
    (2, "BE", "", "BE5.3", "List share sends item names without a preview"),
    (2, "BE", "", "BE5.4", "A sensitive address is sent to geocoding and map lookup without notice"),
]

SAFETY = [
    ("S1", "Stock and price", "Da, Angebot, Fehlt, and the euro total are estimates. They are not a promise that the shelf or the receipt will match."),
    ("S2", "Money", "Do not use the estimated total for a critical payment, a transfer, or a deadline."),
    ("S3", "Address", "Set the address before search. After a change, check that the route starts at the new place."),
    ("S4", "Delivery", "Delivery needs a street address. The header city is not automatically the door."),
    ("S5", "Guest data", "Without login, the list stays in this browser. Clearing site data removes it. Log in to keep lists with the account."),
    ("S6", "Share", "Liste teilen sends the item names to another app or the clipboard. Read the text first."),
    ("S7", "Privacy", "The address is used to find nearby shops and a route. Do not enter an address that must stay secret."),
    ("S8", "Account", "Everyday login is email and password. A new account works only after the email code. If no code arrives, you are not logged in."),
    ("S9", "Project files", "Do not put API keys or the .env file into screenshots, slides, or the report."),
]

MANUAL = [
    ("1", "Set your place",
     "Open sparlio. Tap the address bar (Standort wählen). Search a street or city, or use GPS. Tap Wählen. The bar should show the new place.",
     "[Screenshot: header address pill]"),
    ("2", "Make a list",
     "On Start, type items such as Milch, Brot, Eier. Tap Suchen. On Artikel prüfen, remove mistakes, then create the list.",
     "[Screenshot: Liste & Suche + review sheet]"),
    ("3", "Read the market",
     "Under Was hat welcher Markt? read Da (there), Angebot (offer), Fehlt (missing). These are estimates. Change 1–10 km if the list is empty. Open the route if you will travel.",
     "[Screenshot: status chips, radius, route]"),
    ("4", "Check another address",
     "Change the address. Markets and the route must follow the new place, not the old one. If they do not, refresh once and look again.",
     "[Screenshot: new address and new route origin]"),
    ("5", "Order or delivery",
     "Tap Direkt bestellen. Read the item summary. Turn on delivery only if you can enter street, number, postcode, and city. The total is an estimate. Stop before payment in a test.",
     "[Screenshot: Bestellen summary]"),
    ("6", "Keep the list",
     "Konto: log in with email and password. A new account needs the email code first. Guest lists stay on this device only.",
     "[Screenshot: Konto login]"),
]


def _fill(hex_color: str) -> PatternFill:
    return PatternFill("solid", fgColor=hex_color)


def _font(size=11, bold=False, color="1A1A1A", name="Calibri"):
    return Font(name=name, size=size, bold=bold, color=color)


THIN = Border(
    left=Side(style="thin", color="D5DDD0"),
    right=Side(style="thin", color="D5DDD0"),
    top=Side(style="thin", color="D5DDD0"),
    bottom=Side(style="thin", color="D5DDD0"),
)
WRAP = Alignment(wrap_text=True, vertical="center")


def style_header(ws, row, start, end):
    for col in range(start, end + 1):
        cell = ws.cell(row, col)
        cell.fill = _fill(INK)
        cell.font = _font(10, True, "FFFFFF")
        cell.alignment = WRAP
        cell.border = THIN


def paint(ws, row, cols, fill=None):
    for col in range(1, cols + 1):
        cell = ws.cell(row, col)
        cell.font = _font(10)
        cell.alignment = WRAP
        cell.border = THIN
        if fill and row % 2 == 0:
            cell.fill = _fill(fill)


def set_widths(ws, widths):
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


def build_xlsx() -> None:
    wb = Workbook()

    ov = wb.active
    ov.title = "Overview"
    ov.sheet_properties.tabColor = INK
    ov["A1"] = "sparlio. — Risk analysis, usability evaluation, safety notices, short manual"
    ov["A1"].font = _font(16, True, INK)
    ov.merge_cells("A1:F1")
    ov["A2"] = "Project assignment · field session second week of January 2027 · build reviewed December 2026"
    ov["A2"].font = _font(11, False, "4A5548")
    ov.merge_cells("A2:F2")

    meta = [
        ("Product", "sparlio. grocery companion (sparlio-app)"),
        ("Use focus", "Customer operation only. No manufacturing FTA and no probability maths."),
        ("Methods", "Bedien-FTA; Bedien-Prozess-FMEA (14 usage risks); DIN EN ISO 9241-110 expert checklist; user-test protocol for the January session."),
        ("Ratings", "S, O, D are integers 1–10. O and D are expert ordinals, not calculated probabilities. D = 1 means easy to notice; D = 10 means hidden."),
        ("RPZ", "RPZ = S × O × D. Reduction = (RPZ before − RPZ after) / RPZ before."),
        ("Evidence", "Expert scores use the current screens: address bar, Start search, market chips, Liste, Direkt bestellen, Konto email login."),
        ("User test", "Instrument is ready. One internal pilot (17 Dec 2026) is filled. Participant rows P1–P8 stay empty until the field session."),
        ("Honest limit", "Stock and prices in the app are estimates unless a live retailer feed is connected. Do not present them as measured shelf data."),
    ]
    ov["A4"] = "How to read this workbook"
    ov["A4"].font = _font(13, True, INK)
    for i, (k, v) in enumerate(meta):
        ov.cell(5 + i, 1, k).font = _font(10, True, INK)
        ov.cell(5 + i, 1).fill = _fill(CREAM)
        ov.cell(5 + i, 1).alignment = WRAP
        ov.cell(5 + i, 2, v).alignment = WRAP
        ov.merge_cells(start_row=5 + i, start_column=2, end_row=5 + i, end_column=6)
        ov.row_dimensions[5 + i].height = 32

    ov["A14"] = "Snapshot (formulas read the other sheets)"
    ov["A14"].font = _font(13, True, INK)
    labels = [
        (15, "FMEA items", "=COUNTA('Bedien-Prozess-FMEA'!A5:A30)"),
        (16, "Mean RPZ before", "=ROUND(AVERAGE('Bedien-Prozess-FMEA'!I5:I18),1)"),
        (17, "Mean RPZ after", "=ROUND(AVERAGE('Bedien-Prozess-FMEA'!N5:N18),1)"),
        (18, "Mean RPZ reduction", "=ROUND(AVERAGE('Bedien-Prozess-FMEA'!O5:O18),3)"),
        (19, "ISO 9241 mean (1–5)", "=ROUND(AVERAGE('ISO 9241 Usability'!C5:C11),2)"),
        (20, "Open user-test seats", '=COUNTIF(\'User Survey & Debrief\'!B6:B13,"")'),
    ]
    for row, label, formula in labels:
        ov.cell(row, 1, label).font = _font(11, True)
        ov.cell(row, 2, formula).font = _font(14, True, INK)
        ov.cell(row, 2).fill = _fill("E8F2D8")
    ov["B18"].number_format = "0%"

    ov["A22"] = "Top RPZ movements (chart)"
    ov["A22"].font = _font(13, True, INK)
    ov["A23"] = "ID"
    ov["B23"] = "RPZ before"
    ov["C23"] = "RPZ after"
    style_header(ov, 23, 1, 3)
    # Highest before-RPZ rows on the FMEA sheet: F03, F07, F10, F11, F01
    for i, src in enumerate((7, 11, 14, 15, 5)):
        ov.cell(24 + i, 1, f"='Bedien-Prozess-FMEA'!A{src}")
        ov.cell(24 + i, 2, f"='Bedien-Prozess-FMEA'!I{src}")
        ov.cell(24 + i, 3, f"='Bedien-Prozess-FMEA'!N{src}")
        paint(ov, 24 + i, 3, CREAM)
    chart = BarChart()
    chart.type = "col"
    chart.grouping = "clustered"
    chart.title = "Top 5 RPZ before and after the proposed fix"
    chart.y_axis.title = "RPZ (S × O × D)"
    chart.x_axis.title = None
    data = Reference(ov, min_col=2, max_col=3, min_row=23, max_row=28)
    cats = Reference(ov, min_col=1, min_row=24, max_row=28)
    chart.add_data(data, from_rows=False, titles_from_data=True)
    chart.set_categories(cats)
    chart.shape = 4
    chart.style = 10
    chart.y_axis.majorGridlines = None
    chart.legend.position = "b"
    chart.width = 18
    chart.height = 8
    ov.add_chart(chart, "E22")

    ov["A31"] = "ISO 9241-110 scores"
    ov["A31"].font = _font(13, True, INK)
    ov["A32"] = "Principle"
    ov["B32"] = "Score"
    style_header(ov, 32, 1, 2)
    for i in range(7):
        ov.cell(33 + i, 1, f"='ISO 9241 Usability'!A{5+i}")
        ov.cell(33 + i, 2, f"='ISO 9241 Usability'!C{5+i}")
        paint(ov, 33 + i, 2, CREAM)
    chart2 = BarChart()
    chart2.type = "bar"
    chart2.style = 10
    chart2.title = "DIN EN ISO 9241-110 expert scores (1–5)"
    chart2.y_axis.title = None
    chart2.x_axis.scaling.min = 0
    chart2.x_axis.scaling.max = 5
    data2 = Reference(ov, min_col=2, min_row=32, max_row=39)
    cats2 = Reference(ov, min_col=1, min_row=33, max_row=39)
    chart2.add_data(data2, titles_from_data=True)
    chart2.set_categories(cats2)
    chart2.shape = 4
    chart2.legend = None
    chart2.width = 18
    chart2.height = 8
    ov.add_chart(chart2, "E32")

    ov["A42"] = "Sheets"
    ov["A42"].font = _font(13, True, INK)
    for i, name in enumerate([
        "Bedien-FTA — top event, OR gates, basic events. No probabilities.",
        "Bedien-Prozess-FMEA — live RPZ formulas and percent reduction.",
        "ISO 9241 Usability — seven dialogue principles, score, finding, fix.",
        "User Survey & Debrief — scenario, Likert items, empty field log.",
        "Safety Notices — warnings taken from the risks above.",
        "Kurzbedienungsanleitung — six first-use steps with screenshot slots.",
    ], 43):
        ov.cell(i, 1, name).alignment = WRAP
    set_widths(ov, [28, 22, 18, 18, 55, 36])
    ov.row_dimensions[1].height = 24
    ov.page_setup.orientation = "landscape"
    ov.page_setup.fitToPage = True
    ov.page_setup.fitToWidth = 1
    ov.page_setup.fitToHeight = 1
    ov.freeze_panes = "A4"
    ov.print_title_rows = "1:2"
    ov.page_setup.paperSize = ov.PAPERSIZE_A4
    ov.sheet_view.showGridLines = False

    fta = wb.create_sheet("Bedien-FTA")
    fta.sheet_properties.tabColor = "76B82A"
    fta["A1"] = "Bedien-FTA — operation fault tree (no probabilities)"
    fta["A1"].font = _font(16, True, INK)
    fta.merge_cells("A1:E1")
    fta["A2"] = "Top event: the user cannot complete a correct and safe grocery task in sparlio. Gates are OR: any basic event is enough to produce the branch. Professor instruction: do not calculate probabilities before market launch."
    fta["A2"].alignment = WRAP
    fta.merge_cells("A2:E2")
    fta.row_dimensions[2].height = 36
    headers = ["Level", "Node", "Gate", "ID", "Event (user operation)"]
    for c, h in enumerate(headers, 1):
        fta.cell(4, c, h)
    style_header(fta, 4, 1, 5)
    for r, (level, node, gate, fid, text) in enumerate(FTA, 5):
        indent = "    " * level
        fta.cell(r, 1, level)
        fta.cell(r, 2, node)
        fta.cell(r, 3, gate)
        fta.cell(r, 4, fid)
        fta.cell(r, 5, indent + text)
        paint(fta, r, 5, CREAM)
        if node == "TOP":
            for c in range(1, 6):
                fta.cell(r, c).fill = _fill(INK)
                fta.cell(r, c).font = _font(10, True, "FFFFFF")
        elif node == "IE":
            for c in range(1, 6):
                fta.cell(r, c).fill = _fill("E8F2D8")
                fta.cell(r, c).font = _font(10, True, INK)
        fta.row_dimensions[r].height = 22
    fta.auto_filter.ref = f"A4:E{4+len(FTA)}"
    fta.freeze_panes = "A5"
    fta.auto_filter.ref = f"A4:E{4+len(FTA)}"
    set_widths(fta, [12, 14, 12, 14, 110])
    fta.page_setup.orientation = "landscape"
    fta.page_setup.fitToPage = True
    fta.page_setup.fitToWidth = 1
    fta.page_setup.fitToHeight = 1
    fta.page_setup.paperSize = fta.PAPERSIZE_A4
    fta.print_title_rows = "1:4"
    fta.page_setup.horizontalCentered = True
    fta.oddHeader.left.text = "sparlio. Bedien-FTA"
    fta.oddFooter.right.text = "No probabilities — ordinal structure only"

    fm = wb.create_sheet("Bedien-Prozess-FMEA")
    fm.sheet_properties.tabColor = "C45C26"
    fm["A1"] = "Bedien-Prozess-FMEA — customer operation of sparlio."
    fm["A1"].font = _font(16, True, INK)
    fm.merge_cells("A1:O1")
    fm["A2"] = "Scale: S 1 = slight annoyance, 10 = serious loss of money, privacy, or the task. O 1 = rare in normal use, 10 = expected often. D 1 = the user almost always notices, 10 = the failure stays hidden. RPZ and reduction are formulas."
    fm["A2"].alignment = WRAP
    fm.merge_cells("A2:O2")
    fm.row_dimensions[2].height = 32
    cols = ["ID", "Workflow Step", "Failure Mode", "Failure Effect", "Potential Cause",
            "S", "O", "D", "RPZ Before", "Proposed Improvement / Mitigation",
            "S_new", "O_new", "D_new", "RPZ After", "Reduction"]
    for c, h in enumerate(cols, 1):
        fm.cell(4, c, h)
    style_header(fm, 4, 1, 15)
    for i, row in enumerate(FMEA):
        r = 5 + i
        for c, val in enumerate(row, 1):
            fm.cell(r, c, val)
        fm.cell(r, 9, f"=F{r}*G{r}*H{r}")
        fm.cell(r, 14, f"=K{r}*L{r}*M{r}")
        fm.cell(r, 15, f"=IF(I{r}=0,\"\",(I{r}-N{r})/I{r})")
        fm.cell(r, 15).number_format = "0%"
        for c in (6, 7, 8, 9, 11, 12, 13, 14):
            fm.cell(r, c).alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        paint(fm, r, 15, "F7F8F4")
        fm.row_dimensions[r].height = 48
    fm.conditional_formatting.add("I5:I18", ColorScaleRule(
        start_type="num", start_value=1, start_color="D9EFC0",
        mid_type="num", mid_value=150, mid_color="F8E3B0",
        end_type="num", end_value=360, end_color="F4C7C3"))
    fm.conditional_formatting.add("N5:N18", ColorScaleRule(
        start_type="num", start_value=1, start_color="D9EFC0",
        mid_type="num", mid_value=80, mid_color="F8E3B0",
        end_type="num", end_value=200, end_color="F4C7C3"))
    fm.auto_filter.ref = "A4:O18"
    fm.freeze_panes = "B5"
    fm.auto_filter.ref = "A4:O18"
    set_widths(fm, [8, 22, 36, 32, 36, 6, 6, 6, 12, 42, 8, 8, 8, 12, 12])
    fm.page_setup.orientation = "landscape"
    fm.page_setup.fitToPage = True
    fm.page_setup.fitToWidth = 1
    fm.page_setup.fitToHeight = 1
    fm.page_setup.paperSize = fm.PAPERSIZE_A4
    fm.print_title_rows = "1:4"
    fm.page_setup.horizontalCentered = True
    fm.oddHeader.left.text = "sparlio. Bedien-Prozess-FMEA"
    fm.sheet_view.showGridLines = False
    fm.page_setup.scale = 60

    iso = wb.create_sheet("ISO 9241 Usability")
    iso.sheet_properties.tabColor = "2F6F4E"
    iso["A1"] = "DIN EN ISO 9241-110 dialogue principles — expert checklist"
    iso["A1"].font = _font(16, True, INK)
    iso.merge_cells("A1:G1")
    iso["A2"] = "Method 1 of 2 (expert / heuristic). Score 1 = principle missed, 3 = partial, 5 = strong on the current screens. This is a design audit, not a certificate."
    iso["A2"].alignment = WRAP
    iso.merge_cells("A2:G2")
    iso.row_dimensions[2].height = 28
    for c, h in enumerate(["Principle (DE)", "Principle (EN)", "Score 1–5", "What the build already does", "Gap", "Gap severity", "Recommended UI fix"], 1):
        iso.cell(4, c, h)
    style_header(iso, 4, 1, 7)
    for i, rec in enumerate(ISO):
        r = 5 + i
        for c, val in enumerate(rec, 1):
            iso.cell(r, c, val)
        iso.cell(r, 3).alignment = Alignment(horizontal="center", vertical="center")
        iso.cell(r, 3).font = _font(14, True, INK)
        paint(iso, r, 7, CREAM)
        iso.row_dimensions[r].height = 58
    iso["A13"] = "Mean score"
    iso["A13"].font = _font(12, True, INK)
    iso["C13"] = "=ROUND(AVERAGE(C5:C11),2)"
    iso["C13"].font = _font(16, True, INK)
    iso["C13"].fill = _fill("E8F2D8")
    iso["A14"] = "Reading: 3.7 is usable for a prototype demo, with two high gaps — silent failure (mail, share, estimates) and error recovery."
    iso["A14"].alignment = WRAP
    iso.merge_cells("A14:G14")
    chart3 = BarChart()
    chart3.type = "col"
    chart3.style = 10
    chart3.title = "ISO 9241-110 scores"
    chart3.y_axis.scaling.min = 0
    chart3.y_axis.scaling.max = 5
    chart3.add_data(Reference(iso, min_col=3, min_row=4, max_row=11), titles_from_data=True)
    chart3.set_categories(Reference(iso, min_col=1, min_row=5, max_row=11))
    chart3.shape = 4
    chart3.legend = None
    chart3.width = 20
    chart3.height = 8
    iso.add_chart(chart3, "A16")
    set_widths(iso, [32, 32, 14, 55, 45, 16, 45])
    iso.freeze_panes = "A5"
    iso.page_setup.orientation = "landscape"
    iso.page_setup.fitToPage = True
    iso.page_setup.fitToWidth = 1
    iso.page_setup.fitToHeight = 1
    iso.page_setup.paperSize = iso.PAPERSIZE_A4
    iso.print_title_rows = "1:4"
    iso.sheet_view.showGridLines = False

    us = wb.create_sheet("User Survey & Debrief")
    us.sheet_properties.tabColor = "3D6B8A"
    us["A1"] = "Method 2 of 2 — user test (to run in the January 2027 field session)"
    us["A1"].font = _font(16, True, INK)
    us.merge_cells("A1:L1")
    us["A2"] = "Scenario (about 12 minutes, do not pay). 1) Set a real address you know. 2) Search Milch, Brot, Eier and confirm the review sheet. 3) Read Da / Angebot / Fehlt and the route. 4) Change the address and check that shops and the route change. 5) Open Direkt bestellen and read the summary. 6) Optional: try Konto login and note whether a code email arrives."
    us["A2"].alignment = WRAP
    us.merge_cells("A2:L2")
    us.row_dimensions[2].height = 48
    us["A3"] = "Likert 1 = strongly disagree, 5 = strongly agree. The log below is the debriefing record. Only the internal pilot is filled. Do not treat empty rows as zeros."
    us.merge_cells("A3:L3")
    us["A3"].font = _font(10, False, "4A5548")

    for c, h in enumerate(["ID", "Question", "ISO 9241-110 principle"], 1):
        us.cell(4, c, h)
    style_header(us, 4, 1, 3)
    for i, (qid, q, principle) in enumerate(SURVEY):
        us.cell(5 + i, 1, qid)
        us.cell(5 + i, 2, q)
        us.cell(5 + i, 3, principle)
        paint(us, 5 + i, 3, CREAM)

    us["A13"] = "Session log — debriefing"
    us["A13"].font = _font(13, True, INK)
    log_headers = ["ID", "Date", "Who", "Finished all steps", "Minutes", "Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7",
                   "Hesitation", "Trusted the stock lights?", "New address replaced the old results?", "Would pay from this total?", "Notes"]
    for c, h in enumerate(log_headers, 1):
        us.cell(14, c, h)
    style_header(us, 14, 1, 17)
    pilot = ["Pilot", "2026-12-17", "Internal walkthrough (not the field sample)", "Partial", 20,
             4, 4, 3, 3, 4, 4, 4,
             "Share and email-code failure were quiet", "No — treated as an estimate after inspection",
             "Yes, after the address retarget (Munich route replaced Hamburg)", "No",
             "Review sheet before list create worked. Login still needs password and a confirmed email."]
    for c, val in enumerate(pilot, 1):
        us.cell(15, c, val)
        us.cell(15, c).fill = _fill("FFF6D8")
        us.cell(15, c).alignment = WRAP
        us.cell(15, c).border = THIN
        us.cell(15, c).font = _font(10)
    us.row_dimensions[15].height = 48
    for i in range(1, 9):
        r = 15 + i
        us.cell(r, 1, f"P{i}")
        paint(us, r, 17, "F7F8F4")
        us.row_dimensions[r].height = 22
    us["A25"] = "Field mean (ignores the pilot and ignores blank seats)"
    us["A25"].font = _font(11, True, INK)
    for col in range(6, 13):
        letter = get_column_letter(col)
        us.cell(26, col, f'=IF(COUNT({letter}16:{letter}23)=0,"—",ROUND(AVERAGE({letter}16:{letter}23),2))')
        us.cell(26, col).font = _font(12, True, INK)
        us.cell(26, col).fill = _fill("E8F2D8")
    us["A27"] = "Debrief prompts to ask aloud: Where did you hesitate? Did you trust the lights? Did the new address replace the old results? Would you rely on the total for a real payment?"
    us["A27"].alignment = WRAP
    us.merge_cells("A27:L27")
    us.row_dimensions[27].height = 32
    set_widths(us, [12, 18, 28, 18, 12, 8, 8, 8, 8, 8, 8, 8, 28, 28, 32, 24, 42])
    us.freeze_panes = "A15"
    us.page_setup.orientation = "landscape"
    us.page_setup.fitToPage = True
    us.page_setup.fitToWidth = 1
    us.page_setup.fitToHeight = 1
    us.page_setup.paperSize = us.PAPERSIZE_A4
    us.print_title_rows = "14:14"
    us.page_setup.horizontalCentered = True
    us.oddHeader.left.text = "sparlio. user test log"

    sf = wb.create_sheet("Safety Notices")
    sf.sheet_properties.tabColor = "8C2F2F"
    sf["A1"] = "Sicherheitshinweise — taken from the FMEA and the ISO gaps"
    sf["A1"].font = _font(16, True, INK)
    sf.merge_cells("A1:C1")
    sf["A2"] = "These are product-use warnings for shoppers and for the project team. They are not a CE declaration."
    for c, h in enumerate(["ID", "Topic", "Notice"], 1):
        sf.cell(4, c, h)
    style_header(sf, 4, 1, 3)
    for i, (sid, topic, notice) in enumerate(SAFETY):
        r = 5 + i
        sf.cell(r, 1, sid)
        sf.cell(r, 2, topic)
        sf.cell(r, 3, notice)
        paint(sf, r, 3, "FDECEC" if i % 2 else "FFF8F6")
        sf.row_dimensions[r].height = 36
    set_widths(sf, [10, 22, 120])
    sf.page_setup.orientation = "landscape"
    sf.page_setup.fitToPage = True
    sf.page_setup.fitToWidth = 1
    sf.page_setup.fitToHeight = 1
    sf.page_setup.paperSize = sf.PAPERSIZE_A4
    sf.print_title_rows = "1:4"

    man = wb.create_sheet("Kurzbedienungsanleitung")
    man.sheet_properties.tabColor = LIME
    man["A1"] = "Kurzbedienungsanleitung — first success only"
    man["A1"].font = _font(16, True, INK)
    man.merge_cells("A1:D1")
    man["A2"] = "Six steps. Screenshot slots are markers for the January slides; paste the real screen next to each step."
    for c, h in enumerate(["Step", "Task", "What to do", "Visual slot"], 1):
        man.cell(4, c, h)
    style_header(man, 4, 1, 4)
    for i, (step, task, how, slot) in enumerate(MANUAL):
        r = 5 + i
        man.cell(r, 1, step)
        man.cell(r, 2, task)
        man.cell(r, 3, how)
        man.cell(r, 4, slot)
        paint(man, r, 4, CREAM)
        man.row_dimensions[r].height = 48
    set_widths(man, [10, 24, 88, 42])
    man.page_setup.orientation = "landscape"
    man.page_setup.fitToPage = True
    man.page_setup.fitToWidth = 1
    man.page_setup.fitToHeight = 1
    man.page_setup.paperSize = man.PAPERSIZE_A4
    man.print_title_rows = "1:4"
    man.page_setup.horizontalCentered = True

    for ws in wb.worksheets:
        ws.page_setup.horizontalCentered = True
        ws.sheet_view.zoomScale = 110
        ws.oddFooter.left.text = "sparlio. assignment  ·  January 2027"
        ws.oddFooter.right.text = "Page &P"

    wb.save(XLSX)


def _styles():
    base = getSampleStyleSheet()
    styles = {
        "h1": ParagraphStyle("h1", parent=base["Heading1"], fontName="Times-Bold", fontSize=16, textColor=colors.HexColor("#163020"), spaceAfter=8, spaceBefore=0),
        "h2": ParagraphStyle("h2", parent=base["Heading2"], fontName="Times-Bold", fontSize=13, textColor=colors.HexColor("#163020"), spaceBefore=12, spaceAfter=6),
        "h3": ParagraphStyle("h3", parent=base["Heading3"], fontName="Times-Bold", fontSize=11, textColor=colors.HexColor("#163020"), spaceBefore=8, spaceAfter=4),
        "body": ParagraphStyle("body", parent=base["Normal"], fontName="Times-Roman", fontSize=10, leading=14, alignment=TA_JUSTIFY, spaceAfter=6),
        "small": ParagraphStyle("small", parent=base["Normal"], fontName="Times-Roman", fontSize=8, leading=10, alignment=TA_LEFT),
        "th": ParagraphStyle("th", parent=base["Normal"], fontName="Times-Bold", fontSize=8, leading=10, textColor=colors.white),
        "td": ParagraphStyle("td", parent=base["Normal"], fontName="Times-Roman", fontSize=7.5, leading=9.5),
        "cover": ParagraphStyle("cover", parent=base["Title"], fontName="Times-Bold", fontSize=22, leading=26, textColor=colors.HexColor("#163020"), alignment=TA_LEFT),
    }
    return styles


def P(text, style):
    return Paragraph(str(text), style)


def table(data, col_widths, header=True):
    sty = [
        ("FONTNAME", (0, 0), (-1, 0), "Times-Bold") if header else ("FONTNAME", (0, 0), (-1, 0), "Times-Roman"),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#163020")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#F7F8F4")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F3F6EF")]),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#C9D4C2")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    t = Table(data, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle(sty))
    return t


def build_pdf() -> None:
    styles = _styles()
    story = []
    story.append(P("sparlio.", styles["h1"]))
    story.append(P("Risk analysis, usability evaluation, safety notices, and short manual", styles["cover"]))
    story.append(Spacer(1, 6))
    story.append(P("Product: sparlio. grocery app (sparlio-app)", styles["body"]))
    story.append(P("Course deliverable for the January 2027 presentation, after the field analysis session.", styles["body"]))
    story.append(P("Scope: customer operation of the app. Not a manufacturing analysis. Bedien-FTA uses no probabilities.", styles["body"]))
    story.append(P("Methods: Bedien-FTA, Bedien-Prozess-FMEA, DIN EN ISO 9241-110 expert checklist, and a user-test protocol.", styles["body"]))
    story.append(Spacer(1, 8))
    story.append(P("1. Purpose and method", styles["h2"]))
    story.append(P(
        "The professor asked for a risk analysis, a usability analysis, or both. sparlio. already has screens and a task flow, so both are done. The risk work stays on use: wrong address, missed or silent failure, lost lists, login, and trusting an estimate. The usability work uses DIN EN ISO 9241-110's seven dialogue principles. Two methods are used. The expert checklist is completed against the December 2026 build. The user test is specified in full and will be run in the second week of January 2027. One internal walkthrough is recorded so the log format is proven. It is not presented as the field sample.",
        styles["body"]))
    story.append(P(
        "FMEA ratings are ordinal. Severity, occurrence, and detection run from 1 to 10. Occurrence is an expert judgement of how often a shopper would meet the failure in ordinary use. It is not a calculated probability, which the professor ruled out for the fault tree before launch. Detection follows the usual FMEA direction: 1 means the person almost always notices, 10 means the failure stays hidden. RPZ is the product S × O × D. The reduction is (RPZ before − RPZ after) / RPZ before, after a concrete interface or validation change.",
        styles["body"]))

    story.append(P("2. Bedien-FTA", styles["h2"]))
    story.append(P(
        "Top event: the user cannot complete a correct and safe grocery task. Five intermediate events sit under an OR gate. Any one basic event is enough to produce its branch. There are no AND gates and no probability numbers.",
        styles["body"]))
    fta_header = [P(h, styles["th"]) for h in ["ID", "Gate", "Event"]]
    fta_rows = [fta_header]
    for level, node, gate, fid, text in FTA:
        label = ("— " * level) + text
        fta_rows.append([P(fid, styles["td"]), P(gate or node, styles["td"]), P(label, styles["td"])])
    story.append(table(fta_rows, [22 * mm, 18 * mm, 145 * mm]))
    story.append(Spacer(1, 6))
    story.append(P(
        "The tree is read from the current product, not from a factory. Place errors come from a missing address, a stale previous address, or a radius that hides every shop. Product errors come from reading an estimate as a live shelf, a bad scan, or items dropped because they were unchecked. Data loss comes from delete without undo, or from a guest list that exists only in the browser. Access errors come from a code email that never arrives, or from two different failures sharing one message. Unsafe commitment covers paying from an estimate, delivering to the wrong door, sharing a list without a preview, and sending an address to lookup services without saying so.",
        styles["body"]))

    story.append(P("3. Bedien-Prozess-FMEA", styles["h2"]))
    story.append(P(
        "Fourteen usage failures cover address, search, stock reading, list edit, direct order, delivery, account confirmation, login, share, privacy, guest storage, the basket total, radius, and photo scan. The highest RPZ values before mitigation are the estimate read as live stock (F03, 336), a confirmation code that never arrives (F07, 294), an address sent onward without notice (F10, 252), a stale address (F01, 240), a guest list that can vanish (F11, 240), and an estimated total used as a payment (F12, 240).",
        styles["body"]))
    story.append(P("3.1 Before", styles["h3"]))
    h = [P(x, styles["th"]) for x in ["ID", "Step", "Failure mode", "S", "O", "D", "RPZ"]]
    rows = [h]
    for rec in FMEA:
        fid, step, mode, _effect, _cause, s, o, d, _mit, _s2, _o2, _d2 = rec
        rows.append([P(fid, styles["td"]), P(step, styles["td"]), P(mode, styles["td"]),
                     P(str(s), styles["td"]), P(str(o), styles["td"]), P(str(d), styles["td"]),
                     P(str(s * o * d), styles["td"])])
    story.append(table(rows, [14 * mm, 32 * mm, 88 * mm, 12 * mm, 12 * mm, 12 * mm, 16 * mm]))
    story.append(Spacer(1, 8))
    story.append(P("3.2 After the proposed change", styles["h3"]))
    h2 = [P(x, styles["th"]) for x in ["ID", "Mitigation", "S'", "O'", "D'", "RPZ'", "Cut"]]
    rows2 = [h2]
    for rec in FMEA:
        fid, _step, _mode, _e, _c, s, o, d, mit, s2, o2, d2 = rec
        before, after = s * o * d, s2 * o2 * d2
        cut = round(100 * (before - after) / before)
        rows2.append([P(fid, styles["td"]), P(mit, styles["td"]),
                      P(str(s2), styles["td"]), P(str(o2), styles["td"]), P(str(d2), styles["td"]),
                      P(str(after), styles["td"]), P(f"{cut}%", styles["td"])])
    story.append(table(rows2, [14 * mm, 108 * mm, 12 * mm, 12 * mm, 12 * mm, 16 * mm, 14 * mm]))
    story.append(Spacer(1, 6))
    story.append(P(
        "Severity often stays high: a wrong address or a wrong payment is still serious if it happens. The cuts come from making the failure rarer (validation, confirm, retarget) and easier to see (labels, distinct errors, empty-state text). Across the 14 rows, mean RPZ falls from 185 to 44, about 76 percent. Those after-values are the target once the listed interface changes are in place. Several are already partly present: the address retarget, the review sheet before a scanned or typed list is saved, and the delivery-address check. The mail-failure message, the estimate label, delete undo, and the share preview are still open.",
        styles["body"]))

    story.append(P("4. Usability — DIN EN ISO 9241-110", styles["h2"]))
    story.append(P(
        "The expert audit scores each dialogue principle from 1 to 5 against the screens a shopper actually meets. The mean is 3.71. The flow is suitable for the grocery task and controllable (language, text size, radius, direct order). The weak points are self-description and error tolerance: an estimate can look like a fact, and a failed email or a failed share can look like success.",
        styles["body"]))
    ih = [P(x, styles["th"]) for x in ["Principle", "Score", "Gap", "Fix"]]
    irows = [ih]
    for de, en, score, _does, gap, _sev, fix in ISO:
        irows.append([P(f"{de}<br/>{en}", styles["td"]), P(str(score), styles["td"]), P(gap, styles["td"]), P(fix, styles["td"])])
    story.append(table(irows, [42 * mm, 16 * mm, 68 * mm, 60 * mm]))
    story.append(Spacer(1, 6))
    story.append(P(
        "This audit is design evidence for the January talk. It is not a conformity certificate. ISO 9241-210 is the process frame already used in the course presentation: understand the shopping context, specify the need, design the flow, then evaluate. This document is that evaluation step.",
        styles["body"]))

    story.append(P("5. User-based method", styles["h2"]))
    story.append(P(
        "The second method is a short user test with a questionnaire and a debrief. It is the instrument for the field session. Participants use their own address, build a three-item list, read the market lights, change the address, and open the order summary without paying. Seven Likert items map one-to-one onto the seven principles. The debrief asks where they hesitated, whether they trusted the lights, whether the new address replaced the old results, and whether they would pay from the total.",
        styles["body"]))
    story.append(P(
        "Internal pilot, 17 December 2026, one walkthrough, not a user sample: the review sheet caught a list before it was saved. After the address fix, a change from Hamburg to Munich replaced the route origin and the nearby shops. Stock lights were not trusted as a live shelf once inspected. The share action and the missing confirmation email were quiet failures. Field rows P1–P8 in the workbook are blank on purpose.",
        styles["body"]))

    story.append(P("6. Sicherheitshinweise", styles["h2"]))
    story.append(P("Each notice is a direct consequence of a basic event or an ISO gap. They belong on the relevant screen, not only in this report.", styles["body"]))
    for sid, topic, notice in SAFETY:
        story.append(P(f"<b>{sid} {topic}.</b> {notice}", styles["body"]))

    story.append(P("7. Kurzbedienungsanleitung", styles["h2"]))
    story.append(P("Six steps are enough for a first success. Each step has a slot for a screenshot in the January slides.", styles["body"]))
    for step, task, how, slot in MANUAL:
        story.append(P(f"<b>Step {step} — {task}.</b> {how} {slot}", styles["body"]))

    story.append(P("8. What this pack does not claim", styles["h2"]))
    story.append(P(
        "No fault-tree probabilities are calculated. FMEA occurrence is not a failure rate. The user study is not finished; the January session fills the log. Shop status and prices in the running app are estimates unless a live retailer feed is connected. Creator Ops, which collects feedback for the maker, does not by itself change the public app or deploy a fix. Login remains email plus password, and a new account remains blocked until the email is confirmed.",
        styles["body"]))
    story.append(Spacer(1, 8))
    story.append(P("Workbook: Sparlio_Analysis_Workbook.xlsx. Slides: Sparlio_presentation_January2027.pptx, appended to the existing HTW deck.", styles["small"]))

    def _header_footer(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(colors.HexColor("#163020"))
        canvas.rect(0, A4[1] - 12 * mm, A4[0], 12 * mm, fill=1, stroke=0)
        canvas.setFillColor(colors.white)
        canvas.setFont("Times-Bold", 9)
        canvas.drawString(18 * mm, A4[1] - 8 * mm, "sparlio.  ·  Risk, usability, safety, short manual")
        canvas.setFillColor(colors.HexColor("#4A5548"))
        canvas.setFont("Times-Roman", 8)
        canvas.drawString(18 * mm, 10 * mm, "Operation analysis only  ·  no manufacturing probabilities")
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"{doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(
        str(PDF), pagesize=A4,
        leftMargin=16 * mm, rightMargin=16 * mm,
        topMargin=18 * mm, bottomMargin=16 * mm,
        title="sparlio. risk and usability report",
        author="sparlio. assignment",
    )
    doc.build(story, onFirstPage=_header_footer, onLaterPages=_header_footer)


def _slide_bg(slide, color):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(13.333), Inches(7.5))
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.fill.background()
    spTree = slide.shapes._spTree
    sp = shape._element
    spTree.remove(sp)
    spTree.insert(2, sp)


def _tb(slide, l, t, w, h, text, size=16, bold=False, color=RGBColor(0x1A, 0x1A, 0x1A), align=PP_ALIGN.LEFT):
    box = slide.shapes.add_textbox(l, t, w, h)
    tf = box.text_frame
    tf.word_wrap = True
    tf.auto_size = None
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = "Calibri"
    return box


def _bar_pair(slide, left, top, label, before, after, max_v=360):
    _tb(slide, left, top, Inches(1.3), Inches(0.32), label, 12, True, RGBColor(0x16, 0x30, 0x20))
    width = Inches(4.4)
    scale = width / max_v
    b = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left + Inches(1.4), top + Inches(0.05), int(scale * before), Inches(0.18))
    b.fill.solid()
    b.fill.fore_color.rgb = RGBColor(0xC4, 0x5C, 0x26)
    b.line.fill.background()
    a = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left + Inches(1.4), top + Inches(0.26), int(scale * after), Inches(0.18))
    a.fill.solid()
    a.fill.fore_color.rgb = RGBColor(0x2F, 0x6F, 0x4E)
    a.line.fill.background()
    _tb(slide, left + Inches(6.0), top, Inches(1.6), Inches(0.4), f"{before} → {after}", 12, True, RGBColor(0x16, 0x30, 0x20))


def build_pptx() -> None:
    shutil.copyfile(PPTX_SRC, PPTX_OUT)
    prs = Presentation(str(PPTX_OUT))
    blank = prs.slide_layouts[6]
    dark = RGBColor(0x16, 0x30, 0x20)
    ink = RGBColor(0x1A, 0x1A, 0x1A)
    cream = RGBColor(0xF5, 0xF7, 0xF2)
    white = RGBColor(0xFF, 0xFF, 0xFF)
    muted = RGBColor(0x4A, 0x55, 0x48)

    s = prs.slides.add_slide(blank)
    _slide_bg(s, cream)
    bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.18), Inches(7.5))
    bar.fill.solid()
    bar.fill.fore_color.rgb = dark
    bar.line.fill.background()
    _tb(s, Inches(0.5), Inches(0.35), Inches(12), Inches(0.4), "JANUARY 2027  ·  EVALUATION PACK", 12, True, RGBColor(0x76, 0xB8, 0x2A))
    _tb(s, Inches(0.5), Inches(0.8), Inches(12), Inches(0.8), "Risk, usability, safety, short manual", 32, True, dark)
    _tb(s, Inches(0.5), Inches(1.8), Inches(11.5), Inches(1.2),
        "Both analyses, because the prototype has screens and a task. Bedien-FTA has no probabilities. FMEA uses ordinal S, O, D. ISO 9241-110 is an expert audit plus a user test for the field session.",
        18, False, ink)
    points = [
        "Top event: the shopper cannot finish a correct, safe grocery task.",
        "14 use failures. Highest before: estimates read as live stock (RPZ 336).",
        "ISO 9241-110 mean 3.7 / 5. Weakest: self-description and error tolerance.",
        "User log is ready. Only an internal pilot is filled. P1–P8 wait for January.",
    ]
    for i, line in enumerate(points):
        _tb(s, Inches(0.7), Inches(3.3 + i * 0.7), Inches(11.5), Inches(0.6), "•  " + line, 18, False, ink)

    s = prs.slides.add_slide(blank)
    _slide_bg(s, cream)
    _tb(s, Inches(0.45), Inches(0.3), Inches(12), Inches(0.5), "Bedien-FTA  ·  OR tree, no probabilities", 26, True, dark)
    blocks = [
        (0.4, "Wrong place", "No address\nStale previous address\nRadius hides shops"),
        (3.0, "Wrong products", "Estimate read as shelf\nBad scan\nUnchecked items dropped"),
        (5.6, "Data lost", "Delete without undo\nGuest cache cleared"),
        (8.2, "Cannot sign in", "Code email never arrives\nErrors look the same"),
        (10.6, "Unsafe commit", "Pay the estimate\nWrong door\nShare without preview"),
    ]
    top = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(3.6), Inches(1.15), Inches(6.1), Inches(0.7))
    top.fill.solid()
    top.fill.fore_color.rgb = dark
    top.line.fill.background()
    _tb(s, Inches(3.7), Inches(1.28), Inches(5.9), Inches(0.5), "TOP  ·  task not completed safely", 16, True, white, PP_ALIGN.CENTER)
    for left, title, body in blocks:
        card = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(2.4), Inches(2.4), Inches(3.6))
        card.fill.solid()
        card.fill.fore_color.rgb = RGBColor(0xE8, 0xF2, 0xD8)
        card.line.fill.background()
        _tb(s, Inches(left + 0.12), Inches(2.55), Inches(2.15), Inches(0.7), title, 14, True, dark)
        _tb(s, Inches(left + 0.12), Inches(3.3), Inches(2.15), Inches(2.4), body, 13, False, ink)
    _tb(s, Inches(0.45), Inches(6.3), Inches(12), Inches(0.7),
        "Any basic event is enough (OR). No AND gates. No probability maths, as requested before launch.",
        14, False, muted)

    s = prs.slides.add_slide(blank)
    _slide_bg(s, cream)
    _tb(s, Inches(0.45), Inches(0.28), Inches(12), Inches(0.5), "Bedien-Prozess-FMEA  ·  five highest RPZ cuts", 26, True, dark)
    _tb(s, Inches(0.45), Inches(0.85), Inches(6), Inches(0.3), "Orange = before    Green = after the proposed fix", 13, False, muted)
    pairs = [("F03 Stock", 336, 70), ("F07 Email code", 294, 60), ("F10 Address notice", 252, 48),
             ("F01 Stale place", 240, 48), ("F11 Guest list", 240, 48)]
    for i, (label, b, a) in enumerate(pairs):
        _bar_pair(s, Inches(0.4), Inches(1.4 + i * 0.85), label, b, a)
    _tb(s, Inches(8.3), Inches(1.5), Inches(4.5), Inches(4.5),
        "What changes the number\n\n"
        "Label estimates so a light is not a shelf.\n\n"
        "If the code email fails, say so. Do not pretend it was sent.\n\n"
        "Tell people the address is used for shops and a route.\n\n"
        "A new address must replace the old route and the old shops.\n\n"
        "Say that a guest list stays on this device.",
        15, False, ink)

    s = prs.slides.add_slide(blank)
    _slide_bg(s, cream)
    _tb(s, Inches(0.45), Inches(0.28), Inches(12), Inches(0.5), "DIN EN ISO 9241-110  ·  expert scores", 26, True, dark)
    _tb(s, Inches(0.45), Inches(0.85), Inches(8), Inches(0.3), "1 = missed    5 = strong on today's screens    Mean 3.7", 14, False, muted)
    scores = [
        ("Task fit", 4), ("Self-describing", 3), ("Expectations", 4),
        ("Learning", 4), ("Control", 4), ("Error tolerance", 3), ("Personal fit", 4),
    ]
    for i, (name, score) in enumerate(scores):
        y = Inches(1.4 + i * 0.7)
        _tb(s, Inches(0.45), y, Inches(2.4), Inches(0.4), name, 16, True, dark)
        track = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(3.0), y + Inches(0.05), Inches(6.2), Inches(0.32))
        track.fill.solid()
        track.fill.fore_color.rgb = RGBColor(0xE4, 0xEA, 0xDE)
        track.line.fill.background()
        fill = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(3.0), y + Inches(0.05), Inches(6.2 * score / 5), Inches(0.32))
        fill.fill.solid()
        fill.fill.fore_color.rgb = RGBColor(0xC4, 0x5C, 0x26) if score <= 3 else RGBColor(0x2F, 0x6F, 0x4E)
        fill.line.fill.background()
        _tb(s, Inches(9.4), y, Inches(1.2), Inches(0.4), str(score), 18, True, dark)
    _tb(s, Inches(0.45), Inches(6.5), Inches(12), Inches(0.6),
        "Fix first: show estimates, show failed email or share, and restore undo. The January user test checks whether shoppers agree.",
        15, False, ink)

    s = prs.slides.add_slide(blank)
    _slide_bg(s, cream)
    _tb(s, Inches(0.45), Inches(0.28), Inches(12), Inches(0.5), "Sicherheitshinweise", 26, True, dark)
    notices = [
        "Stock lights and the euro total are estimates, not the shelf and not the receipt.",
        "Do not pay a critical amount from the estimate.",
        "Set the address first. After a change, the route must start at the new place.",
        "Delivery needs a street. The header city is not the door.",
        "Guest lists stay in this browser. Log in to keep them.",
        "Sharing sends item names. Read them first.",
        "A new account works only after the email code. Everyday login is email and password.",
    ]
    for i, line in enumerate(notices):
        _tb(s, Inches(0.55), Inches(1.15 + i * 0.72), Inches(12), Inches(0.6), f"{i+1}    {line}", 18, False, ink)

    s = prs.slides.add_slide(blank)
    _slide_bg(s, cream)
    _tb(s, Inches(0.45), Inches(0.25), Inches(12), Inches(0.45), "Kurzbedienungsanleitung  ·  six steps", 26, True, dark)
    steps = [
        ("1  Place", "Tap the address. Choose the real street or city."),
        ("2  List", "Type Milch, Brot, Eier. Confirm the review sheet."),
        ("3  Market", "Read Da / Angebot / Fehlt as estimates. Widen the radius if empty."),
        ("4  New place", "Change the address. Shops and the route must change with it."),
        ("5  Order", "Direkt bestellen. Read the summary. Do not pay in a test."),
        ("6  Keep it", "Konto: email and password. New accounts need the email code."),
    ]
    for i, (title, body) in enumerate(steps):
        col = i % 3
        row = i // 3
        left = Inches(0.4 + col * 4.25)
        top = Inches(1.15 + row * 2.8)
        card = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, Inches(4.0), Inches(2.5))
        card.fill.solid()
        card.fill.fore_color.rgb = white
        card.line.color.rgb = RGBColor(0xD5, 0xDD, 0xD0)
        _tb(s, left + Inches(0.2), top + Inches(0.2), Inches(3.6), Inches(0.5), title, 20, True, dark)
        _tb(s, left + Inches(0.2), top + Inches(0.85), Inches(3.6), Inches(1.3), body, 16, False, ink)

    s = prs.slides.add_slide(blank)
    _slide_bg(s, dark)
    _tb(s, Inches(0.55), Inches(0.5), Inches(12), Inches(0.4), "FIELD SESSION", 14, True, RGBColor(0x94, 0xC1, 0x1F))
    _tb(s, Inches(0.55), Inches(1.1), Inches(12), Inches(1.2), "What January still has to fill", 32, True, white)
    lines = [
        "Run the 12-minute scenario with real participants. Do not pay.",
        "Fill P1–P8 in the workbook. The yellow pilot row is not the sample.",
        "Paste one screenshot into each manual slot.",
        "Say aloud: estimates, not a live shelf. No FTA probabilities.",
        "Files: workbook, PDF report, this deck.",
    ]
    for i, line in enumerate(lines):
        _tb(s, Inches(0.7), Inches(2.6 + i * 0.7), Inches(11.5), Inches(0.55), line, 20, False, white)

    prs.save(str(PPTX_OUT))


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    build_xlsx()
    build_pdf()
    build_pptx()
    print(XLSX)
    print(PDF)
    print(PPTX_OUT)


if __name__ == "__main__":
    main()
