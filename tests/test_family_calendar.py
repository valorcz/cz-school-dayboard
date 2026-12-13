"""Tests for family Google iCal (.ics) parsing, caching, and secret redaction."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from edookit_client.family_calendar import (
    load_family_calendar,
    merge_and_save_family_calendar,
    parse_family_ics,
    redact_secret_url,
)


def test_parse_family_ics_all_day_timed_recurrence_and_cancelled() -> None:
    ics = """BEGIN:VCALENDAR
VERSION:2.0
X-WR-CALNAME:Rodina Novákovi
BEGIN:VEVENT
UID:all-day-1
DTSTART;VALUE=DATE:20261205
DTEND;VALUE=DATE:20261207
SUMMARY:Víkend na horách
LOCATION:Krkonoše
END:VEVENT
BEGIN:VEVENT
UID:timed-utc
DTSTART:20261202T140000Z
DTEND:20261202T153000Z
SUMMARY:Zubař
DESCRIPTION:Preventivní prohlídka
LOCATION:Poliklinika
END:VEVENT
BEGIN:VEVENT
UID:weekly-piano
DTSTART;TZID=Europe/Prague:20261201T160000
DTEND;TZID=Europe/Prague:20261201T170000
RRULE:FREQ=WEEKLY;COUNT=3
EXDATE;TZID=Europe/Prague:20261208T160000
SUMMARY:Klavír
END:VEVENT
BEGIN:VEVENT
UID:weekly-piano
RECURRENCE-ID;TZID=Europe/Prague:20261215T160000
DTSTART;TZID=Europe/Prague:20261215T173000
DTEND;TZID=Europe/Prague:20261215T183000
SUMMARY:Klavír (posunuto)
END:VEVENT
BEGIN:VEVENT
UID:cancelled-1
DTSTART:20261204T100000Z
DTEND:20261204T110000Z
STATUS:CANCELLED
SUMMARY:Zrušená schůzka
END:VEVENT
END:VCALENDAR
"""
    cal_name, events = parse_family_ics(
        ics,
        reference_date=date(2026, 12, 2),
        past_days=10,
        future_days=30,
    )
    assert cal_name == "Rodina Novákovi"
    titles = [e["title"] for e in events]
    assert "Zrušená schůzka" not in titles

    by_title = {e["title"]: e for e in events}
    # All-day DTEND 20261207 exclusive -> inclusive 2026-12-06
    all_day = by_title["Víkend na horách"]
    assert all_day["all_day"] is True
    assert all_day["start"] == "2026-12-05"
    assert all_day["end"] == "2026-12-06"
    assert all_day["location"] == "Krkonoše"
    assert all_day["source"] == "family"

    # UTC 14:00Z -> Prague 15:00+01:00
    dentist = by_title["Zubař"]
    assert dentist["all_day"] is False
    assert dentist["start"] == "2026-12-02T15:00:00+01:00"
    assert dentist["end"] == "2026-12-02T16:30:00+01:00"
    assert dentist["description"] == "Preventivní prohlídka"

    # Weekly recurrence: Dec 1 kept, Dec 8 excluded via EXDATE, Dec 15 overridden via RECURRENCE-ID
    piano_starts = sorted(
        e["start"] for e in events if e["title"].startswith("Klavír")
    )
    assert piano_starts == [
        "2026-12-01T16:00:00+01:00",
        "2026-12-15T17:30:00+01:00",
    ]
    assert "Klavír (posunuto)" in by_title


def test_redact_secret_url_removes_token_and_path() -> None:
    secret = "https://calendar.google.com/calendar/ical/abc%40group.calendar.google.com/private-deadbeef1234/basic.ics?foo=bar"
    msg = f"ClientConnectorError: failed requesting {secret} with path /calendar/ical/abc%40group.calendar.google.com/private-deadbeef1234/basic.ics"
    redacted = redact_secret_url(msg, secret)
    assert "deadbeef1234" not in redacted
    assert "foo=bar" not in redacted
    assert "[REDACTED" in redacted


def test_merge_and_save_family_calendar_preserves_cached_events_on_failure(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    first = {
        "fetched_at": "2026-12-02T08:00:00+01:00",
        "name": "Rodina",
        "events": [
            {
                "id": "family-1",
                "title": "Návštěva",
                "start": "2026-12-03",
                "end": "2026-12-03",
                "all_day": True,
            }
        ],
        "error": None,
    }
    saved = merge_and_save_family_calendar(data_dir, first)
    assert saved is not None
    assert len(saved["events"]) == 1

    failed = {
        "fetched_at": "2026-12-02T09:00:00+01:00",
        "name": "Rodina",
        "events": None,
        "error": "TimeoutError: timed out",
    }
    preserved = merge_and_save_family_calendar(data_dir, failed)
    assert preserved is not None
    assert len(preserved["events"]) == 1
    assert preserved["events"][0]["title"] == "Návštěva"
    assert preserved["error"] == "TimeoutError: timed out"
    assert load_family_calendar(data_dir) == preserved
