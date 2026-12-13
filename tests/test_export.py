"""Tests for normalized `data.json` export and grade summary computation."""

from __future__ import annotations

import json
from pathlib import Path

from edookit_client.export import (
    build_dashboard_payload,
    compute_subject_averages,
    export_web_data,
    load_cached_messages_map,
)


def test_compute_subject_averages_weights_and_non_numeric() -> None:
    grades_data = {
        "term": "1. pololetí 26/27",
        "subjects": [
            {
                "course_id": 10,
                "name": "Matematika",
                "code": "M - 3.B",
                "teacher": "Mgr. Nováková",
                "attendance_percent": 92.0,
            }
        ],
        "grades": [
            {"id": 1, "mark": "1", "weight": 1.0, "course_id": 10},
            {"id": 2, "mark": "3", "weight": 2.0, "course_id": 10},
            {"id": 3, "mark": "N", "weight": 1.0, "course_id": 10},
        ],
    }
    summaries = compute_subject_averages(grades_data)
    assert len(summaries) == 1
    assert summaries[0]["average"] == 2.33
    assert summaries[0]["marks"] == ["1", "3", "N"]


def test_build_and_export_dashboard_payload(tmp_path: Path) -> None:
    messages_dir = tmp_path / "messages"
    web_dir = tmp_path / "web"
    messages_dir.mkdir()

    (messages_dir / "101.json").write_text(
        json.dumps(
            {
                "id": 101,
                "subject": "Výlet",
                "sender": "Mgr. Nováková",
                "recipients": "Rodiče 3.B",
                "sent": "2026-11-29T14:30:00+01:00",
                "body": [{"tag": "p", "children": [{"text": "Ahoj"}]}],
                "body_text": "Ahoj",
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    loaded = load_cached_messages_map(messages_dir)
    assert 101 in loaded

    snapshot = {
        "synced_at": "2026-12-01T07:30:00+01:00",
        "school": "example-school",
        "base_url": "https://example-school.edookit.net",
        "timetable": {"periods": [], "lessons": []},
        "events": [{"id": "ev-100", "title": "Mikulášská", "start": "2026-12-04", "end": "2026-12-04"}],
        "homework": [],
        "exams": [],
        "inbox": [{"id": 101, "subject": "Výlet", "sender": "Mgr. Nováková", "sent": "2026-11-29T14:30:00+01:00", "preview": "Ahoj", "unread": False}],
        "payments": None,
        "grades": None,
        "errors": {},
    }

    payload = build_dashboard_payload(
        snapshot,
        messages_dir,
        snapshot["events"],
        event_links={"ev-100": [{"message_id": 101, "subject": "Výlet", "sender": "Mgr. Nováková", "sent": "2026-11-29T14:30:00+01:00", "score": 5.0, "reasons": ["text"]}]},
        weather={"city": "Praha", "open_meteo": None, "alojz": None, "errors": {}},
        timetable_history={
            "periods": [{"number": 1, "start": "08:00:00", "end": "08:45:00"}],
            "lessons": [
                {
                    "start": "2026-11-24T08:00:00+01:00",
                    "end": "2026-11-24T08:45:00+01:00",
                    "subject": "Matematika",
                    "note": "Násobilka",
                }
            ],
            "retention_days": 730,
        },
        inbox_history=[
            {
                "id": 101,
                "subject": "Výlet",
                "sender": "Mgr. Nováková",
                "sent": "2026-11-29T14:30:00+01:00",
                "preview": "Ahoj",
                "unread": False,
                "archived": True,
            }
        ],
        school_name="ZŠ Ukázková",
        family_calendar={
            "fetched_at": "2026-12-01T07:30:00+01:00",
            "name": "Rodinný kalendář",
            "events": [
                {
                    "id": "family-1",
                    "title": "Zubař",
                    "start": "2026-12-02T14:00:00+01:00",
                    "end": "2026-12-02T15:00:00+01:00",
                    "all_day": False,
                }
            ],
            "error": None,
        },
    )

    assert payload["schema_version"] == 1
    assert payload["school"] == "example-school"
    assert payload["school_name"] == "ZŠ Ukázková"
    assert payload["family_calendar"]["name"] == "Rodinný kalendář"
    assert payload["family_calendar"]["events"][0]["title"] == "Zubař"
    assert payload["messages"]["101"]["body_text"] == "Ahoj"
    assert payload["event_links"]["ev-100"][0]["message_id"] == 101
    assert payload["timetable_history"]["lessons"][0]["note"] == "Násobilka"
    assert payload["timetable_history"]["retention_days"] == 730
    assert payload["inbox"][0]["archived"] is True

    out = export_web_data(payload, web_dir)
    assert out == web_dir / "data.json"
    parsed = json.loads(out.read_text(encoding="utf-8"))
    assert parsed["school"] == "example-school"
    assert parsed["school_name"] == "ZŠ Ukázková"
    assert parsed["weather"]["city"] == "Praha"
    assert parsed["timetable_history"]["lessons"][0]["note"] == "Násobilka"
