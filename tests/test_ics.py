"""Tests for deterministic RFC 5545 .ics generation."""

from __future__ import annotations

from edookit_client.ics import escape_ics_text, fold_ics_line, generate_ics


def test_escape_and_fold_ics_text() -> None:
    escaped = escape_ics_text("Matematika, str. 5; cvičení\\1\nPřinést sešit")
    assert escaped == "Matematika\\, str. 5\\; cvičení\\\\1\\nPřinést sešit"

    long_line = "SUMMARY:" + ("Český jazyk " * 12)
    folded = fold_ics_line(long_line)
    parts = folded.split("\r\n")
    assert len(parts) > 1
    assert all(len(part.encode("utf-8")) <= 75 for part in parts)
    assert all(part.startswith(" ") for part in parts[1:])


def test_generate_ics_all_day_and_timed_events() -> None:
    snapshot = {
        "school": "example-school",
        "synced_at": "2026-11-30T18:00:00+01:00",
        "timetable": {
            "lessons": [
                {
                    "start": "2026-12-01T08:00:00+01:00",
                    "end": "2026-12-01T08:45:00+01:00",
                    "subject": "Matematika",
                    "teacher": "Mgr. Nováková",
                    "room": "104",
                    "group": None,
                    "is_changed": True,
                    "is_cancelled": False,
                    "note": "Suplování",
                }
            ]
        },
        "events": [
            {
                "id": "ev-1",
                "title": "Ředitelské volno",
                "start": "2026-12-03",
                "end": "2026-12-04",
                "description": "Škola uzavřena",
                "created_by": "Ředitel",
            },
            {
                "id": "ev-2",
                "title": "Třídní schůzky",
                "start": "2026-12-05T17:00:00+01:00",
                "end": "2026-12-05T18:30:00+01:00",
                "description": None,
                "created_by": None,
            },
        ],
        "exams": [
            {
                "id": 42,
                "title": "Vyjmenovaná slova",
                "start": "2026-12-02T09:00:00+01:00",
                "end": "2026-12-02T09:45:00+01:00",
                "subject": "Český jazyk",
                "kind": "Malá písemka",
                "teacher": "Mgr. Svoboda",
                "description": "Opakování po B",
            }
        ],
        "homework": [
            {
                "id": 77,
                "title": "Pracovní sešit str. 12",
                "text": "Cvičení 1 a 2",
                "done": False,
                "due": "2026-12-02T08:00:00+01:00",
                "subject": "Matematika",
                "teacher": "Mgr. Nováková",
            },
            {
                "id": 78,
                "title": "Bez termínu",
                "text": "Číst knihu",
                "done": False,
                "due": None,
                "subject": "Český jazyk",
                "teacher": None,
            },
        ],
    }

    ics = generate_ics(snapshot)
    assert "\r\n" in ics
    assert "BEGIN:VCALENDAR\r\n" in ics
    assert "END:VCALENDAR\r\n" in ics
    assert "UID:edookit-lesson-20261201T070000Z-0@example-school" in ics
    assert "SUMMARY:Matematika (ZMĚNA)" in ics
    # All-day event 2026-12-03..2026-12-04 inclusive -> DTEND 20261205 exclusive
    assert "UID:edookit-event-ev-1@example-school" in ics
    assert "DTSTART;VALUE=DATE:20261203" in ics
    assert "DTEND;VALUE=DATE:20261205" in ics
    assert "UID:edookit-event-ev-2@example-school" in ics
    assert "DTSTART:20261205T160000Z" in ics
    assert "UID:edookit-exam-42@example-school" in ics
    assert "SUMMARY:[Malá písemka] Vyjmenovaná slova" in ics
    assert "UID:edookit-homework-77@example-school" in ics
    assert "UID:edookit-homework-78@example-school" not in ics


def test_generate_ics_includes_event_url_and_source_message_links() -> None:
    snapshot = {
        "school": "example-school",
        "base_url": "https://example-school.edookit.net",
        "synced_at": "2026-11-30T18:00:00+01:00",
        "timetable": {"lessons": []},
        "events": [
            {
                "id": "ev-100",
                "title": "Mikulášská nadílka",
                "start": "2026-12-04T08:00:00+01:00",
                "end": "2026-12-04T11:40:00+01:00",
                "description": None,
                "created_by": "Jan Pokorný",
            }
        ],
        "exams": [],
        "homework": [],
    }
    links = {
        "ev-100": [
            {
                "message_id": 9001,
                "subject": "Mikulášská info",
                "sent": "2026-11-28T10:00:00+01:00",
            }
        ]
    }
    ics = generate_ics(snapshot, event_links=links)
    unfolded = ics.replace("\r\n ", "")
    assert "URL:https://example-school.edookit.net/timetable/detail?event=ev-100" in unfolded
    assert "Zdrojová zpráva: Mikulášská info (2026-11-28\\, ID 9001)" in unfolded

