"""Family Google iCal (.ics) feed fetcher, parser, and local JSON cache."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import aiohttp
import icalendar
import recurring_ical_events
from pyedookit import PORTAL_TZ

from .config import Config

_DEFAULT_CALENDAR_NAME = "Rodinný kalendář"
_PRIVATE_TOKEN_RE = re.compile(r"private-[A-Za-z0-9_-]+")


def redact_secret_url(text: str, secret_url: str) -> str:
    """Strip any private iCal URL, path, query, or token from diagnostic text."""
    if not text:
        return text
    cleaned = text
    if secret_url:
        cleaned = cleaned.replace(secret_url, "[REDACTED_ICAL_URL]")
        parsed = urlparse(secret_url)
        if parsed.query:
            cleaned = cleaned.replace(parsed.query, "[REDACTED_QUERY]")
        if parsed.path and len(parsed.path) > 1:
            cleaned = cleaned.replace(parsed.path, "/[REDACTED_PATH]")
    cleaned = _PRIVATE_TOKEN_RE.sub("private-[REDACTED]", cleaned)
    return cleaned


def _clean_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _to_portal_dt(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=PORTAL_TZ)
    return value.astimezone(PORTAL_TZ)


def parse_family_ics(
    ics_text: str,
    *,
    calendar_name: str = "",
    reference_date: date | None = None,
    past_days: int = 90,
    future_days: int = 180,
) -> tuple[str, list[dict[str, Any]]]:
    """Parse `.ics` text, expand recurrences, and normalize events into dashboard dicts."""
    cal = icalendar.Calendar.from_ical(ics_text)
    raw_cal_name = _clean_text(cal.get("X-WR-CALNAME"))
    resolved_name = calendar_name.strip() or raw_cal_name or _DEFAULT_CALENDAR_NAME

    ref_day = reference_date or datetime.now(PORTAL_TZ).date()
    win_start = ref_day - timedelta(days=max(0, past_days))
    win_end = ref_day + timedelta(days=max(0, future_days) + 1)

    occurrences = recurring_ical_events.of(cal).between(win_start, win_end)
    by_id: dict[str, dict[str, Any]] = {}

    for comp in occurrences:
        status = str(comp.get("STATUS") or "").strip().upper()
        if status == "CANCELLED":
            continue

        dtstart_prop = comp.get("DTSTART")
        if dtstart_prop is None:
            continue
        dtstart_raw = getattr(dtstart_prop, "dt", dtstart_prop)

        dtend_prop = comp.get("DTEND")
        dtend_raw = getattr(dtend_prop, "dt", dtend_prop) if dtend_prop is not None else None
        duration_prop = comp.get("DURATION")
        duration_td = (
            getattr(duration_prop, "dt", None)
            if duration_prop is not None
            else None
        )

        if isinstance(dtstart_raw, datetime):
            start_dt = _to_portal_dt(dtstart_raw)
            if isinstance(dtend_raw, datetime):
                end_dt = _to_portal_dt(dtend_raw)
            elif isinstance(duration_td, timedelta):
                end_dt = start_dt + duration_td
            else:
                end_dt = start_dt
            all_day = False
            start_iso = start_dt.isoformat()
            end_iso = end_dt.isoformat()
        elif isinstance(dtstart_raw, date):
            start_d = dtstart_raw
            if isinstance(dtend_raw, datetime):
                end_d = _to_portal_dt(dtend_raw).date()
            elif isinstance(dtend_raw, date) and dtend_raw > start_d:
                # RFC 5545 DTEND for VALUE=DATE is exclusive; store inclusive YYYY-MM-DD.
                end_d = dtend_raw - timedelta(days=1)
            elif isinstance(duration_td, timedelta) and duration_td.days > 1:
                end_d = start_d + timedelta(days=duration_td.days - 1)
            else:
                end_d = start_d
            all_day = True
            start_iso = start_d.isoformat()
            end_iso = end_d.isoformat()
        else:
            continue

        uid = _clean_text(comp.get("UID")) or ""
        title = _clean_text(comp.get("SUMMARY")) or "Událost"
        digest_src = f"{uid or title}|{start_iso}"
        ev_id = f"family-{hashlib.sha1(digest_src.encode('utf-8')).hexdigest()[:12]}"

        by_id[ev_id] = {
            "id": ev_id,
            "uid": uid or None,
            "title": title,
            "start": start_iso,
            "end": end_iso,
            "all_day": all_day,
            "description": _clean_text(comp.get("DESCRIPTION")),
            "location": _clean_text(comp.get("LOCATION")),
            "source": "family",
            "calendar_name": resolved_name,
        }

    events = sorted(
        by_id.values(),
        key=lambda item: (
            str(item.get("start") or ""),
            str(item.get("end") or ""),
            str(item.get("title") or ""),
            str(item.get("id") or ""),
        ),
    )
    return resolved_name, events


async def fetch_family_calendar(
    config: Config,
    *,
    past_days: int = 90,
    future_days: int = 180,
) -> dict[str, Any] | None:
    """Fetch and normalize the configured family `.ics` calendar feed."""
    if not config.family_ical_url:
        return None

    fetched_at = datetime.now(PORTAL_TZ).isoformat()
    fallback_name = config.family_calendar_name or _DEFAULT_CALENDAR_NAME
    timeout = aiohttp.ClientTimeout(total=20)
    headers = {"User-Agent": "edookit-client/0.1 (+https://github.com)"}

    try:
        async with aiohttp.ClientSession(timeout=timeout, headers=headers) as http:
            async with http.get(config.family_ical_url) as resp:
                resp.raise_for_status()
                ics_text = await resp.text(encoding="utf-8", errors="replace")
        cal_name, events = parse_family_ics(
            ics_text,
            calendar_name=config.family_calendar_name,
            past_days=past_days,
            future_days=future_days,
        )
        return {
            "fetched_at": fetched_at,
            "name": cal_name,
            "events": events,
            "error": None,
        }
    except Exception as err:  # noqa: BLE001
        safe_msg = redact_secret_url(f"{type(err).__name__}: {err}", config.family_ical_url)
        return {
            "fetched_at": fetched_at,
            "name": fallback_name,
            "events": None,
            "error": safe_msg,
        }


def load_family_calendar(data_dir: Path) -> dict[str, Any] | None:
    """Read `data/family_calendar.json` if present."""
    path = data_dir / "family_calendar.json"
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return None
        events = data.get("events")
        if not isinstance(events, list):
            return None
        return data
    except (OSError, ValueError):
        return None


def save_family_calendar(data_dir: Path, payload: dict[str, Any]) -> None:
    """Persist `data/family_calendar.json` atomically."""
    path = data_dir / "family_calendar.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=".family_calendar.json-", suffix=".tmp", dir=str(path.parent)
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(tmp_path, path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def merge_and_save_family_calendar(
    data_dir: Path,
    fresh: dict[str, Any] | None,
) -> dict[str, Any] | None:
    """Persist family calendar while preserving previously cached events on fetch failure."""
    prev = load_family_calendar(data_dir)
    if fresh is None:
        return prev

    if fresh.get("events") is None:
        if prev is not None:
            merged = {
                **prev,
                "error": fresh.get("error"),
            }
            save_family_calendar(data_dir, merged)
            return merged
        empty_payload = {
            "fetched_at": fresh.get("fetched_at"),
            "name": fresh.get("name") or _DEFAULT_CALENDAR_NAME,
            "events": [],
            "error": fresh.get("error"),
        }
        save_family_calendar(data_dir, empty_payload)
        return empty_payload

    save_family_calendar(data_dir, fresh)
    return fresh
