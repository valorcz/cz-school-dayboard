"""Deterministic Markdown report renderers for parents."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

_WEEKDAYS_CS = (
    "Pondělí",
    "Úterý",
    "Středa",
    "Čtvrtek",
    "Pátek",
    "Sobota",
    "Neděle",
)


def _parse_date(raw: str) -> date:
    return datetime.fromisoformat(raw).date() if "T" in raw else date.fromisoformat(raw)


def _fmt_dt(raw: str | None) -> str:
    if not raw:
        return "-"
    if "T" not in raw:
        return raw
    dt = datetime.fromisoformat(raw)
    return dt.strftime("%Y-%m-%d %H:%M")


def _fmt_time(raw: str | None) -> str:
    if not raw:
        return "-"
    if "T" in raw:
        return datetime.fromisoformat(raw).strftime("%H:%M")
    return raw[:5]


def _load_cached_messages(messages_dir: Path) -> list[dict[str, Any]]:
    if not messages_dir.exists():
        return []
    messages: list[dict[str, Any]] = []
    for path in sorted(messages_dir.glob("*.json")):
        try:
            messages.append(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    messages.sort(key=lambda m: m.get("sent") or "", reverse=True)
    return messages


def _render_timetable(snapshot: dict[str, Any]) -> str:
    timetable = snapshot.get("timetable") or {}
    periods = timetable.get("periods") or []
    lessons = timetable.get("lessons") or []

    lines = [
        f"# Rozvrh ({snapshot.get('school', 'edookit')})",
        "",
        f"Aktualizováno: {_fmt_dt(snapshot.get('synced_at'))}",
        "",
    ]

    if periods:
        lines.extend(["## Zvonění", "", "| Hodina | Od | Do |", "|---|---|---|"])
        for p in periods:
            lines.append(
                f"| {p.get('number', '-')} | {_fmt_time(p.get('start'))} | {_fmt_time(p.get('end'))} |"
            )
        lines.append("")

    if not lessons:
        lines.extend(["_Žádné hodiny v aktuálním rozvrhu._", ""])
        return "\n".join(lines)

    by_day: dict[date, list[dict[str, Any]]] = defaultdict(list)
    for lesson in lessons:
        start_raw = lesson.get("start")
        if start_raw:
            by_day[_parse_date(start_raw)].append(lesson)

    lines.append("## Hodiny")
    lines.append("")
    for day in sorted(by_day):
        weekday = _WEEKDAYS_CS[day.weekday()]
        lines.extend([f"### {weekday} {day.isoformat()}", ""])
        lines.append("| Čas | Předmět | Učebna | Učitel | Poznámka |")
        lines.append("|---|---|---|---|---|")
        day_lessons = sorted(by_day[day], key=lambda item: item.get("start") or "")
        for lesson in day_lessons:
            time_span = f"{_fmt_time(lesson.get('start'))}–{_fmt_time(lesson.get('end'))}"
            subject = lesson.get("subject") or "-"
            flags: list[str] = []
            if lesson.get("is_cancelled"):
                flags.append("ZRUŠENO")
            elif lesson.get("is_changed"):
                flags.append("ZMĚNA")
            if lesson.get("group"):
                flags.append(str(lesson["group"]))
            if lesson.get("note"):
                flags.append(str(lesson["note"]))
            room = lesson.get("room") or "-"
            teacher = lesson.get("teacher") or "-"
            note_col = "; ".join(flags) if flags else "-"
            lines.append(f"| {time_span} | {subject} | {room} | {teacher} | {note_col} |")
        lines.append("")

    return "\n".join(lines)


def _render_tasks(
    snapshot: dict[str, Any],
    event_links: dict[str, list[dict[str, Any]]] | None = None,
) -> str:
    homework = snapshot.get("homework") or []
    exams = snapshot.get("exams") or []
    events = snapshot.get("events") or []
    payments = snapshot.get("payments") or {}
    links_map = event_links or {}

    lines = [
        f"# Úkoly, termíny a platby ({snapshot.get('school', 'edookit')})",
        "",
        f"Aktualizováno: {_fmt_dt(snapshot.get('synced_at'))}",
        "",
        "## Domácí úkoly (nesplněné)",
        "",
    ]

    open_hw = [hw for hw in homework if not hw.get("done")]
    done_hw = [hw for hw in homework if hw.get("done")]
    open_hw.sort(key=lambda hw: (hw.get("due") is None, hw.get("due") or ""))

    if open_hw:
        for hw in open_hw:
            due = _fmt_dt(hw.get("due")) if hw.get("due") else "Bez termínu"
            subj = f"[{hw['subject']}] " if hw.get("subject") else ""
            lines.append(f"- [ ] **{due}** — {subj}{hw.get('title') or 'Úkol'}")
            if hw.get("text"):
                lines.append(f"  - {hw['text'].strip()}")
    else:
        lines.append("_Žádné nesplněné úkoly._")
    lines.append("")

    if done_hw:
        lines.append(f"_Splněných úkolů v přehledu: {len(done_hw)}_")
        lines.append("")

    lines.extend(["## Písemky a zkoušení", ""])
    if exams:
        for exam in sorted(exams, key=lambda item: item.get("start") or ""):
            kind = f" ({exam['kind']})" if exam.get("kind") else ""
            subj = f"[{exam['subject']}] " if exam.get("subject") else ""
            lines.append(
                f"- [ ] **{_fmt_dt(exam.get('start'))}** — {subj}{exam.get('title') or 'Zkoušení'}{kind}"
            )
            if exam.get("description"):
                lines.append(f"  - {exam['description'].strip()}")
    else:
        lines.append("_Žádné nadcházející písemky ani zkoušení._")
    lines.append("")

    lines.extend(["## Nadcházející školní akce", ""])
    if events:
        for ev in sorted(events, key=lambda item: item.get("start") or ""):
            start = _fmt_dt(ev.get("start"))
            end = _fmt_dt(ev.get("end"))
            when = start if start == end else f"{start} → {end}"
            lines.append(f"- **{when}** — {ev.get('title') or 'Událost'}")
            if ev.get("description"):
                lines.append(f"  - {ev['description'].strip()}")
            ev_id = ev.get("id")
            if ev_id is not None:
                for msg_ref in links_map.get(str(ev_id), []):
                    lines.append(
                        f"  - Zdrojová zpráva: {msg_ref.get('subject', '?')} "
                        f"({_fmt_dt(msg_ref.get('sent'))}, ID {msg_ref.get('message_id')})"
                    )
    else:
        lines.append("_Žádné nadcházející akce._")
    lines.append("")

    lines.extend(["## Platby", ""])
    requests = payments.get("requests") or []
    unpaid = [req for req in requests if not req.get("is_paid")]
    if unpaid:
        for req in unpaid:
            lines.append(
                f"- [ ] **{req.get('title', 'Platba')}** — {req.get('amount', '?')} {req.get('currency', '')}"
            )
    elif payments:
        lines.append(
            f"_Žádné neuhrazené předpisy. (Zaplaceno: {payments.get('paid', '0')} {payments.get('currency', '')}, zbývá: {payments.get('remaining', '0')} {payments.get('currency', '')})_"
        )
    else:
        lines.append("_Platební údaje nejsou k dispozici._")
    lines.append("")

    return "\n".join(lines)


def _render_messages(snapshot: dict[str, Any], cached_messages: list[dict[str, Any]]) -> str:
    inbox = snapshot.get("inbox") or []
    lines = [
        f"# Zprávy ({snapshot.get('school', 'edookit')})",
        "",
        f"Aktualizováno: {_fmt_dt(snapshot.get('synced_at'))}",
        "",
        "## Schránka",
        "",
    ]

    if inbox:
        for msg in inbox:
            status = "NEPŘEČTENO" if msg.get("unread") else "Přečteno"
            lines.append(
                f"- **[{status}]** `{_fmt_dt(msg.get('sent'))}` — **{msg.get('subject', '(bez předmětu)')}** ({msg.get('sender', '?')}, ID {msg.get('id')})"
            )
            if msg.get("preview"):
                lines.append(f"  - {msg['preview']}")
    else:
        lines.append("_Schránka je prázdná._")
    lines.append("")

    lines.extend(["## Stažené celé zprávy", ""])
    if cached_messages:
        for msg in cached_messages:
            lines.extend(
                [
                    f"### {msg.get('subject', '(bez předmětu)')} (ID {msg.get('id')})",
                    "",
                    f"- **Od:** {msg.get('sender', '?')}",
                    f"- **Komu:** {msg.get('recipients', '?')}",
                    f"- **Odesláno:** {_fmt_dt(msg.get('sent'))}",
                    "",
                    msg.get("body_text") or "_Prázdný obsah_",
                    "",
                ]
            )
    else:
        lines.append(
            "_Žádné celé zprávy zatím nejsou stažené (nepřečtené zprávy se automaticky nestahují, aby zůstaly nepřečtené na portálu)._"
        )
        lines.append("")

    return "\n".join(lines)


def _render_summary(snapshot: dict[str, Any]) -> str:
    synced_raw = snapshot.get("synced_at")
    ref_date = _parse_date(synced_raw) if synced_raw else date.today()
    horizon = ref_date + timedelta(days=14)

    timetable = snapshot.get("timetable") or {}
    lessons = timetable.get("lessons") or []
    events = snapshot.get("events") or []
    homework = snapshot.get("homework") or []
    exams = snapshot.get("exams") or []
    inbox = snapshot.get("inbox") or []
    payments = snapshot.get("payments") or {}
    grades_data = snapshot.get("grades") or {}
    errors = snapshot.get("errors") or {}

    unread_msgs = [m for m in inbox if m.get("unread")]
    open_hw = [hw for hw in homework if not hw.get("done")]
    unpaid = [r for r in (payments.get("requests") or []) if not r.get("is_paid")]

    lines = [
        f"# Přehled Edookit ({snapshot.get('school', 'edookit')})",
        "",
        f"- **Portál:** {snapshot.get('base_url', '')}",
        f"- **Synchronizováno:** {_fmt_dt(synced_raw)}",
        f"- **Hodiny v týdnu:** {len(lessons)}",
        f"- **Nadcházející akce:** {len(events)}",
        f"- **Úkoly:** {len(open_hw)} nesplněných / {len(homework)} celkem",
        f"- **Písemky a zkoušení:** {len(exams)}",
        f"- **Zprávy:** {len(inbox)} celkem ({len(unread_msgs)} nepřečtených)",
        f"- **Známky ({grades_data.get('term') or '-'}):** {len(grades_data.get('grades') or [])}",
        "",
    ]

    if errors:
        lines.extend(["## Upozornění při stahování", ""])
        for section, msg in sorted(errors.items()):
            lines.append(f"- **{section}:** `{msg}`")
        lines.append("")

    lines.extend(["## Nepřečtené zprávy", ""])
    if unread_msgs:
        for msg in unread_msgs:
            lines.append(
                f"- `{_fmt_dt(msg.get('sent'))}` **{msg.get('subject', '(bez předmětu)')}** — {msg.get('sender', '?')} (ID {msg.get('id')})"
            )
            if msg.get("preview"):
                lines.append(f"  - {msg['preview']}")
    else:
        lines.append("_Žádné nepřečtené zprávy._")
    lines.append("")

    lines.extend(["## Nejbližší termíny (14 dní)", ""])
    upcoming_items: list[tuple[date, str]] = []
    for hw in open_hw:
        due_raw = hw.get("due")
        if due_raw:
            d = _parse_date(due_raw)
            if ref_date <= d <= horizon:
                subj = f"[{hw['subject']}] " if hw.get("subject") else ""
                upcoming_items.append((d, f"**{_fmt_dt(due_raw)}** — Úkol: {subj}{hw.get('title')}"))
    for exam in exams:
        start_raw = exam.get("start")
        if start_raw:
            d = _parse_date(start_raw)
            if ref_date <= d <= horizon:
                subj = f"[{exam['subject']}] " if exam.get("subject") else ""
                upcoming_items.append((d, f"**{_fmt_dt(start_raw)}** — Zkoušení: {subj}{exam.get('title')}"))
    for ev in events:
        start_raw = ev.get("start")
        if start_raw:
            d = _parse_date(start_raw)
            if ref_date <= d <= horizon:
                upcoming_items.append((d, f"**{_fmt_dt(start_raw)}** — Akce: {ev.get('title')}"))

    if upcoming_items:
        upcoming_items.sort(key=lambda item: item[0])
        for _, text in upcoming_items:
            lines.append(f"- {text}")
    else:
        lines.append("_Žádné termíny v příštích 14 dnech._")
    lines.append("")

    lines.extend(["## Neuhrazené platby", ""])
    if unpaid:
        for req in unpaid:
            lines.append(f"- **{req.get('title')}** — {req.get('amount')} {req.get('currency', '')}")
    else:
        lines.append("_Všechny zobrazené platby jsou uhrazené nebo žádné nejsou._")
    lines.append("")

    lines.extend(["## Nejbližší rozvrh", ""])
    lessons_by_day: dict[date, list[dict[str, Any]]] = defaultdict(list)
    for lesson in lessons:
        if lesson.get("start"):
            lessons_by_day[_parse_date(lesson["start"])].append(lesson)
    future_days = [d for d in sorted(lessons_by_day) if d >= ref_date]
    target_day = future_days[0] if future_days else (max(lessons_by_day) if lessons_by_day else None)
    if target_day is not None:
        weekday = _WEEKDAYS_CS[target_day.weekday()]
        lines.append(f"**{weekday} {target_day.isoformat()}**")
        lines.append("")
        for lesson in sorted(lessons_by_day[target_day], key=lambda item: item.get("start") or ""):
            room = f" ({lesson['room']})" if lesson.get("room") else ""
            lines.append(
                f"- `{_fmt_time(lesson.get('start'))}–{_fmt_time(lesson.get('end'))}` **{lesson.get('subject', '-')}**{room}"
            )
    else:
        lines.append("_Žádné hodiny v rozvrhu._")
    lines.append("")

    return "\n".join(lines)


def render_outputs(
    snapshot: dict[str, Any],
    messages_dir: Path,
    output_dir: Path,
    *,
    event_links: dict[str, list[dict[str, Any]]] | None = None,
) -> None:
    """Write `summary.md`, `timetable.md`, `tasks.md`, and `messages.md` to `output_dir`."""
    output_dir.mkdir(parents=True, exist_ok=True)
    cached_messages = _load_cached_messages(messages_dir)

    (output_dir / "summary.md").write_text(_render_summary(snapshot), encoding="utf-8")
    (output_dir / "timetable.md").write_text(_render_timetable(snapshot), encoding="utf-8")
    (output_dir / "tasks.md").write_text(_render_tasks(snapshot, event_links), encoding="utf-8")
    (output_dir / "messages.md").write_text(
        _render_messages(snapshot, cached_messages), encoding="utf-8"
    )
