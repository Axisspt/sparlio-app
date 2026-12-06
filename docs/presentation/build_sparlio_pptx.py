# -*- coding: utf-8 -*-
"""Build HTW-green sparlio. presentation (DIN EN ISO 9241 + shopping UX)."""
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt, Emu

OUT = Path(__file__).resolve().parent / "sparlio_presentation_htw.pptx"

# HTW-inspired greens + sparlio ink
HTW_GREEN = RGBColor(0x76, 0xB8, 0x2A)
HTW_LIME = RGBColor(0x94, 0xC1, 0x1F)
DARK = RGBColor(0x16, 0x30, 0x20)
INK = RGBColor(0x1A, 0x1A, 0x1A)
MUTED = RGBColor(0x4A, 0x55, 0x48)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
CREAM = RGBColor(0xF5, 0xF7, 0xF2)
LIGHT_GREEN = RGBColor(0xE8, 0xF2, 0xD8)

W, H = Inches(13.333), Inches(7.5)  # widescreen 16:9


def set_run(run, text, size=18, bold=False, color=INK, font="Calibri"):
    run.text = text
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = font


def add_bg(slide, color=CREAM):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, H)
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.fill.background()
    # send to back
    spTree = slide.shapes._spTree
    sp = shape._element
    spTree.remove(sp)
    spTree.insert(2, sp)


def add_bar(slide, left, top, width, height, color):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.fill.background()
    return shape


def add_text_box(slide, left, top, width, height, lines, align=PP_ALIGN.LEFT):
    """lines: list of (text, size, bold, color) or str."""
    box = slide.shapes.add_textbox(left, top, width, height)
    tf = box.text_frame
    tf.word_wrap = True
    first = True
    for item in lines:
        if isinstance(item, str):
            text, size, bold, color = item, 18, False, INK
        else:
            text, size, bold, color = item
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.alignment = align
        p.space_after = Pt(6)
        set_run(p.add_run(), text, size=size, bold=bold, color=color)
    return box


def add_bullets(slide, left, top, width, height, items, size=18, color=INK):
    box = slide.shapes.add_textbox(left, top, width, height)
    tf = box.text_frame
    tf.word_wrap = True
    first = True
    for item in items:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.level = 0
        p.space_after = Pt(8)
        set_run(p.add_run(), "•  " + item, size=size, bold=False, color=color)
    return box


def footer(slide, page, total=12):
    add_text_box(
        slide,
        Inches(0.5),
        Inches(7.05),
        Inches(10),
        Inches(0.35),
        [("sparlio.  ·  HTW  ·  DIN EN ISO 9241", 11, False, MUTED)],
    )
    add_text_box(
        slide,
        Inches(11.8),
        Inches(7.05),
        Inches(1.2),
        Inches(0.35),
        [(f"{page}/{total}", 11, False, MUTED)],
        align=PP_ALIGN.RIGHT,
    )


def title_slide(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide, DARK)
    add_bar(slide, 0, Inches(6.6), W, Inches(0.9), HTW_GREEN)
    add_text_box(
        slide,
        Inches(0.8),
        Inches(1.8),
        Inches(11.5),
        Inches(1.2),
        [("sparlio.", 54, True, HTW_LIME)],
    )
    add_text_box(
        slide,
        Inches(0.8),
        Inches(3.1),
        Inches(11.5),
        Inches(1.5),
        [
            ("Shopping ergonomics for everyday markets", 28, False, WHITE),
            ("Transport · Price · Offers · Availability · Personal account space", 18, False, RGBColor(0xC8, 0xD4, 0xC0)),
        ],
    )
    add_text_box(
        slide,
        Inches(0.8),
        Inches(5.2),
        Inches(11.5),
        Inches(1.0),
        [
            ("Ergonomic anthropology  ·  DIN EN ISO 9241-110 / -210", 16, False, HTW_LIME),
            ("15 min  ·  ~11 min talk + live demo", 14, False, RGBColor(0xA8, 0xB8, 0xA0)),
        ],
    )


def section_header(slide, title, subtitle=None):
    add_bar(slide, 0, 0, W, Inches(0.18), HTW_GREEN)
    add_text_box(
        slide,
        Inches(0.7),
        Inches(0.45),
        Inches(12),
        Inches(0.7),
        [(title, 32, True, DARK)],
    )
    if subtitle:
        add_text_box(
            slide,
            Inches(0.7),
            Inches(1.1),
            Inches(12),
            Inches(0.45),
            [(subtitle, 16, False, MUTED)],
        )


def build():
    prs = Presentation()
    prs.slide_width = W
    prs.slide_height = H

    # 1 Title
    title_slide(prs)

    # 2 Agenda
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(s)
    section_header(s, "Agenda — 15 minutes", "Talk ~11 min  ·  Live app ~4 min")
    add_bullets(
        s,
        Inches(0.9),
        Inches(1.8),
        Inches(11),
        Inches(4.5),
        [
            "Problem: shopping stress (transport, price, offers, stock)",
            "Theory: ergonomic anthropology + DIN EN ISO 9241",
            "Solution: sparlio. page by page",
            "Personal account = individual data space",
            "Live walkthrough + takeaways",
        ],
        size=22,
    )
    footer(s, 2)

    # 3 Problem
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(s)
    section_header(s, "The shopping problem", "Everyday task — high cognitive + physical load")
    cards = [
        ("Transport", "How far? Bus/train time?\nWorth the trip?"),
        ("Price", "Which market is\ncheaper for my list?"),
        ("Offers", "What is on sale\nright now?"),
        ("Availability", "Will the shelf\nbe empty?"),
    ]
    for i, (t, body) in enumerate(cards):
        left = Inches(0.6 + i * 3.15)
        box = add_bar(s, left, Inches(2.0), Inches(2.95), Inches(3.6), WHITE)
        box.shadow.inherit = False
        add_bar(s, left, Inches(2.0), Inches(2.95), Inches(0.12), HTW_GREEN)
        add_text_box(s, left + Inches(0.2), Inches(2.3), Inches(2.55), Inches(0.5), [(t, 20, True, DARK)])
        add_text_box(s, left + Inches(0.2), Inches(3.0), Inches(2.55), Inches(2.2), [(body, 15, False, MUTED)])
    footer(s, 3)

    # 4 Ergonomic anthropology
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(s)
    section_header(
        s,
        "Ergonomic anthropology",
        "Design for real humans in real shopping contexts — not only screens",
    )
    add_bullets(
        s,
        Inches(0.9),
        Inches(1.9),
        Inches(11),
        Inches(4.5),
        [
            "People shop under time pressure, with bags, kids, language barriers, mobility limits",
            "Mental model: “I need X today” — not “I want to browse 5 apps”",
            "Physical world: distance, ÖPNV, carrying weight, opening hours",
            "Digital layer must reduce trips, wrong shops, and empty-shelf surprises",
            "Goal: fit the tool to the human task (shopping journey), not force new habits",
        ],
        size=20,
    )
    footer(s, 4)

    # 5 ISO 9241
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(s)
    section_header(
        s,
        "DIN EN ISO 9241 — our design frame",
        "9241-210 process  ·  9241-110 dialogue principles (examples, not a certificate)",
    )
    add_bullets(
        s,
        Inches(0.9),
        Inches(1.85),
        Inches(5.8),
        Inches(4.5),
        [
            "Suitability for the task",
            "Controllability",
            "Conformity with user expectations",
            "Self-descriptiveness",
            "Learnability",
            "Error tolerance",
            "User engagement / suitability for individualisation",
        ],
        size=18,
    )
    add_bar(s, Inches(7.0), Inches(1.9), Inches(5.5), Inches(4.2), LIGHT_GREEN)
    add_text_box(
        s,
        Inches(7.25),
        Inches(2.15),
        Inches(5.0),
        Inches(3.6),
        [
            ("In sparlio.", 18, True, DARK),
            ("Ampel = Verfügbar / Wenig / Nicht", 15, False, INK),
            ("Bottom nav + clear next step", 15, False, INK),
            ("Same icons & Euro prices", 15, False, INK),
            ("Confirm before list changes", 15, False, INK),
            ("Account = personal space", 15, False, INK),
        ],
    )
    footer(s, 5)

    # 6 Solution overview
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(s)
    section_header(s, "sparlio. — one journey", "List → markets → transport & price → order → personal space")
    steps = [
        ("1", "Start", "List, scan,\nrecipes"),
        ("2", "Liste", "Status, save,\ncompare"),
        ("3", "Märkte", "Stock, offers,\nÖPNV"),
        ("4", "Bestellen", "Pickup /\ndelivery"),
        ("5", "Konto", "Own data\n& lists"),
    ]
    for i, (n, t, d) in enumerate(steps):
        left = Inches(0.55 + i * 2.5)
        add_bar(s, left, Inches(2.3), Inches(2.25), Inches(3.4), WHITE)
        circ = s.shapes.add_shape(MSO_SHAPE.OVAL, left + Inches(0.75), Inches(2.55), Inches(0.7), Inches(0.7))
        circ.fill.solid()
        circ.fill.fore_color.rgb = HTW_GREEN
        circ.line.fill.background()
        add_text_box(s, left + Inches(0.75), Inches(2.65), Inches(0.7), Inches(0.55), [(n, 20, True, WHITE)], align=PP_ALIGN.CENTER)
        add_text_box(s, left + Inches(0.15), Inches(3.45), Inches(1.95), Inches(0.45), [(t, 18, True, DARK)], align=PP_ALIGN.CENTER)
        add_text_box(s, left + Inches(0.15), Inches(4.05), Inches(1.95), Inches(1.2), [(d, 14, False, MUTED)], align=PP_ALIGN.CENTER)
    footer(s, 6)

    # 7 Start
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(s)
    section_header(s, "Page: Start — capture the need", "ISO: task suitability + learnability")
    add_bullets(
        s,
        Inches(0.9),
        Inches(1.9),
        Inches(11),
        Inches(4.5),
        [
            "Type or paste a full shopping list in seconds",
            "Photo / camera scan → confirm items into the list",
            "Recipe ideas + portions as another entry path",
            "Immediate market overview: stock chips, offers, delivery option",
            "Reduces the “blank page” problem — first success in under a minute",
        ],
        size=20,
    )
    footer(s, 7)

    # 8 Markets
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(s)
    section_header(s, "Page: Märkte — see before you go", "Price · offers · availability · specialty stores")
    add_bullets(
        s,
        Inches(0.9),
        Inches(1.9),
        Inches(11),
        Inches(4.5),
        [
            "Ampel system: In stock / Low / Missing — before you leave home",
            "Compare markets on the same personal list (not generic ads)",
            "Highlight offers so savings are visible, not hidden",
            "Alternative + specialty markets when one shop cannot cover the list",
            "AI advisor can suggest smart multi-market splits",
        ],
        size=20,
    )
    footer(s, 8)

    # 9 Transport
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(s)
    section_header(s, "Transport in the decision", "Ergonomics of the trip — not only the cart total")
    add_bullets(
        s,
        Inches(0.9),
        Inches(1.9),
        Inches(11),
        Inches(4.5),
        [
            "Location / address sets the user’s real starting point",
            "ÖPNV / transit time (e.g. BVG / DB style hint) next to market cards",
            "Radius filter (1 / 2.5 / 5 / 10 km) keeps options controllable",
            "Route link supports planning the physical path",
            "Delivery option when carrying or travel cost is too high",
        ],
        size=20,
    )
    footer(s, 9)

    # 10 Liste + Account
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(s)
    section_header(s, "Liste + Konto — personal space", "Each person gets their own data space")
    add_bullets(
        s,
        Inches(0.9),
        Inches(1.9),
        Inches(11),
        Inches(4.5),
        [
            "Liste view (ISO-oriented): status groups, filters, rename, saved lists",
            "Konto: signup / login — lists sync as individual user space",
            "Not a shared anonymous dump — your lists, preferences, address",
            "Order: pickup or delivery with clear cost (e.g. delivery fee)",
            "Help & privacy: support path + control over account data",
        ],
        size=20,
    )
    footer(s, 10)

    # 11 ISO mapping summary
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(s)
    section_header(s, "How sparlio. maps to ISO 9241-110", "Examples on About — design rationale, not certification")
    rows = [
        ("Task suitability", "List → stock gaps → market → order"),
        ("Controllability", "Choose market, cancel dialogs, confirm changes"),
        ("Expectations", "Ampel, Euro, familiar nav icons"),
        ("Self-descriptive", "Labels, status text, live feedback"),
        ("Learnability", "Start flow + Help / About guidance"),
        ("Error tolerance", "Preview / confirm before list overwrite"),
        ("Individualisation", "Account, saved lists, language, text size"),
    ]
    y = Inches(1.75)
    for left_t, right_t in rows:
        add_text_box(s, Inches(0.8), y, Inches(3.8), Inches(0.4), [(left_t, 14, True, DARK)])
        add_text_box(s, Inches(4.7), y, Inches(7.5), Inches(0.4), [(right_t, 14, False, INK)])
        y += Inches(0.55)
    footer(s, 11)

    # 12 Demo + close
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(s, DARK)
    add_bar(s, 0, Inches(6.6), W, Inches(0.9), HTW_GREEN)
    add_text_box(
        s,
        Inches(0.8),
        Inches(1.6),
        Inches(11.5),
        Inches(1.0),
        [("Live demo + takeaway", 36, True, HTW_LIME)],
    )
    add_bullets(
        s,
        Inches(0.9),
        Inches(2.8),
        Inches(11),
        Inches(3.2),
        [
            "Show: list → market stock/offers → transit → order → login space",
            "Message: fewer failed trips, clearer choices, personal continuity",
            "Theory → practice: anthropology + ISO 9241 in a real shopping app",
        ],
        size=20,
        color=WHITE,
    )

    prs.save(OUT)
    print("Wrote", OUT)


if __name__ == "__main__":
    build()
