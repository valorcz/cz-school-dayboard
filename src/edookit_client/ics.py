"""Deterministic RFC 5545 `.ics` calendar generator."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any


def escape_ics_text(text: str) -> str:
    """Escape text values according to RFC 5545 section 3.3.11."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    return (
        normalized.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\n", "\\n")
    )


def fold_ics_line(line: str) -> str:
    """Fold a single iCalendar content line at 75 UTF-8 octets."""
    raw = line.encode("utf-8")
    if len(raw) <= 75:
        return line

    chunks: list[str] = []
    limit = 75
    current_bytes = bytearray()
    for ch in line:
        ch_bytes = ch.encode("utf-8")
        if len(current_bytes) + len(ch_bytes) > limit:
            chunks.append(current_bytes.decode("utf-8"))
            current_bytes = bytearray(b" " + ch_bytes)
            limit = 75
        else:
            current_bytes.extend(ch_bytes)
    if current_bytes:
        chunks.append(current_bytes.decode("utf-8"))
    return "\r\n".join(chunks)


def _format_utc(dt_str: str) -> str:
    dt = datetime.fromisoformat(dt_str)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.strftime("%Y%m%dT%H%M%SZ")


def _format_date(d: date) -> str:
    return d.strftime("%Y%m%d")


def _build_vevent(
    *,
    uid: str,
    dtstamp: str,
    dtstart_line: str,
    dtend_line: str,
    summary: str,
    description: str | None = None,
    location: str | None = None,
    url: str | None = None,
) -> list[str]:
    lines = [
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTAMP:{dtstamp}",
        dtstart_line,
        dtend_line,
        f"SUMMARY:{escape_ics_text(summary)}",
    ]
    if location:
        lines.append(f"LOCATION:{escape_ics_text(location)}")
    if description:
        lines.append(f"DESCRIPTION:{escape_ics_text(description)}")
    if url:
        lines.append(f"URL:{url}")
    lines.append("END:VEVENT")
    return lines


def _lesson_events(snapshot: dict[str, Any], school: str, dtstamp: str) -> list[str]:
    lines: list[str] = []
    lessons = (snapshot.get("timetable") or {}).get("lessons") or []
    for idx, lesson in enumerate(lessons):
        start = lesson.get("start")
        end = lesson.get("end")
        subject = lesson.get("subject") or "Lesson"
        if not start or not end:
            continue

        flags: list[str] = []
        if lesson.get("is_cancelled"):
            flags.append("ZRUŠENO")
        elif lesson.get("is_changed"):
            flags.append("ZMĚNA")
        summary = f"{subject} ({', '.join(flags)})" if flags else subject

        desc_parts = [
            f"Učitel: {lesson['teacher']}" if lesson.get("teacher") else None,
            f"Skupina: {lesson['group']}" if lesson.get("group") else None,
            f"Poznámka: {lesson['note']}" if lesson.get("note") else None,
        ]
        description = "\n".join(p for p in desc_parts if p) or None
        compact_start = _format_utc(start)
        uid = f"edookit-lesson-{compact_start}-{idx}@{school}"
        lines.extend(
            _build_vevent(
                uid=uid,
                dtstamp=dtstamp,
                dtstart_line=f"DTSTART:{compact_start}",
                dtend_line=f"DTEND:{_format_utc(end)}",
                summary=summary,
                description=description,
                location=lesson.get("room"),
            )
        )
    return lines


def _school_events(
    snapshot: dict[str, Any],
    school: str,
    dtstamp: str,
    event_links: dict[str, list[dict[str, Any]]] | None = None,
) -> list[str]:
    lines: list[str] = []
    base_url = str(snapshot.get("base_url") or "").rstrip("/")
    links_map = event_links or {}
    for ev in snapshot.get("events") or []:
        ev_id = ev.get("id")
        start_raw = ev.get("start")
        end_raw = ev.get("end")
        title = ev.get("title") or "Školní událost"
        if ev_id is None or not start_raw or not end_raw:
            continue

        if "T" in start_raw:
            dtstart_line = f"DTSTART:{_format_utc(start_raw)}"
            dtend_line = f"DTEND:{_format_utc(end_raw)}"
        else:
            start_d = date.fromisoformat(start_raw)
            # pyedookit SchoolEvent.end is inclusive; RFC 5545 DTEND;VALUE=DATE is exclusive.
            end_d = date.fromisoformat(end_raw) + timedelta(days=1)
            dtstart_line = f"DTSTART;VALUE=DATE:{_format_date(start_d)}"
            dtend_line = f"DTEND;VALUE=DATE:{_format_date(end_d)}"

        desc_parts = [
            ev.get("description"),
            f"Vytvořil: {ev['created_by']}" if ev.get("created_by") else None,
        ]
        for msg_ref in links_map.get(str(ev_id), []):
            sent_day = str(msg_ref.get("sent") or "")[:10]
            desc_parts.append(
                f"Zdrojová zpráva: {msg_ref.get('subject', '?')} ({sent_day}, ID {msg_ref.get('message_id')})"
            )
        description = "\n".join(p for p in desc_parts if p) or None
        detail_url = f"{base_url}/timetable/detail?event={ev_id}" if base_url else None
        lines.extend(
            _build_vevent(
                uid=f"edookit-event-{ev_id}@{school}",
                dtstamp=dtstamp,
                dtstart_line=dtstart_line,
                dtend_line=dtend_line,
                summary=title,
                description=description,
                url=detail_url,
            )
        )
    return lines


def _exam_events(snapshot: dict[str, Any], school: str, dtstamp: str) -> list[str]:
    lines: list[str] = []
    for exam in snapshot.get("exams") or []:
        exam_id = exam.get("id")
        start_raw = exam.get("start")
        end_raw = exam.get("end")
        title = exam.get("title") or "Zkoušení"
        if exam_id is None or not start_raw or not end_raw:
            continue

        kind = exam.get("kind") or "Zkoušení"
        summary = f"[{kind}] {title}"
        desc_parts = [
            f"Předmět: {exam['subject']}" if exam.get("subject") else None,
            f"Učitel: {exam['teacher']}" if exam.get("teacher") else None,
            exam.get("description"),
        ]
        description = "\n".join(p for p in desc_parts if p) or None
        lines.extend(
            _build_vevent(
                uid=f"edookit-exam-{exam_id}@{school}",
                dtstamp=dtstamp,
                dtstart_line=f"DTSTART:{_format_utc(start_raw)}",
                dtend_line=f"DTEND:{_format_utc(end_raw)}",
                summary=summary,
                description=description,
            )
        )
    return lines


def _homework_events(snapshot: dict[str, Any], school: str, dtstamp: str) -> list[str]:
    lines: list[str] = []
    for hw in snapshot.get("homework") or []:
        hw_id = hw.get("id")
        due_raw = hw.get("due")
        if hw_id is None or not due_raw:
            continue

        due_dt = datetime.fromisoformat(due_raw)
        end_dt = due_dt + timedelta(minutes=30)
        prefix = "[Úkol - Hotovo]" if hw.get("done") else "[Úkol]"
        subject = hw.get("subject")
        title = hw.get("title") or "Domácí úkol"
        summary = f"{prefix} {subject}: {title}" if subject else f"{prefix} {title}"

        desc_parts = [
            f"Předmět: {subject}" if subject else None,
            f"Učitel: {hw['teacher']}" if hw.get("teacher") else None,
            hw.get("text"),
        ]
        description = "\n".join(p for p in desc_parts if p) or None
        lines.extend(
            _build_vevent(
                uid=f"edookit-homework-{hw_id}@{school}",
                dtstamp=dtstamp,
                dtstart_line=f"DTSTART:{_format_utc(due_dt.isoformat())}",
                dtend_line=f"DTEND:{_format_utc(end_dt.isoformat())}",
                summary=summary,
                description=description,
            )
        )
    return lines


def generate_ics(
    snapshot: dict[str, Any],
    *,
    event_links: dict[str, list[dict[str, Any]]] | None = None,
) -> str:
    """Build an RFC 5545 iCalendar string from a portal snapshot."""
    school = snapshot.get("school") or "edookit"
    synced_at = snapshot.get("synced_at") or datetime.now(timezone.utc).isoformat()
    dtstamp = _format_utc(synced_at)

    raw_lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//edookit-client//Edookit Parent Portal//CS",
        "CALSCALE:GREGORIAN",
        f"X-WR-CALNAME:Edookit ({school})",
        "X-WR-TIMEZONE:Europe/Prague",
    ]
    raw_lines.extend(_lesson_events(snapshot, school, dtstamp))
    raw_lines.extend(_school_events(snapshot, school, dtstamp, event_links))
    raw_lines.extend(_exam_events(snapshot, school, dtstamp))
    raw_lines.extend(_homework_events(snapshot, school, dtstamp))
    raw_lines.append("END:VCALENDAR")

    folded = [fold_ics_line(line) for line in raw_lines]
    return "\r\n".join(folded) + "\r\n"
