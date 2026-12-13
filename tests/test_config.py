"""Tests for configuration loading and school slug parsing."""

from __future__ import annotations

from pathlib import Path

import pytest

from edookit_client.config import load_config, parse_school_slug


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("https://example-school.edookit.net/", "example-school"),
        ("https://example-school.edookit.net/user/login", "example-school"),
        ("example-school.edookit.net", "example-school"),
        ("  ZS-Example  ", "zs-example"),
        ("example-school", "example-school"),
    ],
)
def test_parse_school_slug_valid(raw: str, expected: str) -> None:
    assert parse_school_slug(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   ",
        "https://example.com/",
        "https://edookit.net/",
        "https://a.b.edookit.net/",
        "bad slug!",
    ],
)
def test_parse_school_slug_invalid(raw: str) -> None:
    with pytest.raises(ValueError):
        parse_school_slug(raw)


def test_load_config_from_env_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for key in (
        "EDOOKIT_URL",
        "EDOOKIT_SCHOOL",
        "EDOOKIT_SCHOOL_NAME",
        "EDOOKIT_LOGIN",
        "EDOOKIT_PASSWORD",
        "EDOOKIT_DATA_DIR",
        "EDOOKIT_SESSION_FILE",
        "EDOOKIT_WEATHER_CITY",
        "EDOOKIT_WEATHER_LAT",
        "EDOOKIT_WEATHER_LON",
        "EDOOKIT_ALOJZ_SLUG",
    ):
        monkeypatch.delenv(key, raising=False)

    env_file = tmp_path / ".env"
    env_file.write_text(
        'EDOOKIT_URL="https://example-school.edookit.net/"\n'
        'EDOOKIT_LOGIN="parent@example.com"\n'
        'EDOOKIT_PASSWORD="secret-value"\n',
        encoding="utf-8",
    )

    cfg = load_config(env_file)
    assert cfg.school == "example-school"
    assert cfg.school_name == "example-school"
    assert cfg.base_url == "https://example-school.edookit.net"
    assert cfg.login == "parent@example.com"
    assert cfg.password == "secret-value"
    assert cfg.data_dir == Path("data")
    assert cfg.session_file == Path(".local/session.json")
    assert cfg.weather_city == "Praha"
    assert cfg.alojz_slug == "praha"
    assert cfg.timetable_retention_days == 730
    assert cfg.sync_past_weeks == 1
    assert cfg.sync_future_weeks == 1


def test_load_config_archive_and_sync_window_overrides(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for key in (
        "EDOOKIT_URL",
        "EDOOKIT_SCHOOL_NAME",
        "EDOOKIT_LOGIN",
        "EDOOKIT_PASSWORD",
        "EDOOKIT_TIMETABLE_RETENTION_DAYS",
        "EDOOKIT_SYNC_PAST_WEEKS",
        "EDOOKIT_SYNC_FUTURE_WEEKS",
        "EDOOKIT_WEATHER_CITY",
        "EDOOKIT_ALOJZ_SLUG",
        "GOOGLE_ICAL",
        "EDOOKIT_FAMILY_ICAL_URL",
        "EDOOKIT_FAMILY_CALENDAR_NAME",
    ):
        monkeypatch.delenv(key, raising=False)

    env_file = tmp_path / ".env"
    env_file.write_text(
        'EDOOKIT_URL="example-school"\n'
        'EDOOKIT_SCHOOL_NAME="Základní škola Ukázková"\n'
        'EDOOKIT_LOGIN="parent@example.com"\n'
        'EDOOKIT_PASSWORD="secret-value"\n'
        'EDOOKIT_WEATHER_CITY="Plzeň"\n'
        'EDOOKIT_ALOJZ_SLUG="plzen"\n'
        'GOOGLE_ICAL="https://calendar.google.com/calendar/ical/example/private-token/basic.ics"\n'
        'EDOOKIT_FAMILY_CALENDAR_NAME="Naše rodina"\n'
        "EDOOKIT_TIMETABLE_RETENTION_DAYS=0\n"
        "EDOOKIT_SYNC_PAST_WEEKS=3\n"
        "EDOOKIT_SYNC_FUTURE_WEEKS=-2\n",
        encoding="utf-8",
    )

    cfg = load_config(env_file)
    assert cfg.school_name == "Základní škola Ukázková"
    assert cfg.weather_city == "Plzeň"
    assert cfg.alojz_slug == "plzen"
    assert cfg.family_ical_url == "https://calendar.google.com/calendar/ical/example/private-token/basic.ics"
    assert cfg.family_calendar_name == "Naše rodina"
    assert cfg.timetable_retention_days == 0
    assert cfg.sync_past_weeks == 3
    assert cfg.sync_future_weeks == 0
