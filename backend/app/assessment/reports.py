"""Assessment report builder (one structure feeds UI, PDF, Excel and JSON)."""
import io
from xml.sax.saxutils import escape


def _kv(items):
    return {"type": "kv", "items": [[k, "—" if v in (None, "", []) else (", ".join(map(str, v)) if isinstance(v, list) else str(v))] for k, v in items]}


def _table(columns, rows):
    return {"type": "table", "columns": columns, "rows": [["—" if c in (None, "") else str(c) for c in r] for r in rows]}


def _list(items, empty="None recorded."):
    return {"type": "list", "items": [str(i) for i in items] or [empty]}


def _text(t):
    return {"type": "text", "text": t}


def build_report(run, app, program, answers, labels, records):
    a = run["agents"]
    disp, cloud, tech, gov, plat = a["disposition"], a["cloud"], a["technical"], a["governance"], a["platform"]
    av = lambda k: (answers.get(k) or {}).get("value")
    pv = {"azure": "Azure", "aws": "AWS", "gcp": "GCP"}
    pref = pv.get(cloud["preferred"], "No eligible provider")
    alt = pv.get(cloud["alternative"], "—")
    sel = plat["selected"] if plat else None
    alt_p = plat["alternative"] if plat else None
    db_line = "; ".join(f"{d['db_name']}: evaluate {', '.join(d['candidates'].get(cloud['preferred'], []) or ['suitable target'])} after compatibility assessment" for d in tech["database_compatibility"]) or "No database recorded."
    human = run.get("human_decision")
    S = []

    def sec(title, *blocks):
        S.append({"id": f"s{len(S) + 1}", "title": f"{len(S) + 1}. {title}", "blocks": list(blocks)})

    sec("Executive Summary",
        _kv([("PRIMARY RECOMMENDATION", f"{disp['primary']}" + (f" to {pref}" if disp["primary"] not in ("NEEDS_INFORMATION", "Retire", "Retain") and cloud["preferred"] else "")),
             ("TARGET PLATFORM", f"{sel['service']} — {sel['reason']}" if sel and disp["primary"] not in ("Retire", "Retain", "NEEDS_INFORMATION") else "Not applicable / not determined"),
             ("ALTERNATIVE", f"Disposition: {disp['alternative'] or '—'}; Cloud: {alt}; Platform: {alt_p['service'] if alt_p else '—'}"),
             ("DATABASE", db_line), ("RATIONALE", " ".join([disp["reasoning"]] + cloud["rationale"])),
             ("BLOCKERS", disp["blockers"] or ["None identified"]),
             ("COMPLETENESS", f"{run['completeness_pct']}%"), ("CONFIDENCE", f"{run['confidence']['level']} ({run['confidence'].get('basis', '')})"),
             ("HUMAN DECISION", f"{human['disposition']} / {human.get('cloud') or '—'} / {human.get('platform') or '—'} by {human['by_email']}: {human['justification']}" if human else "No architect override recorded"),
             ("STATUS", run["status"])]),
        _text("Scores are decision-support indicators, not approvals. Formal sponsor and architecture approval is outside Release 1."))
    sec("Application Overview", _kv([("Application", app["name"]), ("Application ID", app["app_code"]), ("Program", program["name"]),
                                    ("Description", av("description")), ("Current hosting", app.get("current_hosting")), ("Synthetic record", "Yes — SYNTHETIC demo data" if app.get("synthetic") else "No")]))
    sec("Business Context", _kv([(labels.get(k, k), av(k)) for k in ["business_capability", "business_unit", "business_owner", "business_criticality", "app_lifecycle", "user_population", "data_classification", "regulatory_requirements", "business_sla", "target_timeline"]]))
    sec("Current-State Architecture Summary", _kv([(labels.get(k, k), av(k)) for k in ["architecture_style", "app_type", "frontend_tech", "backend_tech", "middleware", "stateful", "deployment_approach"]]))
    sec("Existing Technology Stack", _kv([(labels.get(k, k), av(k)) for k in ["programming_language", "language_version", "framework", "framework_version", "runtime", "runtime_version", "operating_system", "os_version", "app_server", "web_server"]]))
    sec("Infrastructure Inventory", _table(["Server", "Environment", "OS", "vCPU", "Memory GB", "Storage GB", "Source"],
                                           [[s["server_name"], s["environment"], s["os"], s["vcpu"], s["memory_gb"], s["storage_gb"], s["source_type"]] for s in a["infrastructure"]["servers"]]),
        _kv([("Totals", f"{a['infrastructure']['totals']['vcpu']:g} vCPU, {a['infrastructure']['totals']['memory_gb']:g} GB RAM, {a['infrastructure']['totals']['storage_gb']:g} GB storage")]))
    sec("Database Assessment", _table(["Database", "Engine", "Candidates (preferred cloud)", "Status", "Concerns"],
                                      [[d["db_name"], d["engine"], ", ".join(d["candidates"].get(cloud["preferred"] or "azure", [])), d["compatibility_status"], "; ".join(d["concerns"])] for d in tech["database_compatibility"]]))
    deps = a["dependency"]
    sec("Application Dependencies", _table(["Name", "Direction", "Type", "Protocol/Port", "Criticality", "Cloud", "Classification"],
                                           [[d["name"], d["direction"], d["type"], f"{d['protocol'] or '?'}/{d['port'] or '?'}", d["criticality"], d["cloud"], d["classification"]] for d in deps["upstream"] + deps["downstream"]]),
        _list(deps["notes"], "No dependency notes."))
    sec("Network Assessment", _table(["Source", "Destination", "Direction", "Protocol", "Port", "Hybrid link"],
                                     [[n.get("source_system"), n.get("destination_system"), n.get("direction"), n.get("protocol"), n.get("port"), n.get("hybrid_link")] for n in records["network"]]))
    sec("Security Assessment", _kv([(labels.get(k, k), av(k)) for k in ["authn_mechanism", "identity_provider", "secrets_management", "encryption_at_rest", "encryption_in_transit", "tls_version", "sast", "dast", "siem_integration", "pii_phi_pci"]]),
        _list([f["title"] for f in tech["findings"] if f["category"] == "Security gap"], "No security gaps derived from answers."))
    sec("Operational Assessment", _kv([(labels.get(k, k), av(k)) for k in ["availability_target", "rpo", "rto", "dr_requirements", "monitoring_solution", "logging_solution", "patch_mgmt", "support_hours"]]))
    sec("Technical Compatibility", _table(["Severity", "Category", "Finding", "Detail"], [[f["severity"], f["category"], f["title"], f["detail"]] for f in tech["findings"]]))
    crit_rows = lambda s: [[c["criterion"], c["status"], c["note"]] for c in s["criteria"]]
    sec("Containerization Suitability", _kv([("Result", f"{tech['container_suitability']['status']} ({tech['container_suitability']['score']})")]), _table(["Criterion", "Status", "Note"], crit_rows(tech["container_suitability"])))
    sec("Kubernetes Suitability", _kv([("Result", f"{tech['kubernetes_suitability']['status']} ({tech['kubernetes_suitability']['score']})")]), _table(["Criterion", "Status", "Note"], crit_rows(tech["kubernetes_suitability"])))
    sec("PaaS Suitability", _table(["Provider", "Status", "Score"], [[pv[p], s["status"], s["score"]] for p, s in tech["app_paas_suitability"].items()]))
    sec("Modernization Opportunities", _kv([("Modernization complexity", tech["modernization_complexity"]), ("Disposition scores", ", ".join(f"{k}: {v}" for k, v in disp["scores"].items()))]))
    sec("Migration Disposition", _kv([("Recommended", disp["primary"]), ("Alternative", disp["alternative"]), ("Reasoning", disp["reasoning"]), ("Complexity", disp["complexity"]),
                                     ("Effort category", disp["effort_category"]), ("Business considerations", disp["business_considerations"]), ("Required decisions", disp["required_decisions"])]),
        _table(["Disposition", "Score", "Criteria met"], [[r, disp["scores"][r], "; ".join(c["criterion"] for c in crit if c["status"] == "met")] for r, crit in disp["matrix"].items()]))
    sec("Cloud Provider Recommendation", _kv([("Preferred", pref), ("Alternative", alt), ("Rationale", cloud["rationale"]), ("Validations required", cloud["validations_required"])]),
        _table(["Provider", "Eligible", "Overall", "Technical", "Affinity", "Platform", "Business", "Hard policy"],
               [[r["label"], "Yes" if r["eligible"] else "No", r["overall_score"]] + [f["score"] for f in r["factors"][1:]] + ["; ".join(r["hard_policy"]) or "—"] for r in cloud["providers"].values()]))
    sec("Target Platform Recommendation", _table(["Rank", "Platform", "Status", "Eligible", "Reason"],
                                                 [[e["rank"], e["service"], e["status"], "Yes" if e["eligible"] else "No", e["reason"]] for e in (plat["evaluated"] if plat else [])]))
    sec("CAF/WAF Assessment", _table(["Pillar", "Status", "Gaps", "Reference"], [[p["pillar"], p["status"], "; ".join(p["gaps"]), p["framework_reference"]] for p in gov.get("pillars", [])]),
        _text(gov.get("disclaimer") or gov.get("note", "")))
    sec("Risks and Constraints", _list([f"[{f['severity'].upper()}] {f['title']}" for f in tech["findings"]] + cloud["constraints"]))
    sec("Migration Prerequisites", _list(disp["prerequisites"]))
    sec("Missing Information", _list([m["label"] for m in disp["missing_information"]] + [f"Conflict: {c['label']}" for c in a["discovery"]["conflicts"]], "No mandatory information missing."))
    sec("Assumptions", _list(disp["assumptions"]))
    sec("Alternative Solutions", _kv([("Alternative disposition", disp["alternative"]), ("Alternative cloud", alt), ("Alternative platform", alt_p["service"] if alt_p else None)]))
    ev = []
    for k, ans in answers.items():
        for e in ans.get("evidence", []):
            ev.append([labels.get(k, k), str(ans.get("value")), ans.get("source_type"), ans.get("validation_status"), e.get("document_name"), e.get("location")])
    sec("Supporting Evidence", _table(["Field", "Value", "Source type", "Validation", "Document", "Location"], ev))
    return {"title": f"Application Assessment Report — {app['name']}", "application": app["name"], "app_code": app["app_code"],
            "program": program["name"], "version": run["version"], "generated_at": run["created_at"], "engine": run["engine"],
            "synthetic": bool(app.get("synthetic")), "sections": S}


def report_pdf(report) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
    buf = io.BytesIO()
    st = getSampleStyleSheet()
    small = st["BodyText"].clone("small", fontSize=7.5, leading=9)
    P = lambda t, s=small: Paragraph(escape(str(t)), s)
    story = [Paragraph(escape(report["title"]), st["Title"]),
             P(f"Program: {report['program']} · Version {report['version']} · Generated {report['generated_at'][:19]} · {report['engine']}", st["BodyText"])]
    if report["synthetic"]:
        story.append(P("SYNTHETIC DEMO DATA — not real customer information", st["Heading4"]))
    for i, s in enumerate(report["sections"]):
        story.append(Paragraph(escape(s["title"]), st["Heading2"]))
        for b in s["blocks"]:
            if b["type"] == "kv":
                t = Table([[P(k), P(v)] for k, v in b["items"]], colWidths=[130, 380])
                t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey), ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EFF6FF")), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
                story.append(t)
            elif b["type"] == "table":
                if not b["rows"]:
                    story.append(P("No records."))
                    continue
                w = 510 / len(b["columns"])
                t = Table([[P(c) for c in b["columns"]]] + [[P(c) for c in r] for r in b["rows"]], colWidths=[w] * len(b["columns"]), repeatRows=1)
                t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E40AF")),
                                       ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
                story.append(t)
            elif b["type"] == "list":
                story += [P(f"• {x}") for x in b["items"]]
            else:
                story.append(P(b["text"]))
            story.append(Spacer(1, 4))
        if i == 0:
            story.append(PageBreak())
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=40, rightMargin=40, topMargin=36, bottomMargin=36, title=report["title"]).build(story)
    return buf.getvalue()


def report_xlsx(report) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    ws.append([report["title"]])
    ws.append(["Program", report["program"], "Version", report["version"], "Synthetic", "Yes" if report["synthetic"] else "No"])
    for s in report["sections"]:
        sh = wb.create_sheet(s["title"][:31].replace("/", "-"))
        sh.append([s["title"]])
        sh["A1"].font = Font(bold=True, size=12)
        for b in s["blocks"]:
            if b["type"] == "kv":
                for k, v in b["items"]:
                    sh.append([k, v])
            elif b["type"] == "table":
                sh.append(b["columns"])
                for c in sh[sh.max_row]:
                    c.font = Font(bold=True, color="FFFFFF")
                    c.fill = PatternFill("solid", fgColor="1E40AF")
                for r in b["rows"]:
                    sh.append(r)
            elif b["type"] == "list":
                for x in b["items"]:
                    sh.append([x])
            else:
                sh.append([b["text"]])
            sh.append([])
        sh.column_dimensions["A"].width = 38
        sh.column_dimensions["B"].width = 70
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()
