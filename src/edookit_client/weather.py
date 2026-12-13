"""Weather collector and normalizer for Open-Meteo and Alojz.cz."""

from __future__ import annotations

import json
import os
import re
import tempfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

import aiohttp
from bs4 import BeautifulSoup
from pyedookit import PORTAL_TZ

from .config import Config

_OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
_KEY_HOURS = frozenset({7, 10, 13, 16, 19, 22})
_SNOW_WMO_CODES = frozenset({71, 73, 75, 77, 85, 86})
_WS_RE = re.compile(r"\s+")


def _clean_text(value: str | None) -> str:
    if not value:
        return ""
    return _WS_RE.sub(" ", value).strip()


def wmo_info(code: int | None, *, is_day: bool = True) -> tuple[str, str]:
    """Map WMO weather code to `(czech_label, icon_name)`."""
    if code == 0:
        return ("Jasno", "sun" if is_day else "moon")
    if code in {1, 2}:
        return ("Polojasno", "partly-cloudy" if is_day else "moon")
    if code == 3:
        return ("Zataženo", "cloudy")
    if code in {45, 48}:
        return ("Mlha", "fog")
    if code in {51, 53, 55, 56, 57}:
        return ("Mrholení", "rain")
    if code in {61, 63, 65, 66, 67, 80, 81, 82}:
        return ("Déšť", "rain")
    if code in {71, 73, 75, 77, 85, 86}:
        return ("Sněžení", "snow")
    if code in {95, 96, 99}:
        return ("Bouřka", "storm")
    return ("Proměnlivo", "cloudy")


def parse_alojz_html(html_text: str, source_url: str) -> dict[str, Any]:
    """Parse Alojz.cz human-touch forecast HTML."""
    soup = BeautifulSoup(html_text, "lxml")
    heading = _clean_text(soup.select_one("h1").get_text(" ", strip=True) if soup.select_one("h1") else "")
    primary_label = _clean_text(
        soup.select_one("p.place-and-date").get_text(" ", strip=True)
        if soup.select_one("p.place-and-date")
        else ""
    )
    primary_text = _clean_text(
        soup.select_one("h2.actual-forecast").get_text(" ", strip=True)
        if soup.select_one("h2.actual-forecast")
        else ""
    )
    secondary_label = _clean_text(
        soup.select_one(".place-and-date-day2").get_text(" ", strip=True)
        if soup.select_one(".place-and-date-day2")
        else ""
    )
    secondary_text = _clean_text(
        soup.select_one(".actual-forecast-day2").get_text(" ", strip=True)
        if soup.select_one(".actual-forecast-day2")
        else ""
    )

    if not primary_text:
        raise ValueError("Alojz.cz page did not contain h2.actual-forecast")

    return {
        "heading": heading or "Alojz",
        "primary_label": primary_label,
        "primary_text": primary_text,
        "secondary_label": secondary_label or None,
        "secondary_text": secondary_text or None,
        "source_url": source_url,
    }


def _at(seq: list[Any] | None, idx: int) -> Any:
    if not seq or idx >= len(seq):
        return None
    return seq[idx]


def normalize_open_meteo(raw: dict[str, Any], *, city: str) -> dict[str, Any]:
    """Normalize Open-Meteo JSON into current, daily, and key hourly_by_date structures."""
    cur_raw = raw.get("current") or {}
    cur_code = cur_raw.get("weather_code")
    cur_is_day = bool(cur_raw.get("is_day", 1))
    cur_label, cur_icon = wmo_info(cur_code, is_day=cur_is_day)

    current = {
        "time": cur_raw.get("time"),
        "temp": cur_raw.get("temperature_2m"),
        "feels_like": cur_raw.get("apparent_temperature"),
        "weather_code": cur_code,
        "label": cur_label,
        "icon": cur_icon,
        "wind_kmh": cur_raw.get("wind_speed_10m"),
        "precip_mm": cur_raw.get("precipitation"),
        "is_day": cur_is_day,
    }

    hourly_raw = raw.get("hourly") or {}
    hourly_times = hourly_raw.get("time") or []
    hourly_by_date: dict[str, list[dict[str, Any]]] = defaultdict(list)
    precip_hours_by_date: dict[str, set[int]] = defaultdict(set)
    snow_hours_by_date: dict[str, set[int]] = defaultdict(set)

    for idx, ts in enumerate(hourly_times):
        if not isinstance(ts, str) or "T" not in ts:
            continue
        dt = datetime.fromisoformat(ts)
        day_iso = dt.date().isoformat()
        code = _at(hourly_raw.get("weather_code"), idx)
        precip_prob = _at(hourly_raw.get("precipitation_probability"), idx)
        precip_mm = _at(hourly_raw.get("precipitation"), idx)

        if 7 <= dt.hour <= 20:
            has_mm = isinstance(precip_mm, (int, float)) and precip_mm >= 0.1
            has_prob = isinstance(precip_prob, (int, float)) and precip_prob >= 45
            if has_mm or has_prob:
                precip_hours_by_date[day_iso].add(dt.hour)
                if code in _SNOW_WMO_CODES:
                    snow_hours_by_date[day_iso].add(dt.hour)

        if dt.hour not in _KEY_HOURS:
            continue
        is_day_slot = 7 <= dt.hour <= 17
        label, icon = wmo_info(code, is_day=is_day_slot)
        hourly_by_date[day_iso].append(
            {
                "hour": dt.hour,
                "time": ts,
                "temp": _at(hourly_raw.get("temperature_2m"), idx),
                "feels_like": _at(hourly_raw.get("apparent_temperature"), idx),
                "precip_prob": precip_prob,
                "precip_mm": precip_mm,
                "weather_code": code,
                "label": label,
                "icon": icon,
                "wind_kmh": _at(hourly_raw.get("wind_speed_10m"), idx),
            }
        )

    daily_raw = raw.get("daily") or {}
    daily_dates = daily_raw.get("time") or []
    daily: list[dict[str, Any]] = []
    for idx, day_str in enumerate(daily_dates):
        code = _at(daily_raw.get("weather_code"), idx)
        label, icon = wmo_info(code, is_day=True)
        daily.append(
            {
                "date": day_str,
                "weather_code": code,
                "label": label,
                "icon": icon,
                "temp_min": _at(daily_raw.get("temperature_2m_min"), idx),
                "temp_max": _at(daily_raw.get("temperature_2m_max"), idx),
                "feels_min": _at(daily_raw.get("apparent_temperature_min"), idx),
                "feels_max": _at(daily_raw.get("apparent_temperature_max"), idx),
                "precip_mm": _at(daily_raw.get("precipitation_sum"), idx),
                "precip_prob": _at(daily_raw.get("precipitation_probability_max"), idx),
                "wind_max_kmh": _at(daily_raw.get("wind_speed_10m_max"), idx),
                "uv_index_max": _at(daily_raw.get("uv_index_max"), idx),
                "precip_hours": sorted(precip_hours_by_date.get(day_str, set())),
                "snow_hours": sorted(snow_hours_by_date.get(day_str, set())),
                "sunrise": _at(daily_raw.get("sunrise"), idx),
                "sunset": _at(daily_raw.get("sunset"), idx),
            }
        )

    return {
        "city": city,
        "current": current,
        "daily": daily,
        "hourly_by_date": dict(hourly_by_date),
    }


def derive_packing_hints(day: dict[str, Any] | None) -> list[dict[str, str]]:
    """Derive deterministic parent clothing and gear hints from a day's forecast."""
    if not day:
        return []
    hints: list[dict[str, str]] = []

    feels_min = day.get("feels_min")
    if feels_min is None:
        feels_min = day.get("temp_min")
    temp_max = day.get("temp_max")

    if isinstance(feels_min, (int, float)):
        if feels_min <= -5:
            hints.append(
                {
                    "icon": "coat",
                    "text": "Arktická výbava: čepice, rukavice a teplá bunda",
                    "tone": "cold",
                }
            )
        elif feels_min <= 4:
            hints.append(
                {
                    "icon": "coat",
                    "text": "Zimní bunda a šála",
                    "tone": "cold",
                }
            )
        elif feels_min <= 13:
            hints.append(
                {
                    "icon": "coat",
                    "text": "Přechodová bunda nebo mikina",
                    "tone": "mild",
                }
            )

    if isinstance(temp_max, (int, float)) and temp_max >= 24:
        hints.append(
            {
                "icon": "sun",
                "text": "Kšiltovka a dostatek pití",
                "tone": "warm",
            }
        )

    precip_prob = day.get("precip_prob") or 0
    precip_mm = day.get("precip_mm") or 0
    if (isinstance(precip_prob, (int, float)) and precip_prob >= 40) or (
        isinstance(precip_mm, (int, float)) and precip_mm >= 1.0
    ):
        if day.get("icon") == "snow":
            hints.append(
                {
                    "icon": "snow",
                    "text": "Nepromokavé boty na sníh",
                    "tone": "rain",
                }
            )
        else:
            hints.append(
                {
                    "icon": "umbrella",
                    "text": "Deštník nebo pláštěnka do batohu",
                    "tone": "rain",
                }
            )

    wind_max = day.get("wind_max_kmh")
    if isinstance(wind_max, (int, float)) and wind_max >= 30:
        hints.append(
            {
                "icon": "wind",
                "text": "Fouká vítr — hodí se větrovka",
                "tone": "wind",
            }
        )

    return hints


async def fetch_weather(config: Config) -> dict[str, Any]:
    """Fetch Open-Meteo and Alojz.cz forecasts using a standalone HTTP session."""
    errors: dict[str, str] = {}
    open_meteo_data: dict[str, Any] | None = None
    alojz_data: dict[str, Any] | None = None

    params = {
        "latitude": f"{config.weather_lat}",
        "longitude": f"{config.weather_lon}",
        "timezone": "Europe/Prague",
        "past_days": "5",
        "forecast_days": "10",
        "current": "temperature_2m,apparent_temperature,weather_code,wind_speed_10m,precipitation,is_day",
        "hourly": "temperature_2m,apparent_temperature,precipitation_probability,precipitation,weather_code,wind_speed_10m",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,apparent_temperature_max,apparent_temperature_min,precipitation_sum,precipitation_probability_max,wind_speed_10m_max,uv_index_max,sunrise,sunset",
    }
    alojz_url = f"https://alojz.cz/{config.alojz_slug}"
    headers = {"User-Agent": "edookit-client/0.1 (+https://github.com)"}

    timeout = aiohttp.ClientTimeout(total=15)
    async with aiohttp.ClientSession(timeout=timeout, headers=headers) as http:
        try:
            async with http.get(_OPEN_METEO_URL, params=params) as resp:
                resp.raise_for_status()
                raw_om = await resp.json()
            open_meteo_data = normalize_open_meteo(raw_om, city=config.weather_city)
        except Exception as err:  # noqa: BLE001
            errors["open_meteo"] = f"{type(err).__name__}: {err}"

        try:
            async with http.get(alojz_url) as resp:
                resp.raise_for_status()
                html_text = await resp.text()
            alojz_data = parse_alojz_html(html_text, alojz_url)
        except Exception as err:  # noqa: BLE001
            errors["alojz"] = f"{type(err).__name__}: {err}"

    return {
        "fetched_at": datetime.now(PORTAL_TZ).isoformat(),
        "city": config.weather_city,
        "open_meteo": open_meteo_data,
        "alojz": alojz_data,
        "errors": errors,
    }


def load_weather(data_dir: Path) -> dict[str, Any] | None:
    """Load cached `data/weather.json` if present."""
    path = data_dir / "weather.json"
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def save_weather(data_dir: Path, weather: dict[str, Any]) -> None:
    """Persist `data/weather.json` atomically."""
    path = data_dir / "weather.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".weather.json-", suffix=".tmp", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(weather, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(tmp_path, path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise
