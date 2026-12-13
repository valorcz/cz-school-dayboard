"""Normalized JSON payload exporter for the Svelte Morning Briefing frontend."""

from __future__ import annotations

import json
import os
import tempfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

from pyedookit import PORTAL_TZ

_NUMERIC_MARKS = {"1", "2", "3", "4", "5"}


def load_cached_messages_map(messages_dir: Path) -> dict[int, dict[str, Any]]:
    """Load cached message detail JSON files keyed by integer message ID."""
    cached: dict[int, dict[str, Any]] = {}
    if not messages_dir.exists():
        return cached
    for path in messages_dir.glob("*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and isinstance(data.get("id"), int):
            cached[data["id"]] = data
    return cached


def compute_subject_averages(grades_data: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Compute weighted numeric mark averages (`1`–`5`) and recent marks per subject."""
    if not grades_data:
        return []
    subjects = grades_data.get("subjects") or []
    grades = grades_data.get("grades") or []
    by_course: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for grade in grades:
        cid = grade.get("course_id")
        if isinstance(cid, int):
            by_course[cid].append(grade)

    summaries: list[dict[str, Any]] = []
    for subj in subjects:
        cid = subj.get("course_id")
        subj_grades = by_course.get(cid, []) if isinstance(cid, int) else []
        total = 0.0
        weights = 0.0
        for grade in subj_grades:
            mark = str(grade.get("mark") or "").strip()
            if mark not in _NUMERIC_MARKS:
                continue
            raw_weight = grade.get("weight")
            weight = float(raw_weight) if isinstance(raw_weight, (int, float)) else 1.0
            total += int(mark) * weight
            weights += weight
        average = round(total / weights, 2) if weights > 0 else None
        summaries.append(
            {
                "course_id": cid,
                "name": subj.get("name") or "-",
                "code": subj.get("code") or "",
                "teacher": subj.get("teacher") or "-",
                "attendance_percent": subj.get("attendance_percent"),
                "average": average,
                "marks": [str(g.get("mark") or "") for g in subj_grades[:8]],
            }
        )
    return summaries


def build_dashboard_payload(
    snapshot: dict[str, Any],
    messages_dir: Path,
    events_history: list[dict[str, Any]],
    *,
    event_links: dict[str, list[dict[str, Any]]] | None = None,
    weather: dict[str, Any] | None = None,
    timetable_history: dict[str, Any] | None = None,
    inbox_history: list[dict[str, Any]] | None = None,
    school_name: str | None = None,
    family_calendar: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Assemble the normalized `data.json` payload consumed by the Svelte frontend."""
    cached_messages = load_cached_messages_map(messages_dir)
    grades_raw = snapshot.get("grades")
    grades_payload = (
        {
            **grades_raw,
            "subject_summaries": compute_subject_averages(grades_raw),
        }
        if isinstance(grades_raw, dict)
        else None
    )

    current_timetable = snapshot.get("timetable") or {"periods": [], "lessons": []}
    if isinstance(timetable_history, dict):
        tt_history_payload = {
            "periods": timetable_history.get("periods") or current_timetable.get("periods") or [],
            "lessons": timetable_history.get("lessons") or [],
            "retention_days": timetable_history.get("retention_days", 730),
        }
    else:
        tt_history_payload = {
            "periods": current_timetable.get("periods") or [],
            "lessons": current_timetable.get("lessons") or [],
            "retention_days": 730,
        }

    inbox_out = inbox_history if inbox_history is not None else (snapshot.get("inbox") or [])
    events_out = events_history if events_history else (snapshot.get("events") or [])
    resolved_school_name = (
        school_name or snapshot.get("school_name") or snapshot.get("school") or "Edookit"
    )
    return {
        "schema_version": 1,
        "generated_at": datetime.now(PORTAL_TZ).isoformat(),
        "synced_at": snapshot.get("synced_at"),
        "school": snapshot.get("school") or "edookit",
        "school_name": resolved_school_name,
        "base_url": snapshot.get("base_url") or "",
        "timetable": current_timetable,
        "timetable_history": tt_history_payload,
        "events": events_out,
        "homework": snapshot.get("homework") or [],
        "exams": snapshot.get("exams") or [],
        "inbox": inbox_out,
        "messages": {str(mid): detail for mid, detail in sorted(cached_messages.items())},
        "event_links": event_links or {},
        "payments": snapshot.get("payments"),
        "grades": grades_payload,
        "weather": weather,
        "family_calendar": family_calendar,
        "errors": snapshot.get("errors") or {},
    }


def export_web_data(payload: dict[str, Any], web_dir: Path) -> Path:
    """Atomically write `web_dir / 'data.json'`."""
    web_dir.mkdir(parents=True, exist_ok=True)
    target = web_dir / "data.json"
    fd, tmp_name = tempfile.mkstemp(prefix=".data.json-", suffix=".tmp", dir=str(web_dir))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.chmod(tmp_path, 0o644)
        os.replace(tmp_path, target)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise
    return target
