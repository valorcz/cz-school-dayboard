"""Configuration loading and school slug parsing."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv

_SLUG_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$")


@dataclass(frozen=True, slots=True)
class Config:
    """Runtime configuration loaded from environment variables."""

    school: str
    base_url: str
    login: str
    password: str
    data_dir: Path
    session_file: Path
    weather_city: str = "Praha"
    weather_lat: float = 50.0755
    weather_lon: float = 14.4378
    alojz_slug: str = "praha"
    timetable_retention_days: int = 730
    sync_past_weeks: int = 1
    sync_future_weeks: int = 1
    school_name: str = ""
    family_ical_url: str = ""
    family_calendar_name: str = ""


def parse_school_slug(url_or_slug: str) -> str:
    """Extract the Edookit school subdomain slug from a URL or bare slug."""
    raw = url_or_slug.strip().lower()
    if not raw:
        raise ValueError("School URL or slug cannot be empty.")

    if "://" in raw or "." in raw or "/" in raw:
        candidate = raw if "://" in raw else f"https://{raw}"
        parsed = urlparse(candidate)
        host = (parsed.hostname or "").strip(".")
        if not host.endswith(".edookit.net"):
            raise ValueError(
                f"Expected an *.edookit.net URL, got hostname {host!r}."
            )
        slug = host[: -len(".edookit.net")]
        if not slug or "." in slug or not _SLUG_RE.match(slug):
            raise ValueError(f"Invalid Edookit school slug {slug!r} in {url_or_slug!r}.")
        return slug

    if not _SLUG_RE.match(raw):
        raise ValueError(f"Invalid Edookit school slug {url_or_slug!r}.")
    return raw


def load_config(env_path: Path | None = None) -> Config:
    """Load Edookit configuration from `.env` and environment variables."""
    if env_path is not None:
        load_dotenv(dotenv_path=env_path)
    else:
        load_dotenv()

    raw_url = (os.getenv("EDOOKIT_URL") or os.getenv("EDOOKIT_SCHOOL") or "").strip()
    if not raw_url:
        raise ValueError("Missing required environment variable: EDOOKIT_URL (or EDOOKIT_SCHOOL).")

    school = parse_school_slug(raw_url)
    base_url = f"https://{school}.edookit.net"

    login = (os.getenv("EDOOKIT_LOGIN") or "").strip()
    if not login:
        raise ValueError("Missing required environment variable: EDOOKIT_LOGIN.")

    password = os.getenv("EDOOKIT_PASSWORD") or ""
    if not password:
        raise ValueError("Missing required environment variable: EDOOKIT_PASSWORD.")

    data_dir = Path(os.getenv("EDOOKIT_DATA_DIR") or "data")
    session_file = Path(os.getenv("EDOOKIT_SESSION_FILE") or ".local/session.json")
    weather_city = (os.getenv("EDOOKIT_WEATHER_CITY") or "Praha").strip()
    weather_lat = float(os.getenv("EDOOKIT_WEATHER_LAT") or "50.0755")
    weather_lon = float(os.getenv("EDOOKIT_WEATHER_LON") or "14.4378")
    alojz_slug = (os.getenv("EDOOKIT_ALOJZ_SLUG") or "praha").strip().strip("/")
    timetable_retention_days = max(0, int(os.getenv("EDOOKIT_TIMETABLE_RETENTION_DAYS") or "730"))
    sync_past_weeks = max(0, int(os.getenv("EDOOKIT_SYNC_PAST_WEEKS") or "1"))
    sync_future_weeks = max(0, int(os.getenv("EDOOKIT_SYNC_FUTURE_WEEKS") or "1"))
    school_name = (os.getenv("EDOOKIT_SCHOOL_NAME") or "").strip() or school
    family_ical_url = (
        os.getenv("GOOGLE_ICAL") or os.getenv("EDOOKIT_FAMILY_ICAL_URL") or ""
    ).strip()
    family_calendar_name = (os.getenv("EDOOKIT_FAMILY_CALENDAR_NAME") or "").strip()

    return Config(
        school=school,
        base_url=base_url,
        login=login,
        password=password,
        data_dir=data_dir,
        session_file=session_file,
        weather_city=weather_city,
        weather_lat=weather_lat,
        weather_lon=weather_lon,
        alojz_slug=alojz_slug,
        timetable_retention_days=timetable_retention_days,
        sync_past_weeks=sync_past_weeks,
        sync_future_weeks=sync_future_weeks,
        school_name=school_name,
        family_ical_url=family_ical_url,
        family_calendar_name=family_calendar_name,
    )
