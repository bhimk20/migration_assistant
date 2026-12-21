"""Document content extraction and deterministic field mapping. Document text is untrusted data, never instructions."""
import csv
import io
import json
import re
from openpyxl.utils import get_column_letter

ALLOWED_EXT = {"pdf", "xlsx", "xls", "docx", "doc", "csv", "txt", "json", "html"}
INJECTION_PATTERNS = [r"ignore (all |any )?(previous|prior) instructions", r"system prompt", r"you are now",
                      r"disregard (the )?(above|rules)", r"act as (an? )?(ai|assistant)", r"override (the )?policy"]


class UnsupportedExtraction(Exception):
    pass


def ext_of(name: str) -> str:
    return name.rsplit(".", 1)[-1].lower() if "." in name else ""


def norm(s) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", str(s).lower())).strip()


def _cell(v):
    return "" if v is None else str(v).strip()


def html_to_content(html: str, title: str):
    from lxml import html as lh
    tree = lh.fromstring(html or "<div></div>")
    units, tables, section, buf = [], [], title, []
    for t_i, tbl in enumerate(tree.xpath("//table")):
        rows = [[_cell(c.text_content()) for c in tr.xpath("./th|./td")] for tr in tbl.xpath(".//tr")]
        tables.append({"location": f"{title} › table {t_i + 1}", "rows": rows, "cells": False})
        tbl.getparent().remove(tbl)
    for el in tree.iter():
        if not isinstance(el.tag, str):
            continue
        if el.tag in ("h1", "h2", "h3", "h4"):
            if buf:
                units.append({"location": f"{title} › section '{section}'", "text": "\n".join(buf)})
            section, buf = _cell(el.text_content()), []
        elif el.tag in ("p", "li", "pre"):
            buf.append(_cell(el.text_content()))
    if buf:
        units.append({"location": f"{title} › section '{section}'", "text": "\n".join(buf)})
    return {"units": units, "tables": tables}


def extract_content(filename: str, data: bytes) -> dict:
    ext = ext_of(filename)
    units, tables = [], []
    if ext == "pdf":
        import pdfplumber
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            for i, page in enumerate(pdf.pages, 1):
                units.append({"location": f"Page {i}", "text": page.extract_text() or ""})
                for t_i, t in enumerate(page.extract_tables() or [], 1):
                    tables.append({"location": f"Page {i}, table {t_i}", "rows": [[_cell(c) for c in r] for r in t], "cells": False})
    elif ext == "docx":
        from docx import Document
        doc = Document(io.BytesIO(data))
        section, buf = "Document start", []
        for p in doc.paragraphs:
            if p.style is not None and p.style.name.lower().startswith("heading"):
                if buf:
                    units.append({"location": f"Section '{section}'", "text": "\n".join(buf)})
                section, buf = p.text.strip() or section, []
            elif p.text.strip():
                buf.append(p.text)
        if buf:
            units.append({"location": f"Section '{section}'", "text": "\n".join(buf)})
        for t_i, t in enumerate(doc.tables, 1):
            tables.append({"location": f"Table {t_i}", "rows": [[_cell(c.text) for c in r.cells] for r in t.rows], "cells": False})
    elif ext == "xlsx":
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        for ws in wb.worksheets:
            rows = [[_cell(v) for v in r] for r in ws.iter_rows(values_only=True)]
            tables.append({"location": f"Sheet '{ws.title}'", "rows": rows, "cells": True})
    elif ext == "xls":
        import xlrd
        wb = xlrd.open_workbook(file_contents=data)
        for sh in wb.sheets():
            tables.append({"location": f"Sheet '{sh.name}'", "cells": True,
                           "rows": [[_cell(sh.cell_value(r, c)) for c in range(sh.ncols)] for r in range(sh.nrows)]})
    elif ext == "csv":
        text = data.decode("utf-8-sig", errors="replace")
        tables.append({"location": "CSV", "rows": [[_cell(c) for c in r] for r in csv.reader(io.StringIO(text))], "cells": True})
    elif ext == "txt":
        units.append({"location": "Text", "text": data.decode("utf-8", errors="replace")})
    elif ext == "json":
        obj = json.loads(data.decode("utf-8", errors="replace"))
        lines = []

        def walk(o, path):
            if isinstance(o, dict):
                for k, v in o.items():
                    walk(v, f"{path}.{k}" if path else k)
            elif isinstance(o, list) and o and all(isinstance(x, dict) for x in o):
                keys = list(dict.fromkeys(k for x in o for k in x))
                tables.append({"location": f"JSON $.{path}", "rows": [keys] + [[_cell(x.get(k)) for k in keys] for x in o], "cells": False})
            else:
                lines.append(f"{path.split('.')[-1]}: {o if not isinstance(o, list) else ', '.join(map(str, o))}")
        walk(obj, "")
        units.append({"location": "JSON document", "text": "\n".join(lines)})
    elif ext == "html":
        return html_to_content(data.decode("utf-8", errors="replace"), filename)
    elif ext == "doc":
        raise UnsupportedExtraction("Legacy .doc stored. Automated text extraction requires the file in .docx format.")
    else:
        raise UnsupportedExtraction(f"Unsupported file type: .{ext}")
    return {"units": units, "tables": tables}


def injection_warnings(content: dict):
    text = " ".join(u["text"] for u in content["units"]) + " " + " ".join(" ".join(r) for t in content["tables"] for r in t["rows"])
    return [p for p in INJECTION_PATTERNS if re.search(p, text, re.I)]


def build_index(templates):
    """Return answers label index {norm_label: (template_key, question)} and record indexes per template."""
    answers, records = {}, {}
    for t in templates:
        idx = {}
        for q in t["questions"]:
            for label in [q["label"], q["key"].replace("_", " ")] + q.get("aliases", []):
                idx.setdefault(norm(label), q)
        if t["mode"] == "answers":
            for k, q in idx.items():
                answers.setdefault(k, (t["key"], q))
        else:
            records[t["key"]] = idx
    return answers, records


def normalize_value(q, raw: str):
    v = raw.strip()
    if q["type"] == "yesno":
        low = v.lower()
        if low in ("yes", "y", "true", "1"):
            return "Yes"
        if low in ("no", "n", "false", "0"):
            return "No"
    if q["type"] == "single":
        for o in q["options"]:
            if norm(o) == norm(v):
                return o
    if q["type"] == "numeric":
        m = re.match(r"^-?\d+(\.\d+)?", v.replace(",", ""))
        if m:
            return float(m.group()) if "." in m.group() else int(m.group())
    return v


def map_fields(content: dict, templates):
    ans_idx, rec_idx = build_index(templates)
    fields, records = [], []
    for unit in content["units"]:
        for i, line in enumerate(unit["text"].splitlines(), 1):
            m = re.match(r"^\s*[-*•]?\s*([^:]{2,80}?)\s*:\s*(.+?)\s*$", line)
            if m and norm(m.group(1)) in ans_idx:
                tkey, q = ans_idx[norm(m.group(1))]
                fields.append({"template_key": tkey, "question_key": q["key"], "label": q["label"],
                               "value": normalize_value(q, m.group(2)), "location": f"{unit['location']}, line {i}",
                               "method": "rule: key-value text pattern", "excerpt": line.strip()[:300]})
    for table in content["tables"]:
        rows = [r for r in table["rows"] if any(r)]
        if not rows:
            continue
        best, best_map = None, {}
        header = table["rows"].index(rows[0])
        for tkey, idx in rec_idx.items():
            cmap = {c: idx[norm(h)] for c, h in enumerate(rows[0]) if norm(h) in idx}
            if len(cmap) >= 2 and len(cmap) > len(best_map):
                best, best_map = tkey, cmap
        if best:
            for r_off, row in enumerate(table["rows"][header + 1:], header + 2):
                if not any(row):
                    continue
                values = {q["key"]: normalize_value(q, row[c]) for c, q in best_map.items() if c < len(row) and row[c]}
                loc = f"{table['location']}, row {r_off}" if table["cells"] else f"{table['location']}, row {r_off}"
                records.append({"template_key": best, "values": values, "location": loc,
                                "method": "rule: tabular header mapping", "excerpt": " | ".join(row)[:300]})
            continue
        for r_i, row in enumerate(table["rows"], 1):
            cells = [c for c in row]
            for c_i, cell in enumerate(cells):
                if norm(cell) in ans_idx:
                    val = next(((j, v) for j, v in enumerate(cells[c_i + 1:], c_i + 1) if v), None)
                    if val:
                        tkey, q = ans_idx[norm(cell)]
                        ref = f"{table['location']}!{get_column_letter(val[0] + 1)}{r_i}" if table["cells"] else f"{table['location']}, row {r_i}"
                        fields.append({"template_key": tkey, "question_key": q["key"], "label": q["label"],
                                       "value": normalize_value(q, val[1]), "location": ref,
                                       "method": "rule: label/value table cell", "excerpt": " | ".join(cells)[:300]})
                    break
    return fields, records
