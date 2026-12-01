"""Deterministic linking between Edookit calendar events and source messages."""

from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime, timedelta
from typing import Any

_STOPWORDS = frozenset(
    {
        "den",
        "dne",
        "dny",
        "pro",
        "skola",
        "skolni",
        "skoly",
        "skole",
        "program",
        "vyukovy",
        "vyukova",
        "akce",
        "trida",
        "tridni",
        "stupen",
        "deti",
        "zaci",
        "zaku",
        "rodice",
        "hodin",
        "hodina",
        "dobry",
        "vazeni",
        "dekuj",
        "dekuji",
        "info",
        "informace",
        "fwd",
        "zprava",
        "novy",
        "nova",
        "nad",
        "pod",
        "pri",
        "bez",
        "kdy",
        "kde",
        "jak",
        "zaky",
        "tridu",
        "tridy",
        "tride",
        "skolnim",
        "skolnich",
        "skolniho",
        "jejich",
        "dalsi",
        "pratele",
        "spolecnosti",
        "probehne",
        "probiha",
        "rocnik",
        "rocniky",
        "vsichni",
        "vsechny",
        "vybrani",
        "budou",
        "svymi",
        "uciteli",
        "nasi",
        "vsem",
        "behem",
        "hristi",
    }
)

_TOKEN_RE = re.compile(r"[a-z]+")
_RANGE_DATE_RE = re.compile(
    r"(?<!\d)(\d{1,2})\.\s*(?:a\s*|[–\-]\s*)(\d{1,2})\.\s*(\d{1,2})\.(?:\s*(\d{4}))?"
)
_FULL_DATE_RE = re.compile(r"(?<!\d)(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})(?!\d)")
_SHORT_DATE_RE = re.compile(r"(?<!\d)(\d{1,2})\.\s*(\d{1,2})\.(?!\s*\d)")


def normalize_cs(text: str) -> str:
    """Lowercase text and strip Czech diacritics."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def extract_keywords(text: str) -> set[str]:
    """Extract normalized alphabetic tokens (`len >= 3`) excluding boilerplate stopwords."""
    norm = normalize_cs(text)
    return {
        tok
        for tok in _TOKEN_RE.findall(norm)
        if len(tok) >= 3 and tok not in _STOPWORDS
    }


def _resolve_day_month(day: int, month: int, sent_date: date, year: int | None = None) -> date | None:
    if year is not None:
        try:
            return date(year, month, day)
        except ValueError:
            return None

    candidates: list[date] = []
    for y in (sent_date.year - 1, sent_date.year, sent_date.year + 1):
        try:
            candidates.append(date(y, month, day))
        except ValueError:
            continue
    if not candidates:
        return None
    return min(candidates, key=lambda d: (abs((d - sent_date).days), 0 if d >= sent_date else 1))


def extract_mentioned_dates(text: str, sent_date: date) -> set[date]:
    """Extract explicit Czech dates/ranges and relative today/tomorrow markers."""
    found: set[date] = set()
    cleaned = text

    for match in _RANGE_DATE_RE.finditer(text):
        d1, d2, month = int(match.group(1)), int(match.group(2)), int(match.group(3))
        year = int(match.group(4)) if match.group(4) else None
        for d in (d1, d2):
            resolved = _resolve_day_month(d, month, sent_date, year)
            if resolved is not None:
                found.add(resolved)
        cleaned = cleaned.replace(match.group(0), " ")

    for match in _FULL_DATE_RE.finditer(cleaned):
        day, month, year = int(match.group(1)), int(match.group(2)), int(match.group(3))
        resolved = _resolve_day_month(day, month, sent_date, year)
        if resolved is not None:
            found.add(resolved)
        cleaned = cleaned.replace(match.group(0), " ")

    for match in _SHORT_DATE_RE.finditer(cleaned):
        day, month = int(match.group(1)), int(match.group(2))
        resolved = _resolve_day_month(day, month, sent_date, None)
        if resolved is not None:
            found.add(resolved)

    norm_tokens = set(_TOKEN_RE.findall(normalize_cs(text)))
    if "zitra" in norm_tokens or "zitrejsi" in norm_tokens:
        found.add(sent_date + timedelta(days=1))
    if "dnes" in norm_tokens or "dnesni" in norm_tokens:
        found.add(sent_date)

    return found


def _parse_iso_date(raw: str) -> date:
    return datetime.fromisoformat(raw).date() if "T" in raw else date.fromisoformat(raw)


def _tokens_match(a: str, b: str) -> bool:
    if a == b:
        return True
    return len(a) >= 5 and len(b) >= 5 and a[:5] == b[:5]


def _matching_keywords(ev_keywords: set[str], target_keywords: set[str]) -> list[str]:
    return sorted(
        ev_kw
        for ev_kw in ev_keywords
        if any(_tokens_match(ev_kw, msg_kw) for msg_kw in target_keywords)
    )


def link_events_to_messages(
    events: list[dict[str, Any]],
    inbox: list[dict[str, Any]],
    cached_messages: dict[int, dict[str, Any]],
    *,
    max_links_per_event: int = 3,
) -> dict[str, list[dict[str, Any]]]:
    """Deterministically link events to relevant inbox/cached messages."""
    if not events or not inbox:
        return {}

    prepared_msgs: list[dict[str, Any]] = []
    for msg in inbox:
        msg_id = msg.get("id")
        sent_raw = msg.get("sent")
        if not isinstance(msg_id, int) or not sent_raw:
            continue
        sent_date = _parse_iso_date(str(sent_raw))
        cached = cached_messages.get(msg_id)
        subject = str(msg.get("subject") or "")
        body_text = str(cached.get("body_text") or "") if cached else str(msg.get("preview") or "")
        combined_text = f"{subject}\n{body_text}"
        prepared_msgs.append(
            {
                "id": msg_id,
                "subject": subject,
                "sender": str(msg.get("sender") or ""),
                "sent": str(sent_raw),
                "sent_date": sent_date,
                "subject_kw": extract_keywords(subject),
                "body_kw": extract_keywords(body_text),
                "dates": extract_mentioned_dates(combined_text, sent_date),
            }
        )

    links: dict[str, list[dict[str, Any]]] = {}
    for ev in events:
        ev_id = ev.get("id")
        start_raw = ev.get("start")
        if ev_id is None or not start_raw:
            continue

        ev_start = _parse_iso_date(str(start_raw))
        ev_end = _parse_iso_date(str(ev.get("end") or start_raw))
        title_keywords = extract_keywords(str(ev.get("title") or ""))
        if not title_keywords:
            continue
        desc_keywords = extract_keywords(str(ev.get("description") or "")) - title_keywords

        candidates: list[dict[str, Any]] = []
        for msg in prepared_msgs:
            delta_days = (ev_start - msg["sent_date"]).days
            if delta_days < -3 or delta_days > 45:
                continue

            subj_matches = _matching_keywords(title_keywords, msg["subject_kw"])
            body_matches = _matching_keywords(title_keywords, msg["body_kw"])
            if not subj_matches and not body_matches:
                continue

            desc_matches = _matching_keywords(
                desc_keywords, msg["subject_kw"] | msg["body_kw"]
            )
            score = (
                len(subj_matches) * 3.0
                + len(body_matches) * 1.8
                + len(desc_matches) * 0.8
            )
            reasons: list[str] = []
            if subj_matches:
                reasons.append(f"předmět: {', '.join(subj_matches)}")
            if body_matches:
                reasons.append(f"text: {', '.join(body_matches)}")
            if desc_matches:
                reasons.append(f"popis: {', '.join(desc_matches)}")

            msg_dates: set[date] = msg["dates"]
            date_matched = any(ev_start <= d <= ev_end for d in msg_dates)
            if date_matched:
                score += 4.0
                reasons.append("shoda data")
            elif msg_dates:
                score -= 3.0

            min_score = 2.5 if date_matched else 3.0
            if score < min_score:
                continue

            candidates.append(
                {
                    "message_id": msg["id"],
                    "subject": msg["subject"],
                    "sender": msg["sender"],
                    "sent": msg["sent"],
                    "score": round(score, 2),
                    "reasons": reasons,
                    "_day_dist": abs(delta_days),
                }
            )

        if candidates:
            candidates.sort(key=lambda item: (-item["score"], item["_day_dist"], -item["message_id"]))
            trimmed = []
            for item in candidates[:max_links_per_event]:
                trimmed.append({k: v for k, v in item.items() if k != "_day_dist"})
            links[str(ev_id)] = trimmed

    return links
