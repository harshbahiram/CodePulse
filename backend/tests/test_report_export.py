import csv
import io
import json

from pypdf import PdfReader

from app.services.report_export import export_data, render_export
from test_recommendation_context import finding


def sample():
    report = {"scan": {"id": "s123", "repository": "example/audit", "status": "partial",
                        "report_version": "1.0", "finished_at": None, "elapsed_seconds": 1},
              "snapshot": {"branch": {"name": "main"}, "commit": {"sha": "a"*40}},
              "assessments": {"code_quality": {"status": "provisional", "score": 87, "grade": "B"}},
              "analyzers": {"retrieval": {"status": "partial", "result": {
                  "eligible_files": 5, "downloaded_files": 4, "failed_files": 1, "skipped_files": 0,
                  "limit_reached": False, "tree_truncated": False}}},
              "severity_counts": {"medium": 1}}
    f = finding("=unsafe.py", title="Review nested computation").model_dump(mode="json")
    f["evidence"] = [{"description": "private-fixture-value"}]
    return export_data(report, [f], [])


def test_all_export_formats():
    data = sample()
    body, _ = render_export(data, "json")
    assert "private-fixture-value" not in body.decode()
    assert json.loads(body)["scores"]["code_quality"]["status"] == "provisional"
    body, _ = render_export(data, "csv")
    rows = list(csv.DictReader(io.StringIO(body.decode("utf-8-sig"))))
    assert rows[0]["path"] == "'=unsafe.py"
    body, _ = render_export(data, "pdf")
    page = PdfReader(io.BytesIO(body)).pages[0].extract_text()
    for text in ["example/audit", "provisional", "87", "CQ-001", "Coverage and limitations"]:
        assert text in page


def test_pdf_paginating_large_repository():
    data = sample()
    data["findings"] *= 130
    pdf, _ = render_export(data, "pdf")
    pages = PdfReader(io.BytesIO(pdf)).pages
    assert len(pages) > 1
    assert "first 100" in pages[-1].extract_text()
