"""Tests for deterministic calendar event ↔ message linking."""

from __future__ import annotations

from datetime import date

from edookit_client.linking import (
    extract_keywords,
    extract_mentioned_dates,
    link_events_to_messages,
    normalize_cs,
)


def test_normalize_and_keywords() -> None:
    assert normalize_cs("Vánoční focení – 3.B!") == "vanocni foceni – 3.b!"
    kws = extract_keywords("Jarní školní akce: Vánoční focení a výlet")
    assert "vanocni" in kws
    assert "foceni" in kws
    assert "vylet" in kws
    assert "skolni" not in kws
    assert "akce" not in kws


def test_extract_mentioned_dates_handles_ranges_and_relative() -> None:
    sent = date(2026, 10, 29)
    dates = extract_mentioned_dates(
        "Ve dnech 18. a 19.11. proběhne focení a zítra 30.10.2026 je volno.",
        sent,
    )
    assert date(2026, 11, 18) in dates
    assert date(2026, 11, 19) in dates
    assert date(2026, 10, 30) in dates

    rel = extract_mentioned_dates("Nezapomeňte na zítřejší karnevalový den!", date(2026, 11, 1))
    assert date(2026, 11, 2) in rel


def test_link_events_to_messages_precision_and_temporal_window() -> None:
    events = [
        {
            "id": "ev-1",
            "title": "Vánoční focení",
            "start": "2026-11-19T08:00:00+01:00",
            "end": "2026-11-19T12:35:00+01:00",
            "description": None,
        },
        {
            "id": "ev-2",
            "title": "Karnevalový den",
            "start": "2026-11-02T08:00:00+01:00",
            "end": "2026-11-02T14:45:00+01:00",
            "description": None,
        },
        {
            "id": "ev-3",
            "title": "Ekocentrum - Výukový program Jak se dělá chleba",
            "start": "2026-10-06T08:00:00+02:00",
            "end": "2026-10-06T13:00:00+02:00",
            "description": None,
        },
        {
            "id": "ev-4",
            "title": "Výukový program Ekocentrum - Zvířata v zimě",
            "start": "2027-02-15T09:00:00+01:00",
            "end": "2027-02-15T12:30:00+01:00",
            "description": None,
        },
        {
            "id": "ev-5",
            "title": "Evropský sportovní den pro 1. stupeň",
            "start": "2026-10-01T08:30:00+02:00",
            "end": "2026-10-01T11:40:00+02:00",
            "description": None,
        },
    ]

    inbox = [
        {
            "id": 1001,
            "subject": "Fwd: vánoční focení - 18. a 19.11.2026",
            "sender": "Mgr. Nováková",
            "sent": "2026-10-29T12:00:00+01:00",
            "preview": "Ve dnech 18.–19. 11. proběhne ve škole vánoční focení.",
        },
        {
            "id": 1002,
            "subject": "Den v maskách",
            "sender": "Mgr. Nováková",
            "sent": "2026-11-01T18:00:00+01:00",
            "preview": "Milí žáci, nezapomeňte na zítřejší karnevalový den v maskách.",
        },
        {
            "id": 1003,
            "subject": "Ekocentrum",
            "sender": "Mgr. Nováková",
            "sent": "2026-10-02T10:00:00+02:00",
            "preview": "V úterý 6.10. pojedu s dětmi na výukový program do Ekocentra.",
        },
        {
            "id": 1004,
            "subject": "Sportovní den",
            "sender": "Mgr. Nováková",
            "sent": "2026-09-28T10:00:00+02:00",
            "preview": "Dne 1. 10. 2026 proběhne sportovní den.",
        },
        {
            "id": 1005,
            "subject": "kroužek všeobecný tělocvik 2.11 ZRUŠEN",
            "sender": "Klub D.",
            "sent": "2026-11-02T09:00:00+01:00",
            "preview": "Dnes není všeobecný tělocvik.",
        },
    ]

    links = link_events_to_messages(events, inbox, {})

    assert [m["message_id"] for m in links["ev-1"]] == [1001]
    assert [m["message_id"] for m in links["ev-2"]] == [1002]
    assert [m["message_id"] for m in links["ev-3"]] == [1003]
    assert [m["message_id"] for m in links["ev-5"]] == [1004]
    # Oct 2 Ekocentrum message must NOT match Feb 15 Ekocentrum event (>45 days away)
    assert "ev-4" not in links
    # Unrelated cancellation message on 2.11. must NOT match Karnevalový den
    assert 1005 not in [m["message_id"] for m in links.get("ev-2", [])]


def test_link_events_to_messages_rejects_generic_boilerplate_false_positives() -> None:
    events = [
        {
            "id": "ev-6",
            "title": "Vánoční dílničky",
            "start": "2026-11-28T09:00:00+01:00",
            "end": "2026-11-28T12:00:00+01:00",
            "description": "Tradiční tvořivé Vánoční dílničky pro žáky, rodiče, prarodiče a další přátele naší školy.",
        },
        {
            "id": "ev-7",
            "title": "Školní florbalový turnaj",
            "start": "2026-10-27T08:00:00+01:00",
            "end": "2026-10-27T13:30:00+01:00",
            "description": "Vybraní žáci za třídu/ročník.",
        },
        {
            "id": "ev-8",
            "title": "SportCentrum - akce pro děti a rodiče (1. stupeň) na školním hřišti",
            "start": "2026-10-14T15:00:00+02:00",
            "end": "2026-10-14T17:00:00+02:00",
            "description": "Akce městské společnosti SportCentrum pro všechny žáky z 1. stupně a jejich rodiče na školním hřišti.",
        },
    ]

    inbox = [
        {
            "id": 1006,
            "subject": "platby školní klub-pro žáky, co navštěvují kroužky",
            "sender": "Klub D.",
            "sent": "2026-10-15T10:00:00+02:00",
            "preview": "Do konce týdne se Vám zobrazí platba za kroužky.",
        },
        {
            "id": 1007,
            "subject": "SRPŠ a divadlo a čtenářský deník.",
            "sender": "Mgr. Nováková",
            "sent": "2026-10-23T10:00:00+02:00",
            "preview": "Připomínám platbu na SRPŠ, divadlo 2.11. a čtenářský deník 27.10.",
        },
        {
            "id": 1008,
            "subject": "pohybové kroužky",
            "sender": "Klub D.",
            "sent": "2026-09-14T10:00:00+02:00",
            "preview": "Vyzvedávání dětí na školním hřišti.",
        },
        {
            "id": 1009,
            "subject": "Basketbal - nový kroužek",
            "sender": "Klub D.",
            "sent": "2026-09-02T10:00:00+02:00",
            "preview": "Akce společnosti pro děti a jejich rodiče.",
        },
    ]

    links = link_events_to_messages(events, inbox, {})
    assert "ev-6" not in links
    assert "ev-7" not in links
    assert "ev-8" not in links
