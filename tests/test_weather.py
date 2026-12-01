"""Tests for Open-Meteo normalization, Alojz.cz HTML parsing, and packing hints."""

from __future__ import annotations

import pytest

from edookit_client.weather import (
    derive_packing_hints,
    normalize_open_meteo,
    parse_alojz_html,
    wmo_info,
)


def test_wmo_info_maps_day_and_night() -> None:
    assert wmo_info(0, is_day=True) == ("Jasno", "sun")
    assert wmo_info(0, is_day=False) == ("Jasno", "moon")
    assert wmo_info(2, is_day=True) == ("Polojasno", "partly-cloudy")
    assert wmo_info(2, is_day=False) == ("Polojasno", "moon")
    assert wmo_info(61) == ("Déšť", "rain")
    assert wmo_info(75) == ("Sněžení", "snow")
    assert wmo_info(95) == ("Bouřka", "storm")
    assert wmo_info(None) == ("Proměnlivo", "cloudy")


def test_parse_alojz_html_extracts_forecasts_and_raises_on_missing() -> None:
    html = """
    <html><body>
      <section class="main">
        <article>
          <h1>Alojz:   Praha</h1>
          <p class="place-and-date">
            úterý   v Praze:
          </p>
          <h2 class="actual-forecast">
            Celý den je to na zimní bundu   (-7 až -3°C) a sněžit nebude.
          </h2>
          <p class="day2">
            <span class="place-and-date-day2"> A pozítří? </span>
            <span class="actual-forecast-day2">
              Ráno na arktickou výbavu (-10 až -8°C).
            </span>
          </p>
        </article>
      </section>
    </body></html>
    """
    parsed = parse_alojz_html(html, "https://alojz.cz/praha")
    assert parsed["heading"] == "Alojz: Praha"
    assert parsed["primary_label"] == "úterý v Praze:"
    assert parsed["primary_text"] == "Celý den je to na zimní bundu (-7 až -3°C) a sněžit nebude."
    assert parsed["secondary_label"] == "A pozítří?"
    assert parsed["secondary_text"] == "Ráno na arktickou výbavu (-10 až -8°C)."
    assert parsed["source_url"] == "https://alojz.cz/praha"

    with pytest.raises(ValueError):
        parse_alojz_html("<html><body><h1>Error</h1></body></html>", "https://alojz.cz/praha")


def test_normalize_open_meteo_extracts_current_daily_and_key_hours() -> None:
    raw = {
        "current": {
            "time": "2026-12-01T07:15",
            "temperature_2m": -3.2,
            "apparent_temperature": -7.4,
            "weather_code": 0,
            "wind_speed_10m": 12.6,
            "precipitation": 0.0,
            "is_day": 1,
        },
        "daily": {
            "time": ["2026-12-01", "2026-12-02"],
            "weather_code": [1, 71],
            "temperature_2m_min": [-5.0, -7.2],
            "temperature_2m_max": [0.4, -2.0],
            "apparent_temperature_min": [-9.1, -11.3],
            "apparent_temperature_max": [-3.0, -5.5],
            "precipitation_sum": [0.0, 2.4],
            "precipitation_probability_max": [10, 75],
            "wind_speed_10m_max": [15.0, 32.0],
            "sunrise": ["2026-12-01T07:25", "2026-12-02T07:26"],
            "sunset": ["2026-12-01T15:58", "2026-12-02T15:57"],
        },
        "hourly": {
            "time": [
                "2026-12-01T06:00",
                "2026-12-01T07:00",
                "2026-12-01T10:00",
                "2026-12-01T13:00",
                "2026-12-01T15:00",
                "2026-12-01T19:00",
            ],
            "temperature_2m": [-5.0, -4.2, -1.5, 0.2, -0.3, -2.8],
            "apparent_temperature": [-8.5, -7.8, -5.0, -3.1, -3.8, -6.4],
            "precipitation_probability": [5, 10, 15, 10, 5, 0],
            "precipitation": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            "weather_code": [3, 1, 0, 1, 2, 0],
            "wind_speed_10m": [9.0, 10.0, 11.0, 14.0, 12.0, 8.0],
        },
    }

    norm = normalize_open_meteo(raw, city="Praha")
    assert norm["city"] == "Praha"
    assert norm["current"]["label"] == "Jasno"
    assert norm["current"]["icon"] == "sun"
    assert len(norm["daily"]) == 2
    assert norm["daily"][1]["icon"] == "snow"

    slots = norm["hourly_by_date"]["2026-12-01"]
    assert [s["hour"] for s in slots] == [7, 10, 13, 19]
    assert slots[0]["icon"] == "partly-cloudy"
    assert slots[3]["icon"] == "moon"


def test_derive_packing_hints_tiers() -> None:
    arctic = derive_packing_hints(
        {"feels_min": -8.0, "temp_max": -1.0, "precip_prob": 70, "precip_mm": 3.0, "icon": "snow", "wind_max_kmh": 35}
    )
    texts = " ".join(h["text"] for h in arctic)
    assert "Arktická výbava" in texts
    assert "Nepromokavé boty na sníh" in texts
    assert "větrovka" in texts

    rainy_mild = derive_packing_hints(
        {"feels_min": 8.0, "temp_max": 14.0, "precip_prob": 60, "precip_mm": 2.0, "icon": "rain", "wind_max_kmh": 15}
    )
    texts_rm = " ".join(h["text"] for h in rainy_mild)
    assert "Přechodová bunda" in texts_rm
    assert "Deštník" in texts_rm

    summer = derive_packing_hints(
        {"feels_min": 18.0, "temp_max": 28.0, "precip_prob": 10, "precip_mm": 0.0, "icon": "sun", "wind_max_kmh": 10}
    )
    assert any("Kšiltovka" in h["text"] for h in summer)
