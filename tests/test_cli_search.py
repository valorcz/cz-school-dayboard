"""Tests for offline archive search CLI command."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from edookit_client.cli import main, search_archive


def _seed_archives(data_dir: Path) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "timetable_history.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "retention_days": 730,
                "periods": [],
                "lessons": [
                    {
                        "start": "2026-11-30T08:00:00+01:00",
                        "end": "2026-11-30T08:45:00+01:00",
                        "subject": "Český jazyk a literatura",
                        "teacher": "Mgr. Nováková",
                        "room": "104",
                        "note": "Rozdělení souhlásek tvrdých a měkkých",
                    },
                    {
                        "start": "2026-11-24T08:55:00+01:00",
                        "end": "2026-11-24T09:40:00+01:00",
                        "subject": "Matematika",
                        "teacher": "Mgr. Nováková",
                        "room": "104",
                        "note": "Sčítání do dvaceti",
                    },
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (data_dir / "inbox_history.json").write_text(
        json.dumps(
            [
                {
                    "id": 201,
                    "subject": "Informace k lyžařskému kurzu",
                    "sender": "Ředitelství",
                    "sent": "2026-11-15T10:00:00+01:00",
                    "preview": "Přihlášky do pátku",
                    "unread": False,
                    "archived": True,
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    messages_dir = data_dir / "messages"
    messages_dir.mkdir(parents=True, exist_ok=True)
    (messages_dir / "201.json").write_text(
        json.dumps(
            {
                "id": 201,
                "subject": "Informace k lyžařskému kurzu",
                "sender": "Ředitelství",
                "recipients": "Rodiče",
                "sent": "2026-11-15T10:00:00+01:00",
                "body_text": "Nezapomeňte přibalit helmu a teplé rukavice.",
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (data_dir / "events_history.json").write_text(
        json.dumps(
            [
                {
                    "id": "ev-1",
                    "title": "Mikulášská nadílka",
                    "start": "2026-12-04",
                    "end": "2026-12-04",
                    "description": "Program v tělocvičně",
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


def test_search_archive_diacritics_and_filters(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    _seed_archives(data_dir)

    # Diacritics-insensitive match on lesson note
    lessons = search_archive(data_dir, query="souhlasek", search_type="lessons")
    assert len(lessons) == 1
    assert lessons[0]["subject"] == "Český jazyk a literatura"

    # Subject and date-range filters
    math = search_archive(
        data_dir,
        query="",
        search_type="lessons",
        subject="matematika",
        date_from="2026-11-20",
        date_to="2026-11-25",
    )
    assert len(math) == 1
    assert math[0]["day"] == "2026-11-24"

    # Full cached body text search in archived messages
    msgs = search_archive(data_dir, query="rukavice", search_type="messages")
    assert len(msgs) == 1
    assert msgs[0]["id"] == 201
    assert msgs[0]["archived"] is True

    # Event search
    evs = search_archive(data_dir, query="mikulas", search_type="events")
    assert len(evs) == 1
    assert evs[0]["id"] == "ev-1"


def test_cli_search_prints_formatted_results(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    data_dir = tmp_path / "data"
    _seed_archives(data_dir)
    monkeypatch.setenv("EDOOKIT_URL", "example-school")
    monkeypatch.setenv("EDOOKIT_LOGIN", "parent@example.com")
    monkeypatch.setenv("EDOOKIT_PASSWORD", "pw")
    monkeypatch.setenv("EDOOKIT_DATA_DIR", str(data_dir))

    code = main(["search", "tvrdych"])
    assert code == 0
    out = capsys.readouterr().out
    assert "[lesson] 2026-11-30" in out
    assert "Český jazyk a literatura" in out
    assert "Rozdělení souhlásek tvrdých a měkkých" in out
