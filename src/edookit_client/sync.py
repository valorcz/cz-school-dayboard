"""Deterministic Edookit portal collector and local JSON storage."""

from __future__ import annotations

import asyncio
import json
import os
import tempfile
from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import asdict, is_dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import aiohttp
from pyedookit import (
    AuthError,
    EdookitClient,
    EdookitConnectionError,
    EdookitError,
    PORTAL_TZ,
    ParseError,
    TimetableWeek,
)
from pyedookit.parsers.events import parse_events
from pyedookit.parsers.timetable import parse_periods, parse_timetable

from .config import Config
from .export import build_dashboard_payload, export_web_data, load_cached_messages_map
from .family_calendar import (
    fetch_family_calendar,
    load_family_calendar,
    merge_and_save_family_calendar,
)
from .ics import generate_ics
from .linking import link_events_to_messages
from .markdown import render_outputs
from .session_store import build_client, get_authenticated_client, login_and_save
from .weather import fetch_weather, load_weather, save_weather

_CORE_SECTIONS = ("timetable", "events", "homework", "exams", "inbox", "payments", "grades")


def to_jsonable(value: Any) -> Any:
    """Convert dataclasses, datetimes, dates, times, and Decimals to JSON-safe values."""
    if is_dataclass(value) and not isinstance(value, type):
        return {k: to_jsonable(v) for k, v in asdict(value).items()}
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, list):
        return [to_jsonable(item) for item in value]
    if isinstance(value, dict):
        return {str(k): to_jsonable(v) for k, v in value.items()}
    return value


def write_json_atomic(path: Path, data: Any) -> None:
    """Write JSON atomically via a temporary file in the target directory."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}-", suffix=".tmp", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(tmp_path, path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def load_snapshot(data_dir: Path) -> dict[str, Any]:
    """Read `data/snapshot.json` from disk."""
    snapshot_path = data_dir / "snapshot.json"
    if not snapshot_path.exists():
        raise FileNotFoundError(f"Snapshot not found at {snapshot_path}. Run sync first.")
    return json.loads(snapshot_path.read_text(encoding="utf-8"))


async def _fetch_with_auth_fallback(
    fetch: Callable[[], Awaitable[Any]],
    config: Config,
    http: aiohttp.ClientSession,
    used_cached: bool,
    client_ref: list[EdookitClient],
) -> tuple[Any, bool]:
    """Execute a fetch, falling back once to a fresh login if a cached session fails AuthError."""
    try:
        return await fetch(), used_cached
    except AuthError:
        if not used_cached:
            raise
        fresh_session = await login_and_save(config, http)
        client_ref[0] = build_client(config, fresh_session, http)
        return await fetch(), False


def _parse_timetable_week_html(html: str) -> TimetableWeek:
    """Parse lessons and bell schedule from `/timetable/` HTML, allowing holiday weeks."""
    periods = parse_periods(html)
    try:
        lessons = parse_timetable(html)
    except ParseError:
        if not periods:
            raise
        lessons = []
    return TimetableWeek(lessons, periods)


def _week_date_signature(week: dict[str, Any] | None) -> tuple[str, ...]:
    lessons = (week or {}).get("lessons") or []
    return tuple(
        sorted(
            {
                str(lesson["start"])[:10]
                for lesson in lessons
                if isinstance(lesson, dict) and lesson.get("start")
            }
        )
    )


async def _collect_timetable_weeks(
    client_ref: list[EdookitClient],
    *,
    config: Config,
    http: aiohttp.ClientSession,
    used_cached: bool,
    errors: dict[str, str],
    effective_past: int,
    effective_future: int,
    stop_after_empty_weeks: int,
    week_delay_seconds: float,
) -> tuple[dict[str, Any], list[dict[str, Any]], bool]:
    """Fetch current, future, and past timetable weeks using stateful portal signals when available."""
    extra_timetable_weeks: list[dict[str, Any]] = []
    get_raw = getattr(client_ref[0], "_get", None)

    if callable(get_raw):

        async def fetch_page(params: dict[str, str | int]) -> dict[str, Any]:
            nonlocal used_cached
            html, used_cached = await _fetch_with_auth_fallback(
                lambda: client_ref[0]._get("/timetable/", params=params, ajax=True),  # noqa: SLF001
                config,
                http,
                used_cached,
                client_ref,
            )
            parsed = await asyncio.to_thread(_parse_timetable_week_html, html)
            return to_jsonable(parsed)

        try:
            timetable_week = await fetch_page({"do": "familyTimetable-resetFilter"})
        except EdookitError as err:
            errors["timetable"] = f"{type(err).__name__}: {err}"
            timetable_week = {"periods": [], "lessons": []}

        seen_week_sigs: set[tuple[str, ...]] = set()
        cur_sig = _week_date_signature(timetable_week)
        if cur_sig:
            seen_week_sigs.add(cur_sig)

        navigated = False
        try:
            for step in range(1, effective_future + 1):
                if week_delay_seconds > 0:
                    await asyncio.sleep(week_delay_seconds)
                try:
                    navigated = True
                    week = await fetch_page(
                        {"familyTimetable-value": 7, "do": "familyTimetable-changeFilter"}
                    )
                    sig = _week_date_signature(week)
                    if sig:
                        seen_week_sigs.add(sig)
                    extra_timetable_weeks.append(week)
                except EdookitError as err:
                    errors[f"timetable_week:+{step}"] = f"{type(err).__name__}: {err}"
                    break

            past_steps = effective_past
            if past_steps > 0 and navigated:
                if week_delay_seconds > 0:
                    await asyncio.sleep(week_delay_seconds)
                try:
                    await fetch_page({"do": "familyTimetable-resetFilter"})
                    navigated = False
                except EdookitError as err:
                    errors["timetable_prev"] = f"{type(err).__name__}: {err}"
                    past_steps = 0

            empty_streak = 0
            for step in range(1, past_steps + 1):
                if week_delay_seconds > 0:
                    await asyncio.sleep(week_delay_seconds)
                try:
                    navigated = True
                    week = await fetch_page(
                        {"familyTimetable-value": -7, "do": "familyTimetable-changeFilter"}
                    )
                except ParseError as err:
                    if step == 1:
                        errors["timetable_prev"] = f"{type(err).__name__}: {err}"
                    week = None
                except EdookitError as err:
                    errors[f"timetable_week:-{step}"] = f"{type(err).__name__}: {err}"
                    break

                sig = _week_date_signature(week)
                if isinstance(week, dict) and sig and sig not in seen_week_sigs:
                    seen_week_sigs.add(sig)
                    extra_timetable_weeks.append(week)
                    empty_streak = 0
                else:
                    empty_streak += 1
                    if stop_after_empty_weeks > 0 and empty_streak >= stop_after_empty_weeks:
                        break
        finally:
            if navigated:
                try:
                    await fetch_page({"do": "familyTimetable-resetFilter"})
                except EdookitError:
                    pass

        return timetable_week, extra_timetable_weeks, used_cached

    async def safe_offset(section: str, offset: int, default: Any) -> Any:
        nonlocal used_cached
        try:
            res, used_cached = await _fetch_with_auth_fallback(
                lambda off=offset: client_ref[0].get_timetable_week(off),
                config,
                http,
                used_cached,
                client_ref,
            )
            return to_jsonable(res)
        except EdookitError as err:
            errors[section] = f"{type(err).__name__}: {err}"
            return default

    timetable_week = await safe_offset("timetable", 0, {"periods": [], "lessons": []})
    for offset in range(1, effective_future + 1):
        if week_delay_seconds > 0:
            await asyncio.sleep(week_delay_seconds)
        week = await safe_offset(f"timetable_week:+{offset}", offset, None)
        if isinstance(week, dict):
            extra_timetable_weeks.append(week)

    empty_streak = 0
    for offset in range(-1, -effective_past - 1, -1):
        if week_delay_seconds > 0:
            await asyncio.sleep(week_delay_seconds)
        if offset == -1:
            week = await safe_offset("timetable_prev", offset, None)
        else:
            try:
                res, used_cached = await _fetch_with_auth_fallback(
                    lambda off=offset: client_ref[0].get_timetable_week(off),
                    config,
                    http,
                    used_cached,
                    client_ref,
                )
                week = to_jsonable(res)
            except ParseError:
                week = None
            except EdookitError as err:
                errors[f"timetable_week:{offset}"] = f"{type(err).__name__}: {err}"
                week = None

        lessons = (week or {}).get("lessons") or []
        if isinstance(week, dict):
            extra_timetable_weeks.append(week)
        if isinstance(week, dict) and lessons:
            empty_streak = 0
        else:
            empty_streak += 1
            if stop_after_empty_weeks > 0 and empty_streak >= stop_after_empty_weeks:
                break

    return timetable_week, extra_timetable_weeks, used_cached


async def collect_portal_data(
    client: EdookitClient,
    *,
    config: Config,
    http: aiohttp.ClientSession,
    used_cached: bool,
    max_messages: int = 10,
    include_unread: bool = False,
    past_weeks: int | None = None,
    future_weeks: int | None = None,
    stop_after_empty_weeks: int = 0,
    week_delay_seconds: float = 0.0,
) -> dict[str, Any]:
    """Fetch all supported portal sections and cache full message bodies."""
    errors: dict[str, str] = {}
    client_ref = [client]

    async def safe_fetch(
        section: str,
        fn: Callable[[EdookitClient], Awaitable[Any]],
        default: Any,
    ) -> Any:
        nonlocal used_cached
        try:
            result, used_cached = await _fetch_with_auth_fallback(
                lambda: fn(client_ref[0]), config, http, used_cached, client_ref
            )
            return to_jsonable(result)
        except EdookitError as err:
            errors[section] = f"{type(err).__name__}: {err}"
            return default

    effective_past = config.sync_past_weeks if past_weeks is None else max(0, past_weeks)
    effective_future = config.sync_future_weeks if future_weeks is None else max(0, future_weeks)
    timetable_week, extra_timetable_weeks, used_cached = await _collect_timetable_weeks(
        client_ref,
        config=config,
        http=http,
        used_cached=used_cached,
        errors=errors,
        effective_past=effective_past,
        effective_future=effective_future,
        stop_after_empty_weeks=stop_after_empty_weeks,
        week_delay_seconds=week_delay_seconds,
    )

    events = await safe_fetch("events", lambda c: c.get_events(), [])

    async def _fetch_archived_events(c: EdookitClient) -> Any:
        get_raw = getattr(c, "_get", None)
        if not callable(get_raw):
            return []
        archive_html = await get_raw("/timetable/archive", ajax=True)
        return await asyncio.to_thread(parse_events, archive_html)

    archived_events = await safe_fetch("events_archive", _fetch_archived_events, [])
    homework = await safe_fetch("homework", lambda c: c.get_homework(), [])
    exams = await safe_fetch("exams", lambda c: c.get_exams(), [])
    inbox = await safe_fetch("inbox", lambda c: c.get_inbox(), [])
    payments = await safe_fetch("payments", lambda c: c.get_payments(), None)
    grades = await safe_fetch("grades", lambda c: c.get_grades(), None)

    messages_dir = config.data_dir / "messages"
    messages_dir.mkdir(parents=True, exist_ok=True)
    fetched_message_ids: list[int] = []

    if max_messages > 0 and isinstance(inbox, list):
        for summary in inbox:
            if len(fetched_message_ids) >= max_messages:
                break
            msg_id = summary.get("id")
            if not isinstance(msg_id, int):
                continue
            msg_path = messages_dir / f"{msg_id}.json"
            if msg_path.exists():
                continue
            if summary.get("unread") and not include_unread:
                continue
            try:
                detail = await client_ref[0].get_message(msg_id)
                write_json_atomic(msg_path, to_jsonable(detail))
                fetched_message_ids.append(msg_id)
            except EdookitError as err:
                errors[f"message:{msg_id}"] = f"{type(err).__name__}: {err}"

    snapshot: dict[str, Any] = {
        "synced_at": datetime.now(PORTAL_TZ).isoformat(),
        "school": config.school,
        "school_name": config.school_name or config.school,
        "base_url": config.base_url,
        "timetable": timetable_week,
        "extra_timetable_weeks": extra_timetable_weeks,
        "events": events,
        "archived_events": archived_events,
        "homework": homework,
        "exams": exams,
        "inbox": inbox,
        "payments": payments,
        "grades": grades,
        "fetched_message_ids": fetched_message_ids,
        "errors": errors,
    }
    return snapshot


def load_events_history(data_dir: Path) -> list[dict[str, Any]]:
    """Read `data/events_history.json` if present, returning an empty list otherwise."""
    history_path = data_dir / "events_history.json"
    if not history_path.exists():
        return []
    try:
        loaded = json.loads(history_path.read_text(encoding="utf-8"))
        return [item for item in loaded if isinstance(item, dict)] if isinstance(loaded, list) else []
    except (OSError, ValueError):
        return []


def merge_events_history(
    data_dir: Path,
    current_events: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Merge current events into persistent `data/events_history.json` keyed by `id`."""
    by_id: dict[str, dict[str, Any]] = {}
    for ev in load_events_history(data_dir):
        ev_id = ev.get("id")
        if ev_id is not None:
            by_id[str(ev_id)] = ev

    for ev in current_events:
        if not isinstance(ev, dict):
            continue
        ev_id = ev.get("id")
        if ev_id is not None:
            key = str(ev_id)
            prev = by_id.get(key)
            if prev and not ev.get("description") and prev.get("description"):
                merged_ev = {**ev, "description": prev["description"]}
            else:
                merged_ev = ev
            by_id[key] = merged_ev

    merged = sorted(
        by_id.values(),
        key=lambda item: (str(item.get("start") or ""), str(item.get("id") or "")),
    )
    write_json_atomic(data_dir / "events_history.json", merged)
    return merged


def _has_text(value: Any) -> bool:
    return bool(isinstance(value, str) and value.strip())


def load_timetable_history(data_dir: Path) -> dict[str, Any]:
    """Read `data/timetable_history.json` if present, returning an empty structure otherwise."""
    default: dict[str, Any] = {
        "schema_version": 1,
        "retention_days": 730,
        "updated_at": None,
        "periods": [],
        "lessons": [],
    }
    history_path = data_dir / "timetable_history.json"
    if not history_path.exists():
        return default
    try:
        loaded = json.loads(history_path.read_text(encoding="utf-8"))
        if not isinstance(loaded, dict):
            return default
        periods = loaded.get("periods")
        lessons = loaded.get("lessons")
        return {
            "schema_version": 1,
            "retention_days": int(loaded.get("retention_days") or 730),
            "updated_at": loaded.get("updated_at"),
            "periods": [p for p in periods if isinstance(p, dict)] if isinstance(periods, list) else [],
            "lessons": [
                item for item in lessons if isinstance(item, dict) and item.get("start")
            ]
            if isinstance(lessons, list)
            else [],
        }
    except (OSError, ValueError, TypeError):
        return default


def merge_timetable_history(
    data_dir: Path,
    weeks: list[dict[str, Any]],
    *,
    retention_days: int = 730,
    reference_date: date | None = None,
    updated_at: str | None = None,
) -> dict[str, Any]:
    """Merge timetable weeks into persistent `data/timetable_history.json` preserving lesson notes."""
    prev_history = load_timetable_history(data_dir)
    periods: list[dict[str, Any]] = []
    fresh_lessons: list[dict[str, Any]] = []

    for week in weeks:
        if not isinstance(week, dict):
            continue
        if not periods:
            week_periods = week.get("periods")
            if isinstance(week_periods, list) and week_periods:
                periods = [p for p in week_periods if isinstance(p, dict)]
        week_lessons = week.get("lessons")
        if isinstance(week_lessons, list):
            for lesson in week_lessons:
                if isinstance(lesson, dict) and lesson.get("start"):
                    fresh_lessons.append(lesson)

    if not periods:
        periods = prev_history.get("periods") or []

    prev_by_day: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for lesson in prev_history.get("lessons") or []:
        day = str(lesson["start"])[:10]
        prev_by_day[day].append(lesson)

    fresh_by_day: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for lesson in fresh_lessons:
        day = str(lesson["start"])[:10]
        fresh_by_day[day].append(lesson)

    merged_by_day: dict[str, list[dict[str, Any]]] = {}
    for day, lessons in prev_by_day.items():
        if day not in fresh_by_day:
            merged_by_day[day] = list(lessons)

    for day, day_fresh in fresh_by_day.items():
        deduped: dict[tuple[str, str, str, str, str], dict[str, Any]] = {}
        for lesson in day_fresh:
            key = (
                str(lesson.get("start") or ""),
                str(lesson.get("end") or ""),
                str(lesson.get("subject") or ""),
                str(lesson.get("code") or ""),
                str(lesson.get("group") or ""),
            )
            existing = deduped.get(key)
            if existing is None or (_has_text(lesson.get("note")) and not _has_text(existing.get("note"))):
                deduped[key] = lesson

        prev_day = prev_by_day.get(day, [])
        prev_note_exact: dict[tuple[str, str, str], str] = {}
        prev_note_loose: dict[tuple[str, str], str] = {}
        for prev_lesson in prev_day:
            if not _has_text(prev_lesson.get("note")):
                continue
            p_start = str(prev_lesson.get("start") or "")
            p_subj = str(prev_lesson.get("subject") or "")
            p_group = str(prev_lesson.get("group") or "")
            prev_note_exact[(p_start, p_subj, p_group)] = str(prev_lesson["note"])
            prev_note_loose[(p_start, p_subj)] = str(prev_lesson["note"])

        day_merged: list[dict[str, Any]] = []
        fresh_starts: set[str] = set()
        for lesson in deduped.values():
            l_start = str(lesson.get("start") or "")
            l_subj = str(lesson.get("subject") or "")
            l_group = str(lesson.get("group") or "")
            fresh_starts.add(l_start)
            if not _has_text(lesson.get("note")):
                carried = prev_note_exact.get((l_start, l_subj, l_group)) or prev_note_loose.get(
                    (l_start, l_subj)
                )
                if carried:
                    lesson = {**lesson, "note": carried}
            day_merged.append(lesson)

        for prev_lesson in prev_day:
            if _has_text(prev_lesson.get("note")) and str(prev_lesson.get("start") or "") not in fresh_starts:
                day_merged.append(prev_lesson)

        merged_by_day[day] = day_merged

    all_merged = [lesson for day_lessons in merged_by_day.values() for lesson in day_lessons]
    if retention_days > 0:
        ref_date = reference_date or date.today()
        cutoff_iso = (ref_date - timedelta(days=retention_days)).isoformat()
        all_merged = [lesson for lesson in all_merged if str(lesson["start"])[:10] >= cutoff_iso]

    all_merged.sort(
        key=lambda item: (
            str(item.get("start") or ""),
            str(item.get("end") or ""),
            str(item.get("subject") or ""),
            str(item.get("group") or ""),
        )
    )

    result: dict[str, Any] = {
        "schema_version": 1,
        "retention_days": retention_days,
        "updated_at": updated_at if updated_at is not None else prev_history.get("updated_at"),
        "periods": periods,
        "lessons": all_merged,
    }
    write_json_atomic(data_dir / "timetable_history.json", result)
    return result


def load_inbox_history(data_dir: Path) -> list[dict[str, Any]]:
    """Read `data/inbox_history.json` if present, returning an empty list otherwise."""
    history_path = data_dir / "inbox_history.json"
    if not history_path.exists():
        return []
    try:
        loaded = json.loads(history_path.read_text(encoding="utf-8"))
        return [item for item in loaded if isinstance(item, dict)] if isinstance(loaded, list) else []
    except (OSError, ValueError):
        return []


def merge_inbox_history(
    data_dir: Path,
    current_inbox: list[dict[str, Any]],
    cached_messages: dict[int, dict[str, Any]],
    *,
    inbox_failed: bool = False,
) -> list[dict[str, Any]]:
    """Merge live inbox summaries with archived messages and cached full bodies."""
    by_id: dict[int, dict[str, Any]] = {}
    for msg in load_inbox_history(data_dir):
        msg_id = msg.get("id")
        if isinstance(msg_id, int):
            by_id[msg_id] = msg

    live_ids = {
        msg["id"]
        for msg in current_inbox
        if isinstance(msg, dict) and isinstance(msg.get("id"), int)
    }

    if not inbox_failed:
        for msg_id, prev in list(by_id.items()):
            if msg_id not in live_ids:
                updated = {**prev, "archived": True}
                if msg_id in cached_messages:
                    updated["unread"] = False
                by_id[msg_id] = updated

    for msg in current_inbox:
        if not isinstance(msg, dict):
            continue
        msg_id = msg.get("id")
        if not isinstance(msg_id, int):
            continue
        prev = by_id.get(msg_id)
        merged_msg = {**msg, "archived": False}
        if prev and not merged_msg.get("preview") and prev.get("preview"):
            merged_msg["preview"] = prev["preview"]
        by_id[msg_id] = merged_msg

    for msg_id, detail in cached_messages.items():
        if msg_id not in by_id:
            collapsed = " ".join(str(detail.get("body_text") or "").split())
            preview = collapsed[:180]
            by_id[msg_id] = {
                "id": msg_id,
                "subject": detail.get("subject") or "",
                "sender": detail.get("sender") or "",
                "sent": detail.get("sent") or "",
                "preview": preview,
                "unread": False,
                "archived": True,
            }

    merged = sorted(
        by_id.values(),
        key=lambda item: (str(item.get("sent") or ""), int(item.get("id") or 0)),
        reverse=True,
    )
    write_json_atomic(data_dir / "inbox_history.json", merged)
    return merged


def materialize_outputs(
    snapshot: dict[str, Any],
    data_dir: Path,
    *,
    retention_days: int | None = None,
    school_name: str | None = None,
) -> Path:
    """Persist snapshot JSON and regenerate Markdown, ICS, and static web outputs."""
    write_json_atomic(data_dir / "snapshot.json", snapshot)
    combined_events = [
        *(snapshot.get("archived_events") or []),
        *(snapshot.get("events") or []),
    ]
    events_history = merge_events_history(data_dir, combined_events)
    messages_dir = data_dir / "messages"
    cached_messages = load_cached_messages_map(messages_dir)
    inbox_failed = "inbox" in (snapshot.get("errors") or {})
    inbox_history = merge_inbox_history(
        data_dir,
        snapshot.get("inbox") or [],
        cached_messages,
        inbox_failed=inbox_failed,
    )
    synced_raw = snapshot.get("synced_at")
    ref_date = datetime.fromisoformat(str(synced_raw)).date() if synced_raw else None
    effective_retention = 730 if retention_days is None else retention_days
    timetable_weeks = [
        snapshot.get("timetable") or {},
        *(snapshot.get("extra_timetable_weeks") or []),
    ]
    timetable_history = merge_timetable_history(
        data_dir,
        timetable_weeks,
        retention_days=effective_retention,
        reference_date=ref_date,
        updated_at=synced_raw,
    )
    event_links = link_events_to_messages(
        events_history,
        inbox_history,
        cached_messages,
    )
    output_dir = data_dir / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    render_outputs(snapshot, messages_dir, output_dir, event_links=event_links)
    ics_content = generate_ics(snapshot, event_links=event_links)
    (output_dir / "school.ics").write_text(ics_content, encoding="utf-8", newline="")
    web_dir = output_dir / "web"
    web_dir.mkdir(parents=True, exist_ok=True)
    (web_dir / "school.ics").write_text(ics_content, encoding="utf-8", newline="")
    weather = load_weather(data_dir)
    family_calendar = load_family_calendar(data_dir)
    payload = build_dashboard_payload(
        snapshot,
        messages_dir,
        events_history,
        event_links=event_links,
        weather=weather,
        timetable_history=timetable_history,
        inbox_history=inbox_history,
        school_name=school_name,
        family_calendar=family_calendar,
    )
    export_web_data(payload, web_dir)
    return output_dir


def merge_and_save_weather(data_dir: Path, fresh: dict[str, Any]) -> dict[str, Any]:
    """Persist weather while preserving cached sources on partial or total failure."""
    prev = load_weather(data_dir)
    if prev is not None:
        fresh_om = fresh.get("open_meteo")
        fresh_alojz = fresh.get("alojz")
        if fresh_om is None and fresh_alojz is None:
            return prev
        merged = {
            **fresh,
            "open_meteo": fresh_om if fresh_om is not None else prev.get("open_meteo"),
            "alojz": fresh_alojz if fresh_alojz is not None else prev.get("alojz"),
        }
        save_weather(data_dir, merged)
        return merged

    save_weather(data_dir, fresh)
    return fresh


async def sync_family_calendar(config: Config) -> dict[str, Any] | None:
    """Fetch configured family iCal feed, persist `data/family_calendar.json`, and update `data.json`."""
    fresh = await fetch_family_calendar(config)
    saved = merge_and_save_family_calendar(config.data_dir, fresh)
    if (config.data_dir / "snapshot.json").exists():
        materialize_outputs(
            load_snapshot(config.data_dir),
            config.data_dir,
            retention_days=config.timetable_retention_days,
            school_name=config.school_name or config.school,
        )
    return saved


async def sync_weather(config: Config) -> dict[str, Any]:
    """Fetch Open-Meteo + Alojz.cz forecasts, persist `data/weather.json`, and update `data.json`."""
    fresh = await fetch_weather(config)
    weather = merge_and_save_weather(config.data_dir, fresh)
    if config.family_ical_url:
        fresh_cal = await fetch_family_calendar(config)
        merge_and_save_family_calendar(config.data_dir, fresh_cal)
    if (config.data_dir / "snapshot.json").exists():
        materialize_outputs(
            load_snapshot(config.data_dir),
            config.data_dir,
            retention_days=config.timetable_retention_days,
            school_name=config.school_name or config.school,
        )
    return weather


async def sync_portal(
    config: Config,
    *,
    max_messages: int = 10,
    include_unread: bool = False,
    force_login: bool = False,
    past_weeks: int | None = None,
    future_weeks: int | None = None,
) -> dict[str, Any]:
    """Authenticate, collect portal data, persist snapshot, and render outputs."""
    async with aiohttp.ClientSession(cookie_jar=aiohttp.DummyCookieJar()) as http:
        client, used_cached = await get_authenticated_client(
            config, http, force_login=force_login
        )
        snapshot = await collect_portal_data(
            client,
            config=config,
            http=http,
            used_cached=used_cached,
            max_messages=max_messages,
            include_unread=include_unread,
            past_weeks=past_weeks,
            future_weeks=future_weeks,
        )

    errors = snapshot.get("errors") or {}
    if all(sec in errors for sec in _CORE_SECTIONS) and (config.data_dir / "snapshot.json").exists():
        raise EdookitConnectionError(
            "All portal sections failed to sync; preserved existing snapshot.json."
        )

    fresh_weather = await fetch_weather(config)
    merge_and_save_weather(config.data_dir, fresh_weather)
    if config.family_ical_url:
        fresh_cal = await fetch_family_calendar(config)
        merge_and_save_family_calendar(config.data_dir, fresh_cal)
    materialize_outputs(
        snapshot,
        config.data_dir,
        retention_days=config.timetable_retention_days,
        school_name=config.school_name or config.school,
    )
    return snapshot


async def backfill_portal(
    config: Config,
    *,
    weeks: int = 52,
    stop_after_empty: int = 12,
    max_messages: int = 200,
    include_unread: bool = False,
    force_login: bool = False,
    week_delay_seconds: float = 0.1,
) -> dict[str, Any]:
    """Backfill historical timetable weeks and uncached read messages into local archives."""
    async with aiohttp.ClientSession(cookie_jar=aiohttp.DummyCookieJar()) as http:
        client, used_cached = await get_authenticated_client(
            config, http, force_login=force_login
        )
        snapshot = await collect_portal_data(
            client,
            config=config,
            http=http,
            used_cached=used_cached,
            max_messages=max_messages,
            include_unread=include_unread,
            past_weeks=weeks,
            future_weeks=config.sync_future_weeks,
            stop_after_empty_weeks=stop_after_empty,
            week_delay_seconds=week_delay_seconds,
        )

    errors = snapshot.get("errors") or {}
    if all(sec in errors for sec in _CORE_SECTIONS) and (config.data_dir / "snapshot.json").exists():
        raise EdookitConnectionError(
            "All portal sections failed to backfill; preserved existing snapshot.json."
        )

    fresh_weather = await fetch_weather(config)
    merge_and_save_weather(config.data_dir, fresh_weather)
    if config.family_ical_url:
        fresh_cal = await fetch_family_calendar(config)
        merge_and_save_family_calendar(config.data_dir, fresh_cal)
    materialize_outputs(
        snapshot,
        config.data_dir,
        retention_days=config.timetable_retention_days,
        school_name=config.school_name or config.school,
    )
    return snapshot
