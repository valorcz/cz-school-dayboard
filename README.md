# Edookit Client

A local parent dashboard, calendar exporter, and long-term archive for the [Edookit](https://www.edookit.com/) school portal.

It syncs your child's timetable (including teacher lesson notes), school events, homework, exams, messages, payments, and grades, combines them with local weather forecasts and an optional family Google Calendar iCal feed, and serves a responsive web dashboard alongside Markdown reports and an `.ics` calendar feed.

## Features

- **Morning & afternoon briefing:** Shows today's or tomorrow's schedule, pickup time, weather-based clothing hints, open homework, upcoming events, and unread messages.
- **Long-term archive & search:** Preserves past timetable weeks with teacher curriculum notes, school events, and rotated-out inbox messages (configurable retention, 2 years by default) with diacritics-insensitive search in both the web UI and CLI.
- **Unread message protection:** Full bodies of read messages are cached locally while unread messages remain unread on Edookit unless explicitly opted in.
- **Calendar & Markdown export:** Generates an RFC 5545 `.ics` calendar (linking school events to related messages) and plain Markdown summaries.
- **NAS-ready Docker server:** Runs a lightweight web server with scheduled background syncs and a `/healthz` endpoint.

## Quick Start (Local)

Requirements: Python 3.12+, [uv](https://docs.astral.sh/uv/), and [Bun](https://bun.sh/).

1. Copy the sample environment file and fill in your Edookit URL, login, password, school display name, and city coordinates:

   ```sh
   cp .env.sample .env
   ```

2. Install dependencies and build the web frontend:

   ```sh
   make install
   make web-build
   ```

3. Pull initial data (use `make backfill` to also fetch past weeks of timetable notes and older read messages):

   ```sh
   make backfill
   ```

4. Serve the dashboard locally at `http://127.0.0.1:8000`:

   ```sh
   make serve
   ```

## Docker / NAS Deployment

The container serves the built web dashboard on port `8000`, persists all synced archives and sessions in `/data`, runs an initial backfill on first startup if no timetable history exists yet, and refreshes portal and weather data on a schedule.

1. Create `.env` from `.env.sample` and adjust `EDOOKIT_SYNC_INTERVAL_MINUTES` (`60` for hourly, `120` for bi-hourly).
2. Ensure `./data` exists and is writable by UID/GID `1000`.
3. Build and start the container:

   ```sh
   docker compose up -d --build
   ```

4. Check status at `http://<nas-host>:8000/healthz` and open the dashboard at `http://<nas-host>:8000/`.

## Configuration

All settings are loaded from `.env` or container environment variables (see `.env.sample` for defaults):

| Variable | Description |
|---|---|
| `EDOOKIT_URL` | School Edookit URL or subdomain slug (required) |
| `EDOOKIT_LOGIN` | Parent portal username / email (required) |
| `EDOOKIT_PASSWORD` | Parent portal password (required) |
| `EDOOKIT_SCHOOL_NAME` | Human-readable school name shown in the dashboard |
| `EDOOKIT_WEATHER_CITY` | City name shown in the weather panel |
| `EDOOKIT_WEATHER_LAT` / `EDOOKIT_WEATHER_LON` | Coordinates for Open-Meteo forecasts |
| `EDOOKIT_ALOJZ_SLUG` | Location slug for Alojz.cz (`praha`, `brno`, etc.) |
| `GOOGLE_ICAL` | Optional private Google Calendar `.ics` feed URL for family events |
| `EDOOKIT_FAMILY_CALENDAR_NAME` | Display label for the family calendar (defaults to calendar title) |
| `EDOOKIT_TIMETABLE_RETENTION_DAYS` | Days of timetable history to keep (`0` = unlimited) |
| `EDOOKIT_SYNC_PAST_WEEKS` / `EDOOKIT_SYNC_FUTURE_WEEKS` | Past/future timetable weeks fetched on each regular sync |
| `EDOOKIT_SYNC_INTERVAL_MINUTES` | Portal sync cadence for `serve` (`60` = hourly, `0` = disabled) |
| `EDOOKIT_WEATHER_INTERVAL_MINUTES` | Weather refresh cadence for `serve` |
| `EDOOKIT_BACKFILL_ON_FIRST_RUN` / `EDOOKIT_BACKFILL_WEEKS` | Automatic initial backfill behavior for `serve` |

## CLI Commands

- `edookit-client sync` — Fetch current portal + weather data and regenerate all outputs.
- `edookit-client backfill --weeks 52` — Walk backward through past timetable weeks and cache uncached read messages.
- `edookit-client search "<query>"` — Search archived lessons/notes, messages, and events offline (`--type`, `--from`, `--to`, `--subject`).
- `edookit-client serve` — Run the async web server and periodic background sync scheduler.
- `edookit-client weather` — Refresh weather forecasts and update dashboard data.
- `edookit-client calendar` — Refresh the configured family Google iCal feed and update dashboard data.
- `edookit-client summary` / `edookit-client web` — Regenerate Markdown, `.ics`, and JSON outputs from the latest local snapshot.

## Credits

This project relies heavily on the following open-source libraries and services:

- **[pyedookit](https://github.com/TFoxik/pyedookit)** — Async Python client and HTML parsers for the Edookit parent portal, powering authentication, session renewal, and structured extraction of timetables, messages, events, homework, exams, payments, and grades.
- **[Open-Meteo](https://open-meteo.com/)** — Free weather forecast API for hourly and daily temperature, precipitation, wind, and sunrise/sunset data.
- **[Alojz.cz](https://alojz.cz/)** — Czech plain-language daily weather advice.
- **[aiohttp](https://docs.aiohttp.org/)**, **[BeautifulSoup](https://www.crummy.com/software/BeautifulSoup/)**, and **[lxml](https://lxml.de/)** — Async HTTP server/client and HTML parsing.
- **[icalendar](https://icalendar.readthedocs.io/)** and **[recurring-ical-events](https://github.com/niccokunzmann/recurring-ical-events)** — RFC 5545 iCalendar parsing and recurrence expansion for family `.ics` feeds.
- **[Svelte](https://svelte.dev/)**, **[Vite](https://vite.dev/)**, **[uv](https://docs.astral.sh/uv/)**, and **[Bun](https://bun.sh/)** — Frontend UI framework, bundler, and Python/JS tooling.
