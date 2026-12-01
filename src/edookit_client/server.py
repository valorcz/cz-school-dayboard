"""Async web dashboard server and periodic background sync scheduler."""

from __future__ import annotations

import asyncio
import json
import signal
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from aiohttp import web
from pyedookit import PORTAL_TZ

from .config import Config
from .sync import (
    backfill_portal,
    load_snapshot,
    materialize_outputs,
    sync_portal,
    sync_weather,
)
from .weather import load_weather


@dataclass(slots=True)
class ServerState:
    """Mutable runtime state exposed on `/healthz`."""

    started_at: str
    sync_interval_minutes: int
    weather_interval_minutes: int
    last_sync_at: str | None = None
    last_sync_ok: bool | None = None
    last_sync_error: str | None = None
    last_weather_at: str | None = None
    next_sync_at: str | None = None
    sync_in_progress: bool = False


def _now_iso() -> str:
    return datetime.now(PORTAL_TZ).isoformat()


def _read_data_json_synced_at(data_json_path: Path) -> str | None:
    if not data_json_path.exists():
        return None
    try:
        loaded = json.loads(data_json_path.read_text(encoding="utf-8"))
        val = loaded.get("synced_at") if isinstance(loaded, dict) else None
        return str(val) if val else None
    except (OSError, ValueError):
        return None


def _iso_age_seconds(raw_iso: str | None) -> float | None:
    if not raw_iso:
        return None
    try:
        dt = datetime.fromisoformat(raw_iso)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=PORTAL_TZ)
    return max(0.0, (datetime.now(PORTAL_TZ) - dt).total_seconds())


def _snapshot_age_seconds(data_dir: Path) -> float | None:
    """Return age in seconds of `data/snapshot.json`, or `None` if missing/invalid."""
    snapshot_path = data_dir / "snapshot.json"
    if not snapshot_path.exists():
        return None
    try:
        snapshot = load_snapshot(data_dir)
    except (OSError, ValueError):
        return None
    return _iso_age_seconds(snapshot.get("synced_at"))


def create_app(data_dir: Path, static_dir: Path, state: ServerState) -> web.Application:
    """Build the aiohttp application serving static UI assets and live exported data."""
    web_out_dir = data_dir / "output" / "web"
    resolved_static = static_dir.resolve()
    assets_root = (resolved_static / "assets").resolve()

    async def handle_healthz(_request: web.Request) -> web.Response:
        synced_at = _read_data_json_synced_at(web_out_dir / "data.json") or state.last_sync_at
        payload: dict[str, Any] = {
            "status": "ok",
            "synced_at": synced_at,
            **asdict(state),
        }
        return web.json_response(payload, headers={"Cache-Control": "no-store"})

    async def handle_data_json(_request: web.Request) -> web.Response:
        target = web_out_dir / "data.json"
        if not target.is_file():
            return web.json_response(
                {"error": "Initial sync in progress"},
                status=503,
                headers={"Cache-Control": "no-store"},
            )
        return web.FileResponse(
            target,
            headers={
                "Content-Type": "application/json; charset=utf-8",
                "Cache-Control": "no-store",
            },
        )

    async def handle_ics(_request: web.Request) -> web.Response:
        target = web_out_dir / "school.ics"
        if not target.is_file():
            return web.Response(
                status=404,
                text="school.ics not generated yet",
                headers={"Cache-Control": "no-store"},
            )
        return web.FileResponse(
            target,
            headers={
                "Content-Type": "text/calendar; charset=utf-8",
                "Cache-Control": "no-store",
            },
        )

    async def handle_index(_request: web.Request) -> web.Response:
        index_path = resolved_static / "index.html"
        if not index_path.is_file():
            return web.Response(
                status=404,
                text="Frontend not built yet. Run `make web-build` or build the container image.",
            )
        return web.FileResponse(
            index_path,
            headers={"Cache-Control": "no-cache"},
        )

    async def handle_asset(request: web.Request) -> web.Response:
        tail = request.match_info.get("tail", "")
        candidate = (assets_root / tail).resolve()
        if not candidate.is_relative_to(assets_root) or not candidate.is_file():
            raise web.HTTPNotFound()
        return web.FileResponse(
            candidate,
            headers={"Cache-Control": "public, max-age=31536000, immutable"},
        )

    app = web.Application()
    app.router.add_get("/healthz", handle_healthz)
    app.router.add_get("/data.json", handle_data_json)
    app.router.add_get("/school.ics", handle_ics)
    app.router.add_get("/", handle_index)
    app.router.add_get("/index.html", handle_index)
    app.router.add_get("/assets/{tail:.+}", handle_asset)
    return app


async def run_portal_sync_once(
    config: Config,
    state: ServerState,
    lock: asyncio.Lock,
    *,
    max_messages: int = 10,
    include_unread: bool = False,
    backfill_on_first_run: bool = True,
    backfill_weeks: int = 52,
) -> bool:
    """Run one portal sync (or initial backfill) safely, recording status in `state`."""
    async with lock:
        state.sync_in_progress = True
        try:
            is_first_run = backfill_on_first_run and not (
                config.data_dir / "timetable_history.json"
            ).exists()
            if is_first_run:
                print(
                    f"[{_now_iso()}] Initial run: backfilling up to {backfill_weeks} weeks...",
                    flush=True,
                )
                snapshot = await backfill_portal(
                    config,
                    weeks=backfill_weeks,
                    max_messages=max(max_messages, 200),
                    include_unread=include_unread,
                )
            else:
                snapshot = await sync_portal(
                    config,
                    max_messages=max_messages,
                    include_unread=include_unread,
                )
            synced_at = str(snapshot.get("synced_at") or _now_iso())
            state.last_sync_at = synced_at
            state.last_sync_ok = True
            state.last_sync_error = None
            state.last_weather_at = synced_at
            lessons_count = len((snapshot.get("timetable") or {}).get("lessons") or [])
            inbox_count = len(snapshot.get("inbox") or [])
            mode = "backfill" if is_first_run else "sync"
            print(
                f"[{synced_at}] Portal {mode} complete: "
                f"{lessons_count} week lessons, {inbox_count} inbox messages.",
                flush=True,
            )
            return True
        except asyncio.CancelledError:
            raise
        except Exception as err:
            state.last_sync_ok = False
            state.last_sync_error = f"{type(err).__name__}: {err}"
            print(
                f"[{_now_iso()}] Warning: portal sync failed: {state.last_sync_error}",
                file=sys.stderr,
                flush=True,
            )
            return False
        finally:
            state.sync_in_progress = False


async def _run_weather_sync_once(
    config: Config,
    state: ServerState,
    lock: asyncio.Lock,
    *,
    weather_interval_minutes: int,
) -> bool:
    async with lock:
        cached = load_weather(config.data_dir)
        age = _iso_age_seconds((cached or {}).get("fetched_at"))
        if age is not None and age < weather_interval_minutes * 30:
            return True
        try:
            weather = await sync_weather(config)
            fetched_at = str(weather.get("fetched_at") or _now_iso())
            state.last_weather_at = fetched_at
            print(f"[{fetched_at}] Weather refreshed.", flush=True)
            return True
        except asyncio.CancelledError:
            raise
        except Exception as err:
            print(
                f"[{_now_iso()}] Warning: weather sync failed: {type(err).__name__}: {err}",
                file=sys.stderr,
                flush=True,
            )
            return False


async def run_server(
    config: Config,
    *,
    host: str = "127.0.0.1",
    port: int = 8000,
    static_dir: Path | None = None,
    sync_interval_minutes: int = 60,
    weather_interval_minutes: int = 30,
    max_messages: int = 10,
    include_unread: bool = False,
    backfill_on_first_run: bool = True,
    backfill_weeks: int = 52,
) -> None:
    """Serve the web dashboard and keep data updated on a periodic schedule."""
    resolved_static = static_dir if static_dir is not None else (config.data_dir / "output" / "web")
    data_json_path = config.data_dir / "output" / "web" / "data.json"
    if (config.data_dir / "snapshot.json").exists() and not data_json_path.exists():
        materialize_outputs(
            load_snapshot(config.data_dir),
            config.data_dir,
            retention_days=config.timetable_retention_days,
            school_name=config.school_name or config.school,
        )

    state = ServerState(
        started_at=_now_iso(),
        sync_interval_minutes=max(0, sync_interval_minutes),
        weather_interval_minutes=max(0, weather_interval_minutes),
        last_sync_at=_read_data_json_synced_at(data_json_path),
    )

    app = create_app(config.data_dir, resolved_static, state)
    runner = web.AppRunner(app, access_log=None)
    await runner.setup()
    site = web.TCPSite(runner, host, port)
    await site.start()

    print(
        f"[{_now_iso()}] Serving Edookit dashboard on http://{host}:{port} "
        f"(data={config.data_dir}, static={resolved_static}, "
        f"sync={state.sync_interval_minutes}m, weather={state.weather_interval_minutes}m)",
        flush=True,
    )

    lock = asyncio.Lock()
    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            pass

    def _set_next_sync(seconds: float) -> None:
        state.next_sync_at = (datetime.now(PORTAL_TZ) + timedelta(seconds=seconds)).isoformat()

    async def portal_sync_loop() -> None:
        interval_sec = state.sync_interval_minutes * 60
        age = _snapshot_age_seconds(config.data_dir)
        fresh_threshold = min(interval_sec, 600)
        if age is not None and age < fresh_threshold:
            wait_sec = max(1.0, interval_sec - age)
            _set_next_sync(wait_sec)
            print(
                f"[{_now_iso()}] Existing snapshot is {int(age)}s old; "
                f"next portal sync in {int(wait_sec)}s.",
                flush=True,
            )
            await asyncio.sleep(wait_sec)

        while not stop_event.is_set():
            await run_portal_sync_once(
                config,
                state,
                lock,
                max_messages=max_messages,
                include_unread=include_unread,
                backfill_on_first_run=backfill_on_first_run,
                backfill_weeks=backfill_weeks,
            )
            _set_next_sync(interval_sec)
            await asyncio.sleep(interval_sec)

    async def weather_sync_loop() -> None:
        interval_sec = state.weather_interval_minutes * 60
        while not stop_event.is_set():
            await asyncio.sleep(interval_sec)
            await _run_weather_sync_once(
                config,
                state,
                lock,
                weather_interval_minutes=state.weather_interval_minutes,
            )

    bg_tasks: list[asyncio.Task[None]] = []
    if state.sync_interval_minutes > 0:
        bg_tasks.append(asyncio.create_task(portal_sync_loop(), name="portal-sync"))
    if state.weather_interval_minutes > 0 and (
        state.sync_interval_minutes == 0
        or state.weather_interval_minutes < state.sync_interval_minutes
    ):
        bg_tasks.append(asyncio.create_task(weather_sync_loop(), name="weather-sync"))

    try:
        await stop_event.wait()
    finally:
        for task in bg_tasks:
            task.cancel()
        if bg_tasks:
            await asyncio.gather(*bg_tasks, return_exceptions=True)
        await runner.cleanup()
        print(f"[{_now_iso()}] Server stopped.", flush=True)
