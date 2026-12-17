"""
Creator Ops accountant/docs kit: PDF reports + Excel/CSV CRM exports.
Pure-Python PDF (no reportlab). Excel via openpyxl when installed, else CSV/XLSX-lite.
"""
from __future__ import annotations

import csv
import io
import json
import logging
import re
import time
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

logger = logging.getLogger("sparlio.creator_docs")

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "data" / "creator_docs"


def ensure_out_dir() -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    return OUT_DIR


def _safe_name(name: str) -> str:
    raw = re.sub(r"[^a-zA-Z0-9._-]+", "_", (name or "doc").strip())[:80]
    return raw or "doc"


def _stamp() -> str:
    return time.strftime("%Y%m%d_%H%M%S")


# ─── Minimal PDF (text pages) ───────────────────────────────────────────────


def _pdf_escape(text: str) -> str:
    return (
        (text or "")
        .replace("\\", "\\\\")
        .replace("(", "\\(")
        .replace(")", "\\)")
        .replace("\r", "")
    )


def build_pdf_bytes(title: str, lines: Sequence[str]) -> bytes:
    """Very small PDF writer for Ops reports (Helvetica, multi-page)."""
    page_width, page_height = 595, 842  # A4
    margin = 50
    leading = 14
    max_chars = 95
    font_size = 10

    wrapped: List[str] = [title or "Sparlio Report", ""]
    for line in lines:
        text = (line or "").replace("\t", "  ")
        if not text:
            wrapped.append("")
            continue
        while len(text) > max_chars:
            cut = text.rfind(" ", 0, max_chars)
            if cut < 40:
                cut = max_chars
            wrapped.append(text[:cut])
            text = text[cut:].lstrip()
        wrapped.append(text)

    lines_per_page = max(20, int((page_height - 2 * margin) / leading) - 2)
    pages: List[List[str]] = []
    for i in range(0, len(wrapped), lines_per_page):
        pages.append(wrapped[i : i + lines_per_page])
    if not pages:
        pages = [[title or "Sparlio Report"]]

    objects: List[bytes] = []
    # 1: catalog, 2: pages, then page objs + content objs
    kids = []
    content_ids = []

    # We'll assign IDs after knowing page count
    # structure: 1=Catalog 2=Pages 3=Font  then pairs of Page/Content
    font_id = 3
    first_page_id = 4

    page_objs = []
    for pi, page_lines in enumerate(pages):
        page_id = first_page_id + pi * 2
        content_id = page_id + 1
        kids.append(page_id)
        content_ids.append(content_id)

        y = page_height - margin
        stream_parts = [f"BT /F1 {font_size} Tf {margin} {y} Td"]
        first = True
        for ln in page_lines:
            esc = _pdf_escape(ln)
            if first:
                stream_parts.append(f"({esc}) Tj")
                first = False
            else:
                stream_parts.append(f"0 -{leading} Td ({esc}) Tj")
        stream_parts.append("ET")
        stream = "\n".join(stream_parts).encode("latin-1", errors="replace")
        page_objs.append((page_id, content_id, stream))

    # Build object list indexed by id
    max_id = first_page_id + len(pages) * 2 - 1
    obj_map: Dict[int, bytes] = {}
    kids_str = " ".join(f"{k} 0 R" for k in kids)
    obj_map[1] = b"<< /Type /Catalog /Pages 2 0 R >>"
    obj_map[2] = f"<< /Type /Pages /Kids [{kids_str}] /Count {len(pages)} >>".encode()
    obj_map[font_id] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
    for page_id, content_id, stream in page_objs:
        obj_map[page_id] = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {page_width} {page_height}] "
            f"/Contents {content_id} 0 R /Resources << /Font << /F1 {font_id} 0 R >> >> >>"
        ).encode()
        obj_map[content_id] = (
            f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream"
        )

    out = bytearray(b"%PDF-1.4\n")
    offsets = {0: 0}
    for oid in range(1, max_id + 1):
        offsets[oid] = len(out)
        out.extend(f"{oid} 0 obj\n".encode())
        out.extend(obj_map[oid])
        out.extend(b"\nendobj\n")
    xref_pos = len(out)
    out.extend(f"xref\n0 {max_id + 1}\n".encode())
    out.extend(b"0000000000 65535 f \n")
    for oid in range(1, max_id + 1):
        out.extend(f"{offsets[oid]:010d} 00000 n \n".encode())
    out.extend(
        f"trailer\n<< /Size {max_id + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode()
    )
    return bytes(out)


def write_pdf(title: str, lines: Sequence[str], filename: Optional[str] = None) -> Dict[str, Any]:
    ensure_out_dir()
    name = _safe_name(filename or f"report_{_stamp()}.pdf")
    if not name.lower().endswith(".pdf"):
        name += ".pdf"
    path = OUT_DIR / name
    data = build_pdf_bytes(title, list(lines))
    path.write_bytes(data)
    return {"ok": True, "format": "pdf", "path": str(path), "filename": name, "bytes": len(data)}


# ─── Excel / CSV ────────────────────────────────────────────────────────────


def _xlsx_lite(rows: Sequence[Sequence[Any]], sheet_name: str = "Sheet1") -> bytes:
    """Minimal XLSX (sharedStrings + sheet1) without openpyxl."""
    sheet_name = (sheet_name or "Sheet1")[:31] or "Sheet1"
    strings: List[str] = []
    str_index: Dict[str, int] = {}

    def sid(val: str) -> int:
        if val not in str_index:
            str_index[val] = len(strings)
            strings.append(val)
        return str_index[val]

    def col_name(idx: int) -> str:
        n = idx
        s = ""
        while n >= 0:
            s = chr(n % 26 + 65) + s
            n = n // 26 - 1
        return s

    sheet_rows = []
    for r_i, row in enumerate(rows, start=1):
        cells = []
        for c_i, val in enumerate(row):
            ref = f"{col_name(c_i)}{r_i}"
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                cells.append(f'<c r="{ref}"><v>{val}</v></c>')
            else:
                text = "" if val is None else str(val)
                cells.append(f'<c r="{ref}" t="s"><v>{sid(text)}</v></c>')
        sheet_rows.append(f'<row r="{r_i}">' + "".join(cells) + "</row>")

    shared = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        f'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" count="{len(strings)}" uniqueCount="{len(strings)}">',
    ]
    for s in strings:
        esc = (
            s.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )
        shared.append(f"<si><t>{esc}</t></si>")
    shared.append("</sst>")

    sheet_xml = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">',
        "<sheetData>",
        *sheet_rows,
        "</sheetData></worksheet>",
    ]
    workbook = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
 xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
<sheets><sheet name="{sheet_name}" sheetId="1" r:id="rId1"/></sheets>
</workbook>"""
    rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>"""
    wb_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/>
</Relationships>"""
    content_types = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>
</Types>"""

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", rels)
        z.writestr("xl/workbook.xml", workbook)
        z.writestr("xl/_rels/workbook.xml.rels", wb_rels)
        z.writestr("xl/worksheets/sheet1.xml", "\n".join(sheet_xml))
        z.writestr("xl/sharedStrings.xml", "\n".join(shared))
    return buf.getvalue()


def write_excel(
    headers: Sequence[str],
    rows: Sequence[Sequence[Any]],
    filename: Optional[str] = None,
    sheet_name: str = "CRM",
) -> Dict[str, Any]:
    ensure_out_dir()
    name = _safe_name(filename or f"crm_{_stamp()}.xlsx")
    table = [list(headers)] + [list(r) for r in rows]

    # Prefer openpyxl if present
    try:
        from openpyxl import Workbook  # type: ignore

        wb = Workbook()
        ws = wb.active
        ws.title = (sheet_name or "CRM")[:31]
        for row in table:
            ws.append(list(row))
        if not name.lower().endswith(".xlsx"):
            name += ".xlsx"
        path = OUT_DIR / name
        wb.save(path)
        return {
            "ok": True,
            "format": "xlsx",
            "engine": "openpyxl",
            "path": str(path),
            "filename": name,
            "rows": len(rows),
        }
    except Exception:
        pass

    if not name.lower().endswith(".xlsx"):
        name = re.sub(r"\.(csv|xlsx)$", "", name, flags=re.I) + ".xlsx"
    path = OUT_DIR / name
    path.write_bytes(_xlsx_lite(table, sheet_name=sheet_name))
    # Also drop CSV twin for accountants who prefer it
    csv_name = re.sub(r"\.xlsx$", ".csv", name, flags=re.I)
    csv_path = OUT_DIR / csv_name
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        for row in table:
            w.writerow(row)
    return {
        "ok": True,
        "format": "xlsx",
        "engine": "xlsx_lite",
        "path": str(path),
        "filename": name,
        "csv_filename": csv_name,
        "csv_path": str(csv_path),
        "rows": len(rows),
    }


def write_json_doc(payload: Dict[str, Any], filename: Optional[str] = None) -> Dict[str, Any]:
    ensure_out_dir()
    name = _safe_name(filename or f"doc_{_stamp()}.json")
    if not name.lower().endswith(".json"):
        name += ".json"
    path = OUT_DIR / name
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "format": "json", "path": str(path), "filename": name}


def list_docs(limit: int = 40) -> List[Dict[str, Any]]:
    ensure_out_dir()
    files = sorted(OUT_DIR.glob("*"), key=lambda p: p.stat().st_mtime, reverse=True)
    out = []
    for p in files[: max(1, min(200, limit))]:
        if not p.is_file():
            continue
        out.append(
            {
                "filename": p.name,
                "path": str(p),
                "bytes": p.stat().st_size,
                "updated_at": p.stat().st_mtime,
                "ext": p.suffix.lower(),
            }
        )
    return out


def read_doc(filename: str) -> Tuple[Path, bytes]:
    ensure_out_dir()
    name = Path(_safe_name(filename)).name
    path = OUT_DIR / name
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(name)
    # Prevent path escape
    if path.resolve().parent != OUT_DIR.resolve():
        raise FileNotFoundError(name)
    return path, path.read_bytes()
