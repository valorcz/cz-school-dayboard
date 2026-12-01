"""Tests for portal collector resilience, unread protection, and message caching."""

from __future__ import annotations

import asyncio
import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from pyedookit import (
    EdookitConnectionError,
    Exam,
    Grades,
    Homework,
    Lesson,
    Message,
    MessageSummary,
    PORTAL_TZ,
    ParseError,
    Payments,
    Period,
    SchoolEvent,
    TimetableWeek,
)

import pytest

from edookit_client import sync as sync_mod
from edookit_client.config import Config
from edookit_client.sync import (
    collect_portal_data,
    load_timetable_history,
    merge_and_save_weather,
    merge_events_history,
    merge_inbox_history,
    merge_timetable_history,
    sync_portal,
)
from edookit_client.weather import load_weather, save_weather


class _FakeClient:
    def __init__(self, *, fail_events: bool = False) -> None:
        self.fail_events = fail_events
        self.fetched_messages: list[int] = []

    async def get_timetable_week(self, week_offset: int = 0) -> TimetableWeek:
        return TimetableWeek(
            lessons=[
                Lesson(
                    start=datetime(2026, 12, 1, 8, 0, tzinfo=PORTAL_TZ),
                    end=datetime(2026, 12, 1, 8, 45, tzinfo=PORTAL_TZ),
                    subject="Matematika",
                )
            ],
            periods=[Period(number=1, start=datetime(2026, 12, 1, 8, 0).time(), end=datetime(2026, 12, 1, 8, 45).time())],
        )

    async def get_events(self) -> list[SchoolEvent]:
        if self.fail_events:
            raise ParseError("unexpected markup")
        return []

    async def get_homework(self) -> list[Homework]:
        return []

    async def get_exams(self) -> list[Exam]:
        return []

    async def get_inbox(self) -> list[MessageSummary]:
        return [
            MessageSummary(
                id=3,
                subject="Unread msg",
                sender="Teacher",
                sent=datetime(2026, 11, 30, 12, 0, tzinfo=PORTAL_TZ),
                preview="Do not mark read",
                unread=True,
            ),
            MessageSummary(
                id=2,
                subject="Already cached",
                sender="Teacher",
                sent=datetime(2026, 11, 29, 12, 0, tzinfo=PORTAL_TZ),
                preview="Cached preview",
                unread=False,
            ),
            MessageSummary(
                id=1,
                subject="Read uncached",
                sender="Teacher",
                sent=datetime(2026, 11, 28, 12, 0, tzinfo=PORTAL_TZ),
                preview="Fetch me",
                unread=False,
            ),
        ]

    async def get_payments(self) -> Payments:
        return Payments(
            paid=Decimal("0"),
            remaining=Decimal("0"),
            overpaid=Decimal("0"),
            currency="Kč",
            requests=[],
        )

    async def get_grades(self) -> Grades:
        return Grades(term="1. pololetí", grades=[], subjects=[])

    async def get_message(self, message_id: int) -> Message:
        self.fetched_messages.append(message_id)
        return Message(
            id=message_id,
            subject=f"Subject {message_id}",
            sender="Teacher",
            recipients="Parent",
            sent=datetime(2026, 11, 28, 12, 0, tzinfo=PORTAL_TZ),
            body=[{"tag": "p", "children": [{"text": "Body"}]}],
            body_text="Body",
        )


def test_collect_resilience_and_unread_protection(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    messages_dir = data_dir / "messages"
    messages_dir.mkdir(parents=True)
    (messages_dir / "2.json").write_text(json.dumps({"id": 2, "body_text": "cached"}), encoding="utf-8")

    cfg = Config(
        school="example-school",
        base_url="https://example-school.edookit.net",
        login="parent@example.com",
        password="pw",
        data_dir=data_dir,
        session_file=tmp_path / ".local" / "session.json",
    )
    fake = _FakeClient(fail_events=True)

    snapshot = asyncio.run(
        collect_portal_data(
            fake,  # type: ignore[arg-type]
            config=cfg,
            http=None,  # type: ignore[arg-type]
            used_cached=False,
            max_messages=10,
            include_unread=False,
        )
    )

    assert "events" in snapshot["errors"]
    assert "ParseError" in snapshot["errors"]["events"]
    assert len(snapshot["timetable"]["lessons"]) == 1
    # Unread ID 3 was skipped, cached ID 2 was not re-fetched, only ID 1 was fetched
    assert fake.fetched_messages == [1]
    assert snapshot["fetched_message_ids"] == [1]
    assert (messages_dir / "1.json").exists()


def test_collect_includes_unread_when_opted_in(tmp_path: Path) -> None:
    cfg = Config(
        school="example-school",
        base_url="https://example-school.edookit.net",
        login="parent@example.com",
        password="pw",
        data_dir=tmp_path / "data",
        session_file=tmp_path / ".local" / "session.json",
    )
    fake = _FakeClient(fail_events=False)

    snapshot = asyncio.run(
        collect_portal_data(
            fake,  # type: ignore[arg-type]
            config=cfg,
            http=None,  # type: ignore[arg-type]
            used_cached=False,
            max_messages=10,
            include_unread=True,
        )
    )

    assert snapshot["errors"] == {}
    assert fake.fetched_messages == [3, 2, 1]


def test_merge_events_history_retains_past_and_updates_existing(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    first = merge_events_history(
        data_dir,
        [
            {"id": "1", "title": "Old Event", "start": "2026-11-10", "end": "2026-11-10"},
            {"id": "2", "title": "Draft Title", "start": "2026-12-04", "end": "2026-12-04"},
        ],
    )
    assert [ev["id"] for ev in first] == ["1", "2"]

    # Second sync drops ID 1 (already past) and updates ID 2 + adds ID 3
    second = merge_events_history(
        data_dir,
        [
            {"id": "2", "title": "Updated Title", "start": "2026-12-04", "end": "2026-12-04"},
            {"id": "3", "title": "New Event", "start": "2026-12-10", "end": "2026-12-10"},
        ],
    )
    by_id = {ev["id"]: ev for ev in second}
    assert set(by_id) == {"1", "2", "3"}
    assert by_id["1"]["title"] == "Old Event"
    assert by_id["2"]["title"] == "Updated Title"
    assert by_id["3"]["title"] == "New Event"


def test_sync_portal_preserves_snapshot_when_all_sections_fail(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True)
    existing_snapshot = {"synced_at": "2026-11-30T18:00:00+01:00", "school": "example-school", "timetable": {"lessons": [{"id": 1}]}}
    (data_dir / "snapshot.json").write_text(json.dumps(existing_snapshot), encoding="utf-8")

    cfg = Config(
        school="example-school",
        base_url="https://example-school.edookit.net",
        login="parent@example.com",
        password="pw",
        data_dir=data_dir,
        session_file=tmp_path / ".local" / "session.json",
    )

    async def fake_auth(*args, **kwargs):
        return object(), False

    async def fake_collect(*args, **kwargs):
        return {
            "synced_at": "2026-12-01T07:00:00+01:00",
            "errors": {
                sec: "EdookitConnectionError: offline"
                for sec in ("timetable", "events", "homework", "exams", "inbox", "payments", "grades")
            },
        }

    monkeypatch.setattr(sync_mod, "get_authenticated_client", fake_auth)
    monkeypatch.setattr(sync_mod, "collect_portal_data", fake_collect)

    with pytest.raises(EdookitConnectionError):
        asyncio.run(sync_portal(cfg))

    preserved = json.loads((data_dir / "snapshot.json").read_text(encoding="utf-8"))
    assert preserved == existing_snapshot


def test_merge_and_save_weather_preserves_cached_sources_on_failure(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    cached = {
        "fetched_at": "2026-11-30T18:00:00+01:00",
        "city": "Praha",
        "open_meteo": {"current": {"temp": -2.0}},
        "alojz": {"primary_text": "Zimní bunda"},
        "errors": {},
    }
    save_weather(data_dir, cached)

    # Total failure preserves cached weather untouched
    res_total = merge_and_save_weather(
        data_dir,
        {
            "fetched_at": "2026-12-01T07:00:00+01:00",
            "city": "Praha",
            "open_meteo": None,
            "alojz": None,
            "errors": {"open_meteo": "down", "alojz": "down"},
        },
    )
    assert res_total == cached
    assert load_weather(data_dir) == cached

    # Partial failure updates open_meteo and retains cached alojz
    res_partial = merge_and_save_weather(
        data_dir,
        {
            "fetched_at": "2026-12-01T07:05:00+01:00",
            "city": "Praha",
            "open_meteo": {"current": {"temp": -3.1}},
            "alojz": None,
            "errors": {"alojz": "timeout"},
        },
    )
    assert res_partial["open_meteo"] == {"current": {"temp": -3.1}}
    assert res_partial["alojz"] == {"primary_text": "Zimní bunda"}
    assert res_partial["errors"] == {"alojz": "timeout"}


def test_merge_timetable_history_preserves_notes_substitutions_and_retention(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    periods = [{"number": 1, "start": "08:00:00", "end": "08:45:00"}]

    # Initial sync: morning lesson without note, plus an older 2024 lesson
    first = merge_timetable_history(
        data_dir,
        [
            {
                "periods": periods,
                "lessons": [
                    {
                        "start": "2024-10-01T08:00:00+02:00",
                        "end": "2024-10-01T08:45:00+02:00",
                        "subject": "Prvouka",
                        "note": "Podzim v přírodě",
                    },
                    {
                        "start": "2026-12-01T08:00:00+01:00",
                        "end": "2026-12-01T08:45:00+01:00",
                        "subject": "Matematika",
                        "note": None,
                    },
                    {
                        "start": "2026-12-01T08:55:00+01:00",
                        "end": "2026-12-01T09:40:00+01:00",
                        "subject": "Český jazyk",
                        "note": "Starý zápis",
                    },
                ],
            }
        ],
        retention_days=0,
        reference_date=date(2026, 12, 1),
    )
    assert len(first["lessons"]) == 3

    # Afternoon sync: teacher fills in Matematika note; Český jazyk is later returned without note
    # (note must be preserved), and next week is added
    second = merge_timetable_history(
        data_dir,
        [
            {
                "periods": periods,
                "lessons": [
                    {
                        "start": "2026-12-01T08:00:00+01:00",
                        "end": "2026-12-01T08:45:00+01:00",
                        "subject": "Matematika",
                        "note": "Sčítání desítek",
                    },
                    {
                        "start": "2026-12-01T08:55:00+01:00",
                        "end": "2026-12-01T09:40:00+01:00",
                        "subject": "Český jazyk",
                        "note": None,
                    },
                ],
            },
            {
                "periods": periods,
                "lessons": [
                    {
                        "start": "2026-12-08T08:00:00+01:00",
                        "end": "2026-12-08T08:45:00+01:00",
                        "subject": "Hudební výchova",
                        "note": None,
                    }
                ],
            },
        ],
        retention_days=0,
        reference_date=date(2026, 12, 1),
    )
    by_start = {l["start"]: l for l in second["lessons"]}
    assert by_start["2026-12-01T08:00:00+01:00"]["note"] == "Sčítání desítek"
    assert by_start["2026-12-01T08:55:00+01:00"]["note"] == "Starý zápis"
    assert "2026-12-08T08:00:00+01:00" in by_start
    assert "2024-10-01T08:00:00+02:00" in by_start

    # Substitution at same start replaces cleanly without leaving a ghost duplicate
    third = merge_timetable_history(
        data_dir,
        [
            {
                "periods": periods,
                "lessons": [
                    {
                        "start": "2026-12-01T08:55:00+01:00",
                        "end": "2026-12-01T09:40:00+01:00",
                        "subject": "Výtvarná výchova",
                        "note": "Suplování",
                    }
                ],
            }
        ],
        retention_days=365,
        reference_date=date(2026, 12, 1),
    )
    dec1_0855 = [l for l in third["lessons"] if l["start"] == "2026-12-01T08:55:00+01:00"]
    assert len(dec1_0855) == 1
    assert dec1_0855[0]["subject"] == "Výtvarná výchova"
    # Retention of 365 days pruned 2024-10-01 while keeping 2026-12-01 and 2026-12-08
    starts = {l["start"] for l in third["lessons"]}
    assert "2024-10-01T08:00:00+02:00" not in starts
    assert load_timetable_history(data_dir)["retention_days"] == 365


def test_merge_inbox_history_retains_archived_and_respects_failures(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    cached = {
        10: {
            "id": 10,
            "subject": "Starší zpráva z disku",
            "sender": "Škola",
            "sent": "2026-09-05T09:00:00+02:00",
            "body_text": "Plný text starší zprávy uložený na disku.",
        },
        11: {
            "id": 11,
            "subject": "Zpráva z minulého měsíce",
            "sender": "Učitel",
            "sent": "2026-11-01T10:00:00+01:00",
            "body_text": "Detail zprávy 11.",
        },
    }

    first = merge_inbox_history(
        data_dir,
        [
            {
                "id": 12,
                "subject": "Aktuální zpráva",
                "sender": "Učitel",
                "sent": "2026-12-01T08:00:00+01:00",
                "preview": "Dnes",
                "unread": True,
            },
            {
                "id": 11,
                "subject": "Zpráva z minulého měsíce",
                "sender": "Učitel",
                "sent": "2026-11-01T10:00:00+01:00",
                "preview": "Minulý měsíc",
                "unread": False,
            },
        ],
        cached,
    )
    by_id = {m["id"]: m for m in first}
    assert set(by_id) == {10, 11, 12}
    assert by_id[10]["archived"] is True
    assert "Plný text starší zprávy" in by_id[10]["preview"]
    assert by_id[11]["archived"] is False
    assert by_id[12]["archived"] is False

    # Failed inbox fetch must not falsely archive live messages 11 and 12
    failed_run = merge_inbox_history(data_dir, [], cached, inbox_failed=True)
    by_id_failed = {m["id"]: m for m in failed_run}
    assert by_id_failed[11]["archived"] is False
    assert by_id_failed[12]["archived"] is False

    # Next successful sync where ID 11 rotated off portal inbox marks 11 as archived
    rotated = merge_inbox_history(
        data_dir,
        [
            {
                "id": 12,
                "subject": "Aktuální zpráva",
                "sender": "Učitel",
                "sent": "2026-12-01T08:00:00+01:00",
                "preview": "Dnes",
                "unread": False,
            }
        ],
        cached,
        inbox_failed=False,
    )
    by_id_rot = {m["id"]: m for m in rotated}
    assert by_id_rot[11]["archived"] is True
    assert by_id_rot[12]["archived"] is False


def test_collect_portal_data_fetches_multiweek_and_stops_on_empty_streak(tmp_path: Path) -> None:
    class _MultiWeekFakeClient(_FakeClient):
        def __init__(self) -> None:
            super().__init__()
            self.requested_offsets: list[int] = []

        async def get_timetable_week(self, week_offset: int = 0) -> TimetableWeek:
            self.requested_offsets.append(week_offset)
            if week_offset < -1:
                return TimetableWeek(lessons=[], periods=[])
            day = 1 + week_offset * 7
            if day < 1:
                return TimetableWeek(
                    lessons=[
                        Lesson(
                            start=datetime(2026, 11, 24, 8, 0, tzinfo=PORTAL_TZ),
                            end=datetime(2026, 11, 24, 8, 45, tzinfo=PORTAL_TZ),
                            subject="Český jazyk",
                            note="Minulý týden",
                        )
                    ],
                    periods=[],
                )
            return TimetableWeek(
                lessons=[
                    Lesson(
                        start=datetime(2026, 12, day, 8, 0, tzinfo=PORTAL_TZ),
                        end=datetime(2026, 12, day, 8, 45, tzinfo=PORTAL_TZ),
                        subject="Matematika",
                    )
                ],
                periods=[],
            )

    cfg = Config(
        school="example-school",
        base_url="https://example-school.edookit.net",
        login="parent@example.com",
        password="pw",
        data_dir=tmp_path / "data",
        session_file=tmp_path / ".local" / "session.json",
    )
    fake = _MultiWeekFakeClient()
    snapshot = asyncio.run(
        collect_portal_data(
            fake,  # type: ignore[arg-type]
            config=cfg,
            http=None,  # type: ignore[arg-type]
            used_cached=False,
            max_messages=0,
            past_weeks=10,
            future_weeks=1,
            stop_after_empty_weeks=2,
        )
    )
    assert fake.requested_offsets == [0, 1, -1, -2, -3]
    assert len(snapshot["extra_timetable_weeks"]) == 4


def test_collect_portal_data_stateful_nette_timetable_navigation(tmp_path: Path) -> None:
    def _timetable_html(day_str: str, subject: str, note: str | None = None) -> str:
        note_div = f"<div>Učivo: {note}</div>" if note else ""
        return (
            '<div class="period-time" title="1\xa008:00–08:45 "></div>'
            '<div class="lesson-info" id="lesson-info-1">'
            f'<div><span class="date_time">{day_str} , 08:00 – 08:45</span></div>'
            "<div>M - 3.B</div>"
            f"<div>{subject}</div>"
            "<div>Mgr. Nováková</div>"
            "<div>104</div>"
            f"{note_div}"
            "</div>"
        )

    class _StatefulNetteClient(_FakeClient):
        def __init__(self) -> None:
            super().__init__()
            self.cursor = 0
            self.calls: list[tuple[str, dict[str, str | int] | None]] = []
            self._weeks = {
                1: _timetable_html("8. 12. 2026", "Matematika", None),
                0: _timetable_html("1. 12. 2026", "Matematika", "Dnešní učivo"),
                -1: _timetable_html("24. 11. 2026", "Český jazyk", "Minulý týden"),
            }

        async def _get(
            self, path: str, params: dict[str, str | int] | None = None, *, ajax: bool = True
        ) -> str:
            self.calls.append((path, params))
            if path == "/timetable/archive":
                return '<section class="content"><div class="events_table"></div></section>'
            assert path == "/timetable/"
            if params and params.get("do") == "familyTimetable-resetFilter":
                self.cursor = 0
            elif params and params.get("do") == "familyTimetable-changeFilter":
                delta = int(params.get("familyTimetable-value") or 0)
                if delta > 0:
                    self.cursor = min(1, self.cursor + 1)
                elif delta < 0:
                    # Simulate Edookit clamping at term start (-1) and repeating the same week
                    self.cursor = max(-1, self.cursor - 1)
            return self._weeks[self.cursor]

    cfg = Config(
        school="example-school",
        base_url="https://example-school.edookit.net",
        login="parent@example.com",
        password="pw",
        data_dir=tmp_path / "data",
        session_file=tmp_path / ".local" / "session.json",
    )
    fake = _StatefulNetteClient()
    snapshot = asyncio.run(
        collect_portal_data(
            fake,  # type: ignore[arg-type]
            config=cfg,
            http=None,  # type: ignore[arg-type]
            used_cached=False,
            max_messages=0,
            past_weeks=10,
            future_weeks=1,
            stop_after_empty_weeks=2,
        )
    )

    assert snapshot["errors"] == {}
    assert snapshot["timetable"]["lessons"][0]["start"].startswith("2026-12-01")
    extra_days = [
        w["lessons"][0]["start"][:10]
        for w in snapshot["extra_timetable_weeks"]
        if w.get("lessons")
    ]
    assert extra_days == ["2026-12-08", "2026-11-24"]

    timetable_calls = [p for path, p in fake.calls if path == "/timetable/"]
    assert timetable_calls[0] == {"do": "familyTimetable-resetFilter"}
    assert timetable_calls[-1] == {"do": "familyTimetable-resetFilter"}
    assert fake.cursor == 0


