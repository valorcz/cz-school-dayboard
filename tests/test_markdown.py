"""Tests for deterministic Markdown renderers."""

from __future__ import annotations

import json
from pathlib import Path

from edookit_client.markdown import render_outputs


def test_render_outputs_generates_all_files(tmp_path: Path) -> None:
    messages_dir = tmp_path / "messages"
    output_dir = tmp_path / "output"
    messages_dir.mkdir()
    (messages_dir / "101.json").write_text(
        json.dumps(
            {
                "id": 101,
                "subject": "Výlet do muzea",
                "sender": "Mgr. Nováková",
                "recipients": "Rodiče 4.A",
                "sent": "2026-11-29T14:30:00+01:00",
                "body_text": "Sraz v 7:45 před školou, přinést 150 Kč.",
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    snapshot = {
        "school": "example-school",
        "base_url": "https://example-school.edookit.net",
        "synced_at": "2026-11-30T18:00:00+01:00",
        "timetable": {
            "periods": [{"number": 1, "start": "08:00:00", "end": "08:45:00"}],
            "lessons": [
                {
                    "start": "2026-12-01T08:00:00+01:00",
                    "end": "2026-12-01T08:45:00+01:00",
                    "subject": "Matematika",
                    "teacher": "Mgr. Nováková",
                    "room": "104",
                    "group": "4.A",
                    "is_changed": False,
                    "is_cancelled": False,
                    "note": None,
                }
            ],
        },
        "events": [
            {
                "id": "e1",
                "title": "Vánoční jarmark",
                "start": "2026-12-05",
                "end": "2026-12-05",
                "description": "Od 15:00 v tělocvičně",
            }
        ],
        "homework": [
            {
                "id": 1,
                "title": "Úkol bez data",
                "text": "Naučit se básničku",
                "done": False,
                "due": None,
                "subject": "Český jazyk",
            },
            {
                "id": 2,
                "title": "Úkol s datem",
                "text": "Vypočítat příklady",
                "done": False,
                "due": "2026-12-02T08:00:00+01:00",
                "subject": "Matematika",
            },
            {
                "id": 3,
                "title": "Hotový úkol",
                "text": "Odevzdáno",
                "done": True,
                "due": "2026-11-30T08:00:00+01:00",
                "subject": "Prvouka",
            },
        ],
        "exams": [
            {
                "id": 5,
                "title": "Násobilka",
                "start": "2026-12-03T08:00:00+01:00",
                "end": "2026-12-03T08:45:00+01:00",
                "subject": "Matematika",
                "kind": "Písemka",
                "description": "Do 100",
            }
        ],
        "inbox": [
            {
                "id": 102,
                "subject": "Plavání – změna",
                "sender": "Kancelář školy",
                "sent": "2026-11-30T10:00:00+01:00",
                "preview": "Příští týden odpadá",
                "unread": True,
            },
            {
                "id": 101,
                "subject": "Výlet do muzea",
                "sender": "Mgr. Nováková",
                "sent": "2026-11-29T14:30:00+01:00",
                "preview": "Sraz v 7:45",
                "unread": False,
            },
        ],
        "payments": {
            "paid": "500",
            "remaining": "150",
            "overpaid": "0",
            "currency": "Kč",
            "requests": [
                {"title": "Muzeum", "amount": "150", "currency": "Kč", "is_paid": False},
                {"title": "Sešity", "amount": "500", "currency": "Kč", "is_paid": True},
            ],
        },
        "grades": {"term": "1. pololetí", "grades": [{"id": 1}], "subjects": []},
        "errors": {"exams_archive": "Demo warning"},
    }

    render_outputs(snapshot, messages_dir, output_dir)

    summary = (output_dir / "summary.md").read_text(encoding="utf-8")
    timetable = (output_dir / "timetable.md").read_text(encoding="utf-8")
    tasks = (output_dir / "tasks.md").read_text(encoding="utf-8")
    messages = (output_dir / "messages.md").read_text(encoding="utf-8")

    assert "Plavání – změna" in summary
    assert "Muzeum" in summary
    assert "Demo warning" in summary

    assert "Úterý 2026-12-01" in timetable
    assert "Matematika" in timetable

    # Dated open homework appears before undated open homework
    assert tasks.index("Úkol s datem") < tasks.index("Úkol bez data")
    assert "Hotový úkol" not in tasks
    assert "Splněných úkolů v přehledu: 1" in tasks
    assert "Vánoční jarmark" in tasks

    assert "**[NEPŘEČTENO]**" in messages
    assert "Sraz v 7:45 před školou, přinést 150 Kč." in messages
