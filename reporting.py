"""Reusable report queries and chart data for Live Kidz.

Every function takes a plain sqlite3 connection so it can be used by the web
route, CSV export and XLSX export without importing Flask or circular deps.
"""

from __future__ import annotations

import csv
import io
import sqlite3
from datetime import date, timedelta

STATUS_LABELS = {
    "present": ("Present", "✅", "#087E83"),
    "late": ("Late", "⏰", "#FFD166"),
    "absent": ("Absent", "🏠", "#FF826E"),
    "expected": ("Expected", "🕒", "#5638A5"),
    "collected": ("Collected", "🎒", "#1A7F5A"),
}

CHART_COLOURS = ["#5638A5", "#087E83", "#FFD166", "#FF826E", "#7C5CE0", "#2AA7A3"]


def _rows(conn, sql, args=()):
    """Fetch dict rows even when the caller used a default connection."""
    previous = conn.row_factory
    conn.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in conn.execute(sql, args).fetchall()]
    finally:
        conn.row_factory = previous


def _scalar(conn, sql, args=(), default=0):
    row = conn.execute(sql, args).fetchone()
    return row[0] if row and row[0] is not None else default


def _as_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _as_day(value, default):
    try:
        return date.fromisoformat(str(value)).isoformat()
    except (TypeError, ValueError):
        return default


def money(cents):
    try:
        return f"R {int(cents) / 100:,.2f}"
    except (TypeError, ValueError):
        return "R 0.00"


def list_classrooms(conn, centre_id):
    return _rows(conn, "SELECT id, name FROM classroom WHERE centre_id=? ORDER BY id", (centre_id,))


def parse_filters(params, conn, centre_id, module_statuses, domains, categories, today=None):
    """Validate request parameters and return a normalised filter dict."""
    today = today or date.today().isoformat()
    default_from = (date.fromisoformat(today) - timedelta(days=29)).isoformat()
    date_from = _as_day(params.get("from"), default_from)
    date_to = _as_day(params.get("to"), today)
    if date_from > date_to:
        date_from, date_to = date_to, date_from

    classrooms = list_classrooms(conn, centre_id)
    valid_ids = {c["id"] for c in classrooms}
    class_id = _as_int(params.get("classroom_id"))
    if class_id not in valid_ids:
        class_id = None

    status = params.get("status", "") or ""
    if status not in module_statuses:
        status = ""
    domain = params.get("domain", "") or ""
    if domain not in domains:
        domain = ""
    category = params.get("category", "") or ""
    if category not in categories:
        category = ""

    return {
        "classroom_id": class_id,
        "from": date_from,
        "to": date_to,
        "status": status,
        "domain": domain,
        "category": category,
    }


def _child_clause(filters):
    return (" AND c.classroom_id=?", (filters["classroom_id"],)) if filters["classroom_id"] else ("", ())


def attendance_breakdown(conn, centre_id, filters):
    clause, class_args = _child_clause(filters)
    rows = _rows(
        conn,
        "SELECT a.status AS status, count(*) AS count FROM attendance a "
        "JOIN child c ON c.id=a.child_id WHERE c.centre_id=? AND a.day BETWEEN ? AND ?" + clause +
        " GROUP BY a.status ORDER BY count DESC",
        (centre_id, filters["from"], filters["to"]) + class_args,
    )
    return rows


def attendance_summary(conn, centre_id, filters, breakdown=None):
    clause, class_args = _child_clause(filters)
    range_args = (filters["from"], filters["to"])
    breakdown = breakdown if breakdown is not None else attendance_breakdown(conn, centre_id, filters)
    total_children = _scalar(
        conn, "SELECT count(*) FROM child c WHERE c.centre_id=? AND c.status='active'" + clause,
        (centre_id,) + class_args,
    )
    present = _scalar(
        conn,
        "SELECT count(*) FROM attendance a JOIN child c ON c.id=a.child_id "
        "WHERE c.centre_id=? AND a.day BETWEEN ? AND ? AND a.status IN ('present','late','collected')" + clause,
        (centre_id,) + range_args + class_args,
    )
    possible = _scalar(
        conn,
        "SELECT count(DISTINCT a.child_id || a.day) FROM attendance a JOIN child c ON c.id=a.child_id "
        "WHERE c.centre_id=? AND a.day BETWEEN ? AND ?" + clause,
        (centre_id,) + range_args + class_args,
    )
    return {
        "total_children": total_children,
        "present": present,
        "possible": possible,
        "attendance_rate": round((present / possible) * 100) if possible else 0,
        "breakdown": breakdown,
    }


def enrolment_by_class(conn, centre_id, filters):
    args = [centre_id]
    sql = (
        "SELECT cl.name AS name, cl.capacity AS capacity, "
        "(SELECT count(*) FROM child c WHERE c.classroom_id=cl.id AND c.status='active') AS enrolled "
        "FROM classroom cl WHERE cl.centre_id=?"
    )
    if filters["classroom_id"]:
        sql += " AND cl.id=?"
        args.append(filters["classroom_id"])
    return _rows(conn, sql + " ORDER BY cl.id", tuple(args))


def module_summary(conn, centre_id, filters):
    args = [centre_id]
    sql = (
        "SELECT m.title AS title, m.status AS status, cl.name AS class_name, "
        "(SELECT count(*) FROM lesson l WHERE l.module_id=m.id) AS lessons, "
        "(SELECT count(*) FROM material_requirement r WHERE r.module_id=m.id AND r.status='ready') AS ready, "
        "(SELECT count(*) FROM material_requirement r WHERE r.module_id=m.id) AS total_req "
        "FROM module m LEFT JOIN classroom cl ON cl.id=m.classroom_id WHERE m.centre_id=?"
    )
    if filters["classroom_id"]:
        sql += " AND m.classroom_id=?"
        args.append(filters["classroom_id"])
    if filters["status"]:
        sql += " AND m.status=?"
        args.append(filters["status"])
    return _rows(conn, sql + " ORDER BY m.start_date DESC, m.id DESC", tuple(args))


def fee_ageing(conn, centre_id, filters):
    clause, class_args = _child_clause(filters)
    sql = (
        "SELECT CASE WHEN julianday(i.due_date) <= julianday('now') THEN 'Current' "
        "WHEN julianday('now') - julianday(i.due_date) <= 30 THEN '1–30 days' "
        "WHEN julianday('now') - julianday(i.due_date) <= 60 THEN '31–60 days' ELSE '60+ days' END AS bucket, "
        "count(*) AS count, sum(i.amount_cents) AS amount FROM invoice i JOIN child c ON c.id=i.child_id "
        "WHERE c.centre_id=? AND i.status IN ('due','overdue') AND i.due_date BETWEEN ? AND ?" + clause +
        " GROUP BY bucket ORDER BY CASE bucket WHEN 'Current' THEN 0 WHEN '1–30 days' THEN 1 "
        "WHEN '31–60 days' THEN 2 ELSE 3 END"
    )
    return _rows(conn, sql, (centre_id, filters["from"], filters["to"]) + class_args)


def development_evidence(conn, centre_id, filters):
    args = [centre_id, filters["from"], filters["to"]]
    sql = (
        "SELECT o.domain AS domain, count(*) AS count, "
        "sum(CASE WHEN o.level='demonstrated' THEN 1 ELSE 0 END) AS demonstrated "
        "FROM observation o JOIN child c ON c.id=o.child_id "
        "WHERE c.centre_id=? AND o.observed_on BETWEEN ? AND ?"
    )
    if filters["classroom_id"]:
        sql += " AND c.classroom_id=?"
        args.append(filters["classroom_id"])
    if filters["domain"]:
        sql += " AND o.domain=?"
        args.append(filters["domain"])
    return _rows(conn, sql + " GROUP BY o.domain ORDER BY count DESC", tuple(args))


def game_engagement(conn, centre_id, filters, limit=8):
    args = [filters["from"], filters["to"], centre_id]
    sql = (
        "SELECT g.title AS title, count(gs.id) AS plays, "
        "avg(CASE WHEN gs.total>0 THEN gs.score*100.0/gs.total END) AS avg_score "
        "FROM game g LEFT JOIN game_session gs ON gs.game_id=g.id AND gs.completed_at IS NOT NULL "
        "AND date(gs.completed_at) BETWEEN ? AND ? LEFT JOIN child c ON c.id=gs.child_id "
        "WHERE (g.centre_id IS NULL OR g.centre_id=?)"
    )
    if filters["category"]:
        sql += " AND g.category=?"
        args.append(filters["category"])
    if filters["classroom_id"]:
        sql += " AND (c.classroom_id=? OR gs.id IS NULL)"
        args.append(filters["classroom_id"])
    sql += " GROUP BY g.id ORDER BY plays DESC, g.title"
    if limit:
        sql += " LIMIT ?"
        args.append(limit)
    return _rows(conn, sql, tuple(args))


def build_report(conn, centre_id, params, module_statuses, domains, categories, today=None):
    """Run every report query with the same validated filters."""
    filters = parse_filters(params, conn, centre_id, module_statuses, domains, categories, today=today)
    classrooms = list_classrooms(conn, centre_id)
    breakdown = attendance_breakdown(conn, centre_id, filters)
    summary = attendance_summary(conn, centre_id, filters, breakdown)
    report = {
        "filters": filters,
        "classrooms": classrooms,
        "attendance_breakdown": breakdown,
        "summary": summary,
        "classes": enrolment_by_class(conn, centre_id, filters),
        "modules": module_summary(conn, centre_id, filters),
        "ageing": fee_ageing(conn, centre_id, filters),
        "domains": development_evidence(conn, centre_id, filters),
        "games": game_engagement(conn, centre_id, filters),
    }
    report["charts"] = chart_data(report)
    report["tables"] = export_tables(report)
    return report


def chart_data(report):
    """Turn report rows into friendly chart series with theme colours."""
    breakdown = report["attendance_breakdown"]
    total = sum(r["count"] for r in breakdown)
    segments = []
    if total:
        running = 0.0
        for row in breakdown:
            label, icon, colour = STATUS_LABELS.get(row["status"], (row["status"].title(), "•", "#8B90A0"))
            raw = row["count"] * 100.0 / total
            start = round(running, 1)
            running += raw
            segments.append({
                "label": label, "icon": icon, "colour": colour,
                "count": row["count"], "percent": round(raw, 1),
                "start": start, "end": round(min(running, 100.0), 1),
            })
        segments[-1]["end"] = 100.0
    else:
        segments.append({"label": "No marks yet", "icon": "🌈", "colour": "#E9E6F2",
                         "count": 0, "percent": 0, "start": 0, "end": 100.0})

    def series(rows, label_key, value_key, percent_key=None, suffix=""):
        out = []
        for i, row in enumerate(rows):
            value = row.get(value_key) or 0
            out.append({
                "label": row.get(label_key, ""),
                "value": value,
                "percent": round(row.get(percent_key) or 0) if percent_key else 0,
                "colour": CHART_COLOURS[i % len(CHART_COLOURS)],
                "suffix": suffix,
            })
        return out

    enrolment = []
    for i, row in enumerate(report["classes"]):
        capacity = row["capacity"] or 1
        enrolled = row["enrolled"] or 0
        enrolment.append({
            "label": row["name"], "value": enrolled, "max": row["capacity"],
            "percent": min(round(enrolled * 100.0 / capacity), 100),
            "colour": CHART_COLOURS[i % len(CHART_COLOURS)], "suffix": f"/{row['capacity']}",
        })

    domains = []
    for i, row in enumerate(report["domains"]):
        count = row["count"] or 1
        domains.append({
            "label": row["domain"], "value": row["count"],
            "percent": round((row["demonstrated"] or 0) * 100.0 / count),
            "colour": CHART_COLOURS[i % len(CHART_COLOURS)], "suffix": "",
        })

    fees = []
    for i, row in enumerate(report["ageing"]):
        amount = row["amount"] or 0
        fees.append({
            "label": row["bucket"], "value": amount, "count": row["count"],
            "colour": CHART_COLOURS[i % len(CHART_COLOURS)], "display": money(amount),
        })
    fee_max = max((f["value"] for f in fees), default=0) or 1
    for f in fees:
        f["percent"] = round(f["value"] * 100.0 / fee_max)

    games = []
    for i, row in enumerate(report["games"]):
        games.append({
            "label": row["title"], "value": row["plays"] or 0,
            "score": round(row["avg_score"] or 0),
            "colour": CHART_COLOURS[i % len(CHART_COLOURS)], "suffix": " plays",
        })
    game_max = max((g["value"] for g in games), default=0) or 1
    for g in games:
        g["percent"] = round(g["value"] * 100.0 / game_max)

    gradient = ", ".join(f"{s['colour']} {s['start']}% {s['end']}%" for s in segments)
    return {
        "attendance": segments,
        "attendance_gradient": f"conic-gradient({gradient})",
        "attendance_total": total,
        "enrolment": enrolment,
        "fees": fees,
        "domains": domains,
        "games": games,
    }


def filter_summary(filters, classrooms=None):
    class_name = "All classes"
    if filters["classroom_id"]:
        class_name = next(
            (c["name"] for c in (classrooms or []) if c["id"] == filters["classroom_id"]),
            str(filters["classroom_id"]),
        )
    parts = [f"Class: {class_name}"]
    parts.append(f"Dates: {filters['from']} to {filters['to']}")
    parts.append(f"Module status: {filters['status'] or 'All'}")
    parts.append(f"Domain: {filters['domain'] or 'All'}")
    parts.append(f"Game category: {filters['category'] or 'All'}")
    return " · ".join(parts)


def export_tables(report):
    """Ordered, human-readable tables used by CSV and XLSX exporters."""
    summary = report["summary"]
    filters = report["filters"]
    summary_text = filter_summary(filters, report["classrooms"])
    sections = [
        ("Summary", ["Metric", "Value"], [
            ["Report", "Live Kidz centre report"],
            ["Filters", summary_text],
            ["Attendance rate", f"{summary['attendance_rate']}%"],
            ["Present / late marks", summary["present"]],
            ["Possible marks", summary["possible"]],
            ["Active children", summary["total_children"]],
            ["Published modules", sum(1 for m in report["modules"] if m["status"] == "published")],
            ["Games played", sum(g["plays"] or 0 for g in report["games"])],
        ]),
        ("Attendance", ["Status", "Marks"], [
            [STATUS_LABELS.get(r["status"], (r["status"].title(),))[0], r["count"]]
            for r in report["attendance_breakdown"]
        ]),
        ("Classes", ["Class", "Enrolled", "Capacity"], [
            [r["name"], r["enrolled"], r["capacity"]] for r in report["classes"]
        ]),
        ("Modules", ["Module", "Class", "Status", "Lessons", "Materials ready", "Materials total"], [
            [r["title"], r["class_name"], r["status"], r["lessons"], r["ready"], r["total_req"]]
            for r in report["modules"]
        ]),
        ("Fees", ["Age bucket", "Invoices", "Amount"], [
            [r["bucket"], r["count"], money(r["amount"])] for r in report["ageing"]
        ]),
        ("Evidence", ["Domain", "Observations", "Demonstrated"], [
            [r["domain"], r["count"], r["demonstrated"]] for r in report["domains"]
        ]),
        ("Games", ["Game", "Sessions", "Average score"], [
            [r["title"], r["plays"], f"{round(r['avg_score'] or 0)}%"] for r in report["games"]
        ]),
    ]
    return [{"name": name, "headers": headers, "rows": rows} for name, headers, rows in sections]


def report_filename(extension, today=None):
    day = today or date.today().isoformat()
    return f"livekidz-report-{day}.{extension}"


def csv_bytes(report):
    output = io.StringIO()
    writer = csv.writer(output)
    for table in report["tables"]:
        writer.writerow([table["name"]])
        writer.writerow(table["headers"])
        writer.writerows(table["rows"])
        writer.writerow([])
    return ("\ufeff" + output.getvalue()).encode("utf-8")


# --- Minimal XLSX writer (stdlib only) ------------------------------------
def _xml_escape(value):
    return (str(value).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _column_letter(index):
    letters = ""
    while index:
        index, remainder = divmod(index - 1, 26)
        letters = chr(65 + remainder) + letters
    return letters


def _cell_xml(ref, value, style=0):
    style_attr = f' s="{style}"' if style else ""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f'<c r="{ref}"{style_attr}><v>{value}</v></c>'
    if value is None:
        return f'<c r="{ref}"{style_attr} t="inlineStr"><is><t></t></is></c>'
    return (f'<c r="{ref}"{style_attr} t="inlineStr"><is><t xml:space="preserve">'
            f'{_xml_escape(value)}</t></is></c>')


def _sheet_xml(table):
    rows = []
    header_cells = "".join(_cell_xml(f"{_column_letter(i + 1)}1", h, 1)
                           for i, h in enumerate(table["headers"]))
    rows.append(f'<row r="1">{header_cells}</row>')
    for r_index, row in enumerate(table["rows"], start=2):
        cells = "".join(_cell_xml(f"{_column_letter(i + 1)}{r_index}", value)
                        for i, value in enumerate(row))
        rows.append(f'<row r="{r_index}">{cells}</row>')
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<sheetData>{"".join(rows)}</sheetData></worksheet>')


def xlsx_bytes(report):
    import zipfile

    tables = report["tables"]
    safe_names = []
    used = set()
    for table in tables:
        base = re_safe_sheet_name(table["name"])
        name = base
        suffix = 2
        while name.lower() in used:
            name = f"{base[:28]}-{suffix}"
            suffix += 1
        used.add(name.lower())
        safe_names.append(name)

    content_types = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
                     '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">',
                     '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
                     '<Default Extension="xml" ContentType="application/xml"/>',
                     '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
                     '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>']
    for i in range(1, len(tables) + 1):
        content_types.append(
            f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>')
    content_types.append("</Types>")

    root_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                 '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                 '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
                 '</Relationships>')

    sheets = "".join(
        f'<sheet name="{_xml_escape(name)}" sheetId="{i}" r:id="rId{i}"/>'
        for i, name in enumerate(safe_names, start=1)
    )
    workbook = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                f'<sheets>{sheets}</sheets></workbook>')

    rels = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">']
    for i in range(1, len(tables) + 1):
        rels.append(
            f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
            f'Target="worksheets/sheet{i}.xml"/>')
    rels.append(f'<Relationship Id="rId{len(tables) + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>')
    rels.append("</Relationships>")

    styles = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
              '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font>'
              '<font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
              '<fills count="2"><fill><patternFill patternType="none"/></fill>'
              '<fill><patternFill patternType="gray125"/></fill></fills>'
              '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
              '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
              '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
              '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/></cellXfs>'
              '</styleSheet>')

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", "".join(content_types))
        archive.writestr("_rels/.rels", root_rels)
        archive.writestr("xl/workbook.xml", workbook)
        archive.writestr("xl/_rels/workbook.xml.rels", "".join(rels))
        archive.writestr("xl/styles.xml", styles)
        for i, table in enumerate(tables, start=1):
            archive.writestr(f"xl/worksheets/sheet{i}.xml", _sheet_xml(table))
    return buffer.getvalue()


def re_safe_sheet_name(name):
    cleaned = "".join("_" if ch in r"[]:*?/\\" else ch for ch in str(name))
    return cleaned[:31] or "Sheet"
