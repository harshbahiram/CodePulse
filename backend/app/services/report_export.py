import csv
import io
import json
from xml.sax.saxutils import escape

from fastapi.encoders import jsonable_encoder
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.services.recommendation_context import clean


def export_data(report, findings, recommendations):
    scan = report["scan"]
    snap = report["snapshot"]
    retrieval = report["analyzers"]["retrieval"]["result"]
    summaries = [r.details for r in recommendations if r.kind == "summary"]
    summary = []
    if summaries:
        summary = [clean(i["observation"], 600) for i in summaries[0]["summary"]["observations"]]
    return {
        "schema_version": scan["report_version"], "scan_id": scan["id"], "status": scan["status"],
        "repository": clean(scan["repository"]), "branch": clean(snap["branch"]["name"]),
        "commit": snap["commit"]["sha"], "completed_at": jsonable_encoder(scan["finished_at"]),
        "elapsed_seconds": scan["elapsed_seconds"], "executive_summary": summary,
        "scores": {name: {k: a.get(k) for k in ("status", "score", "grade")}
                   for name, a in report["assessments"].items()},
        "severity_distribution": report["severity_counts"],
        "coverage": {k: retrieval[k] for k in ("eligible_files", "downloaded_files", "failed_files",
                                                "skipped_files", "limit_reached", "tree_truncated")},
        "analyzer_status": {k: a["status"] for k, a in report["analyzers"].items()},
        "limitations": ["Static analysis reflects the retrieved snapshot and configured checks."]
            + [f"{k} analysis was {a['status']}." for k, a in report["analyzers"].items()
               if a["status"] != "success"],
        "findings": [{"fingerprint": f["fingerprint"], "rule": f["rule_id"], "category": f["category"],
                      "severity": f["severity"], "confidence": f["confidence"],
                      "path": clean(f["location"]["file_path"], 4096), "line": f["location"]["start_line"],
                      "title": clean(f["title"]), "recommendation": clean(f["recommendation"], 1500)}
                     for f in findings],
        "suggestions": [{"fingerprint": r.fingerprint, "solution": clean(r.details["solution"], 1500),
                         "verification": [clean(s, 500) for s in r.details["verification_steps"]]}
                        for r in recommendations if r.kind == "fix"],
    }


def csv_bytes(data):
    fields = ["fingerprint", "rule", "category", "severity", "confidence", "path", "line", "title", "recommendation"]
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    writer.writerow(fields)
    for f in data["findings"]:
        cells = [str(f[k]) for k in fields]
        writer.writerow(["'" + c if c.lstrip().startswith(("=", "+", "-", "@")) else c for c in cells])
    return out.getvalue().encode("utf-8-sig")


def pdf_bytes(data):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, title="CodePulse repository audit",
                            leftMargin=44, rightMargin=44, topMargin=55, bottomMargin=48)
    navy, teal = colors.HexColor("#162E44"), colors.HexColor("#006E69")
    styles = {
        "title": ParagraphStyle("Audit title", fontName="Helvetica-Bold", fontSize=24, leading=29,
                                textColor=navy, spaceAfter=9),
        "heading": ParagraphStyle("Section", fontName="Helvetica-Bold", fontSize=13, leading=17,
                                  textColor=teal, spaceBefore=14, spaceAfter=5, keepWithNext=True),
        "body": ParagraphStyle("Body", fontName="Helvetica", fontSize=10, leading=14, textColor=navy,
                               spaceAfter=4),
    }
    def p(value, style="body"):
        return Paragraph(escape(str(value)), styles[style])
    story = [p(data["repository"], "title"), p(f"Repository audit  |  {data['status'].title()}"),
             p(f"Branch {data['branch']}  |  Commit {data['commit']}"),
             p(f"Scan {data['scan_id']}  |  Schema {data['schema_version']}"),
             p("Executive summary", "heading")]
    totals = data["severity_distribution"]
    count = len(data["findings"])
    story.append(p(f"{count} {'finding' if count == 1 else 'findings'}. " + ", ".join(
        f"{n} {level}" for level, n in totals.items()) if totals else "No findings reported."))
    story.extend(p(line) for line in data["executive_summary"])
    story.append(p("Assessments", "heading"))
    rows = [["Category", "Score", "Grade", "Coverage"]]
    for name, a in data["scores"].items():
        rows.append([name.replace("_", " ").title(), str(a["score"]) if a["score"] is not None else "-",
                     a["grade"] or "-", a["status"]])
    table = Table(rows, colWidths=[170, 84, 80, 150], hAlign="LEFT", repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), navy),
                               ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                               ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                               ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#ECF4F3")]),
                               ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    story.extend([table, p("Coverage and limitations", "heading"),
                  p(f"Retrieved {data['coverage']['downloaded_files']} of {data['coverage']['eligible_files']} eligible files.")])
    story.extend(p(line) for line in data["limitations"])
    if data["findings"]:
        story.append(p("Findings and recommendations", "heading"))
    for f in data["findings"][:100]:
        story.extend([p(f"{f['rule']}   {f['severity'].upper()}   {f['title']}"),
                      p(f"{f['path']}  (line {f['line']})"), p(f["recommendation"]), Spacer(1, 6)])
    if len(data["findings"]) > 100:
        story.append(p("The PDF lists the first 100 findings by severity. JSON and CSV include every retained finding."))
    if data["suggestions"]:
        story.append(p("AI suggestions requiring verification", "heading"))
        for item in data["suggestions"]:
            story.append(p(item["solution"]))
            story.extend(p(v) for v in item["verification"])
    def frame(canvas, doc):
        canvas.setFillColor(teal)
        canvas.rect(0, A4[1]-9, A4[0], 9, fill=True, stroke=False)
        canvas.setFont("Helvetica-Bold", 9)
        canvas.drawString(44, A4[1]-34, "CodePulse")
        canvas.setFillColor(navy)
        canvas.setFont("Helvetica", 8)
        canvas.drawRightString(A4[0]-44, 25, f"Repository audit   /   {doc.page}")
    doc.build(story, onFirstPage=frame, onLaterPages=frame)
    return buffer.getvalue()


def render_export(data, format):
    if format == "csv":
        return csv_bytes(data), "text/csv"
    if format == "pdf":
        return pdf_bytes(data), "application/pdf"
    return json.dumps(data, ensure_ascii=False, indent=2).encode(), "application/json"
