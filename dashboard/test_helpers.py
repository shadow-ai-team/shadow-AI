"""Tests for dashboard/helpers.py. Run from the repo root:

    python -m pytest dashboard/test_helpers.py -q
"""
from datetime import date

from pathlib import Path

from helpers import (
    all_categories, apply_filters, category_counts, incidents_frame,
    parse_mapping, per_day_by_action, report_markdown, report_summary, tool_counts,
)

RECORDS = [
    {"id": 1, "timestamp": "2026-12-01T10:00:00Z", "user_id": "u1", "device_id": "d1",
     "ai_tool": "chatgpt.com", "tool_status": "approved", "categories": ["PAN", "EMAIL"],
     "sensitivity_score": 0.5, "action": "redacted", "reason_code": None},
    {"id": 2, "timestamp": "2026-12-02T10:00:00Z", "user_id": "u1", "device_id": "d1",
     "ai_tool": "perplexity.ai", "tool_status": "unapproved", "categories": ["AWS_KEY"],
     "sensitivity_score": 0.9, "action": "blocked", "reason_code": None},
    {"id": 3, "timestamp": "2026-12-02T23:30:00Z", "user_id": "u2", "device_id": "d2",
     "ai_tool": "chatgpt.com", "tool_status": "approved", "categories": ["PAN"],
     "sensitivity_score": 0.4, "action": "overridden", "reason_code": "business_need"},
]


def frame():
    return incidents_frame(RECORDS)


def ids(df):
    return sorted(int(i) for i in df["id"])


def test_no_filters_keeps_everything():
    assert ids(apply_filters(frame())) == [1, 2, 3]


def test_filter_by_tool_category_action():
    df = frame()
    assert ids(apply_filters(df, tools=["chatgpt.com"])) == [1, 3]
    assert ids(apply_filters(df, categories=["PAN"])) == [1, 3]       # any chosen category
    assert ids(apply_filters(df, categories=["EMAIL", "AWS_KEY"])) == [1, 2]
    assert ids(apply_filters(df, actions=["blocked"])) == [2]
    assert ids(apply_filters(df, tools=["chatgpt.com"], categories=["EMAIL"])) == [1]


def test_date_range_is_inclusive():
    df = frame()
    assert ids(apply_filters(df, start=date(2026, 12, 2))) == [2, 3]
    assert ids(apply_filters(df, end=date(2026, 12, 1))) == [1]
    assert ids(apply_filters(df, start=date(2026, 12, 2), end=date(2026, 12, 2))) == [2, 3]


def test_counts():
    df = frame()
    assert all_categories(df) == ["AWS_KEY", "EMAIL", "PAN"]
    cc = category_counts(df).set_index("category")["count"].to_dict()
    assert cc == {"PAN": 2, "EMAIL": 1, "AWS_KEY": 1}
    tc = tool_counts(df).set_index("ai_tool")["incidents"].to_dict()
    assert tc == {"chatgpt.com": 2, "perplexity.ai": 1}
    daily = per_day_by_action(df)
    assert int(daily["incidents"].sum()) == 3


def test_empty_input_does_not_crash():
    df = incidents_frame([])
    assert df.empty
    assert apply_filters(df, tools=["x"]).empty
    assert all_categories(df) == []
    assert category_counts(df).empty
    assert per_day_by_action(df).empty


MAPPING_FILE = Path(__file__).resolve().parent.parent / "docs" / "compliance_mapping.md"


def test_parse_mapping_reads_the_real_doc():
    mapping = parse_mapping(MAPPING_FILE.read_text(encoding="utf-8"))
    assert len(mapping) >= 20                              # 23 features at time of writing
    assert list(mapping.columns) == ["#", "Feature", "LLM02", "NIST", "DPDP", "Evidence"]
    assert "**" not in "".join(mapping["Feature"])
    assert mapping["Evidence"].str.len().min() > 0         # every row has evidence


def test_parse_mapping_skips_other_tables():
    text = "| Group | Precision |\n| --- | --- |\n| 1 | A | B | C | D | E |\n| x | 1 | 2 | 3 | 4 | 5 |"
    assert len(parse_mapping(text)) == 1


def test_report_summary_and_markdown():
    s = report_summary(frame())
    assert s["total"] == 3 and s["users"] == 2 and s["devices"] == 2
    assert s["by_action"] == {"redacted": 1, "blocked": 1, "overridden": 1}
    assert s["unapproved_tool_incidents"] == 1
    md = report_markdown(s, parse_mapping("| 1 | A | B | C | D | E |"), "2026-12-01", "2026-12-02")
    assert "Incidents: 3" in md and "| 1 | A | B | C | D | E |" in md
    empty = report_summary(incidents_frame([]))
    assert empty["total"] == 0 and "Incidents: 0" in report_markdown(empty, parse_mapping(""), "a", "b")