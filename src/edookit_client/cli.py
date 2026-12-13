"""Command-line interface for edookit-client."""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import Any

import aiohttp
from pyedookit import CAPTURE_PAGES, EdookitError

from .config import Config, load_config
from .export import load_cached_messages_map
from .family_calendar import load_family_calendar
from .linking import normalize_cs
from .server import run_server
from .session_store import get_authenticated_client
from .sync import (
    backfill_portal,
    load_events_history,
    load_inbox_history,
    load_snapshot,
    load_timetable_history,
    materialize_outputs,
    sync_family_calendar,
    sync_portal,
    sync_weather,
)

_SUBCOMMANDS = {
    "sync",
    "backfill",
    "summary",
    "web",
    "weather",
    "calendar",
    "capture",
    "search",
    "serve",
}

_EXTRA_CAPTURE_PATHS: dict[str, tuple[str, bool]] = {
    "events": ("/timetable/upcoming", True),
    "payments": ("/payments/", True),
    "inbox": ("/overview/updates", False),
    "grades_listing": ("/evaluation/listing", False),
    "grades_subjects": ("/evaluation/", False),
}


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="edookit-client",
        description="Deterministic Python client for the Edookit parent portal.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sync_cmd = sub.add_parser("sync", help="Fetch portal data and generate Markdown/ICS outputs.")
    sync_cmd.add_argument(
        "--max-messages",
        type=int,
        default=10,
        help="Maximum number of uncached read messages to fetch in full (default: 10).",
    )
    sync_cmd.add_argument(
        "--include-unread",
        action="store_true",
        help="Also fetch full bodies of unread messages (marks them read on Edookit).",
    )
    sync_cmd.add_argument(
        "--force-login",
        action="store_true",
        help="Ignore cached session and perform a fresh login.",
    )
    sync_cmd.add_argument(
        "--past-weeks",
        type=int,
        default=None,
        help="Number of past timetable weeks to fetch (default: EDOOKIT_SYNC_PAST_WEEKS).",
    )
    sync_cmd.add_argument(
        "--future-weeks",
        type=int,
        default=None,
        help="Number of future timetable weeks to fetch (default: EDOOKIT_SYNC_FUTURE_WEEKS).",
    )

    backfill_cmd = sub.add_parser(
        "backfill",
        help="Fetch historical timetable weeks and remaining read messages into local archives.",
    )
    backfill_cmd.add_argument(
        "--weeks",
        type=int,
        default=52,
        help="Number of past weeks to walk back (default: 52).",
    )
    backfill_cmd.add_argument(
        "--stop-after-empty",
        type=int,
        default=12,
        help="Stop walking back after this many consecutive empty weeks (default: 12).",
    )
    backfill_cmd.add_argument(
        "--max-messages",
        type=int,
        default=200,
        help="Maximum number of uncached read messages to fetch in full (default: 200).",
    )
    backfill_cmd.add_argument(
        "--include-unread",
        action="store_true",
        help="Also fetch full bodies of unread messages (marks them read on Edookit).",
    )
    backfill_cmd.add_argument(
        "--force-login",
        action="store_true",
        help="Ignore cached session and perform a fresh login.",
    )

    search_cmd = sub.add_parser(
        "search",
        help="Search offline timetable lessons/notes, archived messages, and events.",
    )
    search_cmd.add_argument(
        "query",
        nargs="?",
        default="",
        help="Diacritics-insensitive search query.",
    )
    search_cmd.add_argument(
        "--type",
        dest="search_type",
        choices=("all", "lessons", "messages", "events"),
        default="all",
        help="Archive section to search (default: all).",
    )
    search_cmd.add_argument(
        "--from",
        dest="date_from",
        default=None,
        help="Include items from this date onward (YYYY-MM-DD).",
    )
    search_cmd.add_argument(
        "--to",
        dest="date_to",
        default=None,
        help="Include items up to this date (YYYY-MM-DD).",
    )
    search_cmd.add_argument(
        "--subject",
        default=None,
        help="Filter lessons by subject substring.",
    )
    search_cmd.add_argument(
        "--limit",
        type=int,
        default=30,
        help="Maximum results to print (default: 30).",
    )

    sub.add_parser(
        "summary",
        help="Regenerate Markdown/ICS/web outputs from data/snapshot.json and print summary.md.",
    )

    sub.add_parser(
        "web",
        help="Export normalized data.json for the Svelte web dashboard from data/snapshot.json.",
    )

    sub.add_parser(
        "weather",
        help="Fetch Open-Meteo + Alojz.cz weather and rebuild the static web dashboard.",
    )

    sub.add_parser(
        "calendar",
        help="Fetch configured family Google iCal feed and rebuild the static web dashboard.",
    )

    capture_cmd = sub.add_parser(
        "capture",
        help="Capture raw portal HTML pages into .local/captures/ for parser debugging.",
    )
    capture_cmd.add_argument(
        "--force-login",
        action="store_true",
        help="Ignore cached session and perform a fresh login.",
    )

    serve_cmd = sub.add_parser(
        "serve",
        help="Serve the web dashboard and run periodic background portal/weather syncs.",
    )
    serve_cmd.add_argument(
        "--host",
        default=None,
        help="Bind host (default: EDOOKIT_HOST or 127.0.0.1).",
    )
    serve_cmd.add_argument(
        "--port",
        type=int,
        default=None,
        help="Bind port (default: EDOOKIT_PORT or 8000).",
    )
    serve_cmd.add_argument(
        "--static-dir",
        type=Path,
        default=None,
        help="Directory containing built web assets (default: EDOOKIT_STATIC_DIR or data/output/web).",
    )
    serve_cmd.add_argument(
        "--sync-interval",
        type=int,
        default=None,
        help="Portal sync interval in minutes, 0 disables (default: EDOOKIT_SYNC_INTERVAL_MINUTES or 60).",
    )
    serve_cmd.add_argument(
        "--weather-interval",
        type=int,
        default=None,
        help="Weather sync interval in minutes, 0 disables (default: EDOOKIT_WEATHER_INTERVAL_MINUTES or 30).",
    )
    serve_cmd.add_argument(
        "--max-messages",
        type=int,
        default=None,
        help="Maximum uncached read messages per sync (default: EDOOKIT_MAX_MESSAGES or 10).",
    )
    serve_cmd.add_argument(
        "--include-unread",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Also fetch full bodies of unread messages (default: EDOOKIT_INCLUDE_UNREAD or false).",
    )
    serve_cmd.add_argument(
        "--backfill-on-first-run",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Backfill history when timetable_history.json does not exist yet (default: true).",
    )
    serve_cmd.add_argument(
        "--backfill-weeks",
        type=int,
        default=None,
        help="Weeks to walk back during initial backfill (default: EDOOKIT_BACKFILL_WEEKS or 52).",
    )
    return parser


def _normalize_argv(argv: Sequence[str] | None) -> list[str]:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        return ["sync"]
    if args[0] in _SUBCOMMANDS or args[0] in {"-h", "--help"}:
        return args
    return ["sync", *args]


def _week_monday_iso(day_iso: str) -> str:
    d = date.fromisoformat(day_iso[:10])
    return date.fromordinal(d.toordinal() - d.weekday()).isoformat()


def _print_sync_report(snapshot: dict[str, Any], output_dir: Path, data_dir: Path | None = None) -> None:
    lessons = (snapshot.get("timetable") or {}).get("lessons") or []
    events = snapshot.get("events") or []
    homework = snapshot.get("homework") or []
    open_hw = [hw for hw in homework if not hw.get("done")]
    exams = snapshot.get("exams") or []
    inbox = snapshot.get("inbox") or []
    unread = [m for m in inbox if m.get("unread")]
    grades = (snapshot.get("grades") or {}).get("grades") or []
    errors = snapshot.get("errors") or {}

    print(f"Synced {snapshot.get('base_url')} at {snapshot.get('synced_at')}")
    print(
        f"Collected: {len(lessons)} lessons, {len(events)} events, "
        f"{len(open_hw)}/{len(homework)} open homework, {len(exams)} exams, "
        f"{len(inbox)} messages ({len(unread)} unread), {len(grades)} grades"
    )
    resolved_data_dir = data_dir if data_dir is not None else output_dir.parent
    tt_hist = load_timetable_history(resolved_data_dir)
    hist_lessons = tt_hist.get("lessons") or []
    weeks_count = len({_week_monday_iso(str(item["start"])) for item in hist_lessons if item.get("start")})
    noted_count = sum(1 for item in hist_lessons if str(item.get("note") or "").strip())
    inbox_hist = load_inbox_history(resolved_data_dir)
    events_hist = load_events_history(resolved_data_dir)
    print(
        f"Archive: {weeks_count} timetable weeks ({noted_count}/{len(hist_lessons)} lessons with notes), "
        f"{len(inbox_hist)} messages, {len(events_hist)} events"
    )
    if snapshot.get("fetched_message_ids"):
        print(f"Fetched full bodies for message IDs: {snapshot['fetched_message_ids']}")
    print(f"Outputs written to: {output_dir}")
    for name in ("summary.md", "timetable.md", "tasks.md", "messages.md", "school.ics", "web/data.json"):
        print(f"  - {output_dir / name}")

    if unread:
        print("Unread messages:")
        for msg in unread[:5]:
            print(f"  * [{msg.get('sent')}] {msg.get('subject')} ({msg.get('sender')})")

    if errors:
        print("Section warnings:")
        for section, err in sorted(errors.items()):
            print(f"  ! {section}: {err}")


def _matches_tokens(tokens: list[str], *fields: Any) -> bool:
    if not tokens:
        return True
    hay = normalize_cs(" ".join(str(f) for f in fields if f is not None))
    return all(tok in hay for tok in tokens)


def _date_in_range(day_iso: str, date_from: str | None, date_to: str | None) -> bool:
    if date_from and day_iso < date_from:
        return False
    if date_to and day_iso > date_to:
        return False
    return True


def _load_optional_snapshot(data_dir: Path) -> dict[str, Any]:
    if not (data_dir / "snapshot.json").exists():
        return {}
    try:
        return load_snapshot(data_dir)
    except (OSError, ValueError):
        return {}


def search_archive(
    data_dir: Path,
    *,
    query: str = "",
    search_type: str = "all",
    date_from: str | None = None,
    date_to: str | None = None,
    subject: str | None = None,
    limit: int = 30,
) -> list[dict[str, Any]]:
    """Search offline archived lessons, messages, and events without case/diacritics sensitivity."""
    tokens = normalize_cs(query).split()
    subject_norm = normalize_cs(subject) if subject else ""
    fallback_snapshot: dict[str, Any] | None = None
    results: list[dict[str, Any]] = []

    if search_type in ("all", "lessons"):
        tt_hist = load_timetable_history(data_dir)
        lessons = tt_hist.get("lessons") or []
        if not lessons:
            fallback_snapshot = _load_optional_snapshot(data_dir)
            lessons = (fallback_snapshot.get("timetable") or {}).get("lessons") or []
        for lesson in sorted(lessons, key=lambda item: str(item.get("start") or ""), reverse=True):
            start_raw = str(lesson.get("start") or "")
            day_iso = start_raw[:10]
            if not day_iso or not _date_in_range(day_iso, date_from, date_to):
                continue
            subj = str(lesson.get("subject") or "")
            if subject_norm and subject_norm not in normalize_cs(subj):
                continue
            if not _matches_tokens(
                tokens,
                subj,
                lesson.get("note"),
                lesson.get("teacher"),
                lesson.get("room"),
                lesson.get("group"),
                lesson.get("code"),
                day_iso,
            ):
                continue
            results.append(
                {
                    "type": "lesson",
                    "sort_key": start_raw,
                    "day": day_iso,
                    "time": f"{start_raw[11:16]}–{str(lesson.get('end') or '')[11:16]}",
                    "subject": subj,
                    "teacher": lesson.get("teacher") or "",
                    "room": lesson.get("room") or "",
                    "note": lesson.get("note") or "",
                }
            )

    if search_type in ("all", "messages"):
        inbox_hist = load_inbox_history(data_dir)
        if not inbox_hist:
            if fallback_snapshot is None:
                fallback_snapshot = _load_optional_snapshot(data_dir)
            inbox_hist = fallback_snapshot.get("inbox") or []
        cached_messages = load_cached_messages_map(data_dir / "messages")
        for msg in sorted(inbox_hist, key=lambda item: str(item.get("sent") or ""), reverse=True):
            sent_raw = str(msg.get("sent") or "")
            day_iso = sent_raw[:10]
            if day_iso and not _date_in_range(day_iso, date_from, date_to):
                continue
            msg_id = msg.get("id")
            detail = cached_messages.get(msg_id) if isinstance(msg_id, int) else None
            body_text = str(detail.get("body_text") or "") if detail else ""
            recipients = str(detail.get("recipients") or "") if detail else ""
            if not _matches_tokens(
                tokens,
                msg.get("subject"),
                msg.get("sender"),
                recipients,
                msg.get("preview"),
                body_text,
                day_iso,
            ):
                continue
            results.append(
                {
                    "type": "message",
                    "sort_key": sent_raw,
                    "id": msg_id,
                    "day": day_iso,
                    "subject": msg.get("subject") or "(bez předmětu)",
                    "sender": msg.get("sender") or "",
                    "preview": msg.get("preview") or "",
                    "body_text": body_text,
                    "archived": bool(msg.get("archived")),
                }
            )

    if search_type in ("all", "events"):
        events_hist = load_events_history(data_dir)
        if not events_hist:
            if fallback_snapshot is None:
                fallback_snapshot = _load_optional_snapshot(data_dir)
            events_hist = fallback_snapshot.get("events") or []
        for ev in sorted(events_hist, key=lambda item: str(item.get("start") or ""), reverse=True):
            start_raw = str(ev.get("start") or "")
            end_raw = str(ev.get("end") or start_raw)
            start_day = start_raw[:10]
            end_day = end_raw[:10]
            if date_from and end_day < date_from:
                continue
            if date_to and start_day > date_to:
                continue
            if not _matches_tokens(
                tokens,
                ev.get("title"),
                ev.get("description"),
                ev.get("created_by"),
                start_day,
            ):
                continue
            results.append(
                {
                    "type": "event",
                    "sort_key": start_raw,
                    "id": ev.get("id"),
                    "day": start_day,
                    "end_day": end_day,
                    "title": ev.get("title") or "Událost",
                    "description": ev.get("description") or "",
                    "created_by": ev.get("created_by") or "",
                }
            )

        family_cal = load_family_calendar(data_dir)
        for ev in (family_cal or {}).get("events") or []:
            start_raw = str(ev.get("start") or "")
            end_raw = str(ev.get("end") or start_raw)
            start_day = start_raw[:10]
            end_day = end_raw[:10]
            if date_from and end_day < date_from:
                continue
            if date_to and start_day > date_to:
                continue
            if not _matches_tokens(
                tokens,
                ev.get("title"),
                ev.get("description"),
                ev.get("location"),
                ev.get("calendar_name"),
                start_day,
            ):
                continue
            results.append(
                {
                    "type": "family_event",
                    "sort_key": start_raw,
                    "id": ev.get("id"),
                    "day": start_day,
                    "end_day": end_day,
                    "title": ev.get("title") or "Událost",
                    "description": ev.get("description") or "",
                    "location": ev.get("location") or "",
                }
            )

    if search_type in ("all", "events"):
        results.sort(key=lambda item: str(item.get("sort_key") or ""), reverse=True)
    return results[: max(0, limit)] if limit > 0 else results


def _print_search_results(results: list[dict[str, Any]]) -> None:
    if not results:
        print("No matching archive entries found.")
        return
    for item in results:
        kind = item["type"]
        if kind == "lesson":
            note_part = f" — {item['note']}" if item.get("note") else ""
            teacher_part = f" ({item['teacher']})" if item.get("teacher") else ""
            print(f"[lesson] {item['day']} {item['time']} | {item['subject']}{teacher_part}{note_part}")
        elif kind == "message":
            arch = " [archived]" if item.get("archived") else ""
            excerpt = " ".join((item.get("body_text") or item.get("preview") or "").split())[:140]
            excerpt_part = f" — {excerpt}" if excerpt else ""
            print(f"[message:{item.get('id')}]{arch} {item['day']} | {item['subject']} ({item['sender']}){excerpt_part}")
        elif kind == "event":
            when = item["day"] if item["day"] == item["end_day"] else f"{item['day']} -> {item['end_day']}"
            desc = " ".join(str(item.get("description") or "").split())[:140]
            desc_part = f" — {desc}" if desc else ""
            print(f"[event:{item.get('id')}] {when} | {item['title']}{desc_part}")
        elif kind == "family_event":
            when = item["day"] if item["day"] == item["end_day"] else f"{item['day']} -> {item['end_day']}"
            loc_part = f" @ {item['location']}" if item.get("location") else ""
            desc = " ".join(str(item.get("description") or "").split())[:140]
            desc_part = f" — {desc}" if desc else ""
            print(f"[family-event] {when} | {item['title']}{loc_part}{desc_part}")


async def _run_capture(config: Config, *, force_login: bool = False) -> Path:
    captures_dir = config.session_file.parent / "captures"
    captures_dir.mkdir(parents=True, exist_ok=True)

    async with aiohttp.ClientSession(cookie_jar=aiohttp.DummyCookieJar()) as http:
        client, _ = await get_authenticated_client(config, http, force_login=force_login)

        pages: dict[str, str] = {}
        pages["timetable"] = await client.fetch_timetable_html(0)

        for name in CAPTURE_PAGES:
            try:
                pages[name] = await client.fetch_page(name)
            except EdookitError as err:
                print(f"Warning: capture {name} failed: {err}", file=sys.stderr)

        for name, (path, ajax) in _EXTRA_CAPTURE_PATHS.items():
            try:
                pages[name] = await client._get(path, ajax=ajax)  # noqa: SLF001
            except EdookitError as err:
                print(f"Warning: capture {name} failed: {err}", file=sys.stderr)

        for name, html in pages.items():
            (captures_dir / f"{name}.html").write_text(html, encoding="utf-8")

    return captures_dir


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(_normalize_argv(argv))
    config = load_config()

    if args.command == "sync":
        snapshot = asyncio.run(
            sync_portal(
                config,
                max_messages=max(0, args.max_messages),
                include_unread=args.include_unread,
                force_login=args.force_login,
                past_weeks=args.past_weeks,
                future_weeks=args.future_weeks,
            )
        )
        _print_sync_report(snapshot, config.data_dir / "output", data_dir=config.data_dir)
        return 0

    if args.command == "backfill":
        snapshot = asyncio.run(
            backfill_portal(
                config,
                weeks=max(0, args.weeks),
                stop_after_empty=max(0, args.stop_after_empty),
                max_messages=max(0, args.max_messages),
                include_unread=args.include_unread,
                force_login=args.force_login,
            )
        )
        _print_sync_report(snapshot, config.data_dir / "output", data_dir=config.data_dir)
        return 0

    if args.command == "search":
        results = search_archive(
            config.data_dir,
            query=args.query,
            search_type=args.search_type,
            date_from=args.date_from,
            date_to=args.date_to,
            subject=args.subject,
            limit=args.limit,
        )
        _print_search_results(results)
        return 0

    if args.command == "summary":
        snapshot = load_snapshot(config.data_dir)
        output_dir = materialize_outputs(
            snapshot,
            config.data_dir,
            retention_days=config.timetable_retention_days,
            school_name=config.school_name or config.school,
        )
        print((output_dir / "summary.md").read_text(encoding="utf-8"), end="")
        return 0

    if args.command == "web":
        snapshot = load_snapshot(config.data_dir)
        output_dir = materialize_outputs(
            snapshot,
            config.data_dir,
            retention_days=config.timetable_retention_days,
            school_name=config.school_name or config.school,
        )
        web_dir = output_dir / "web"
        print(f"Exported web data: {web_dir / 'data.json'}")
        if not (web_dir / "index.html").exists():
            print("Note: web/index.html not built yet — run `make web-build` once.")
        return 0

    if args.command == "weather":
        weather = asyncio.run(sync_weather(config))
        cur = (weather.get("open_meteo") or {}).get("current") or {}
        alojz = weather.get("alojz") or {}
        if cur:
            print(f"{weather.get('city', config.weather_city)}: {cur.get('temp')}°C ({cur.get('label')})")
        if alojz.get("primary_text"):
            print(f"Alojz.cz: {alojz.get('primary_label', '')} {alojz['primary_text']}".strip())
        if weather.get("errors"):
            for src, err in sorted(weather["errors"].items()):
                print(f"Warning ({src}): {err}", file=sys.stderr)
        web_data = config.data_dir / "output" / "web" / "data.json"
        if web_data.exists():
            print(f"Updated web data: {web_data}")
        return 0

    if args.command == "calendar":
        if not config.family_ical_url:
            print("No GOOGLE_ICAL (or EDOOKIT_FAMILY_ICAL_URL) configured in environment.")
            return 0
        cal = asyncio.run(sync_family_calendar(config))
        events = (cal or {}).get("events") or []
        print(f"Synced {(cal or {}).get('name', 'Family calendar')}: {len(events)} events")
        if (cal or {}).get("error"):
            print(f"Warning: {cal['error']}", file=sys.stderr)
        web_data = config.data_dir / "output" / "web" / "data.json"
        if web_data.exists():
            print(f"Updated web data: {web_data}")
        return 0

    if args.command == "capture":
        captures_dir = asyncio.run(_run_capture(config, force_login=args.force_login))
        print(f"Captured raw HTML pages to: {captures_dir}")
        return 0

    if args.command == "serve":
        host = args.host or os.getenv("EDOOKIT_HOST") or "127.0.0.1"
        port = args.port if args.port is not None else int(os.getenv("EDOOKIT_PORT") or "8000")
        raw_static = os.getenv("EDOOKIT_STATIC_DIR")
        static_dir = (
            args.static_dir
            if args.static_dir is not None
            else (Path(raw_static) if raw_static else None)
        )
        sync_interval = (
            args.sync_interval
            if args.sync_interval is not None
            else int(os.getenv("EDOOKIT_SYNC_INTERVAL_MINUTES") or "60")
        )
        weather_interval = (
            args.weather_interval
            if args.weather_interval is not None
            else int(os.getenv("EDOOKIT_WEATHER_INTERVAL_MINUTES") or "30")
        )
        max_messages = (
            args.max_messages
            if args.max_messages is not None
            else int(os.getenv("EDOOKIT_MAX_MESSAGES") or "10")
        )
        include_unread = (
            args.include_unread
            if args.include_unread is not None
            else _env_bool("EDOOKIT_INCLUDE_UNREAD", False)
        )
        backfill_on_first_run = (
            args.backfill_on_first_run
            if args.backfill_on_first_run is not None
            else _env_bool("EDOOKIT_BACKFILL_ON_FIRST_RUN", True)
        )
        backfill_weeks = (
            args.backfill_weeks
            if args.backfill_weeks is not None
            else int(os.getenv("EDOOKIT_BACKFILL_WEEKS") or "52")
        )
        asyncio.run(
            run_server(
                config,
                host=host,
                port=port,
                static_dir=static_dir,
                sync_interval_minutes=max(0, sync_interval),
                weather_interval_minutes=max(0, weather_interval),
                max_messages=max(0, max_messages),
                include_unread=include_unread,
                backfill_on_first_run=backfill_on_first_run,
                backfill_weeks=max(0, backfill_weeks),
            )
        )
        return 0

    parser.error(f"Unknown command: {args.command}")
    return 2
