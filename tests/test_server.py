"""Tests for the built-in aiohttp dashboard server and periodic sync scheduler."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from aiohttp.test_utils import TestClient, TestServer

from edookit_client import server as server_mod
from edookit_client.config import Config
from edookit_client.server import ServerState, create_app, run_portal_sync_once


def test_server_routes_serve_static_assets_and_live_data(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    static_dir = tmp_path / "web-dist"
    (static_dir / "assets").mkdir(parents=True)
    (static_dir / "index.html").write_text("<html><body>Dashboard</body></html>", encoding="utf-8")
    (static_dir / "assets" / "app.js").write_text("console.log('ok');", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("top-secret", encoding="utf-8")

    state = ServerState(
        started_at="2026-12-01T22:00:00+01:00",
        sync_interval_minutes=60,
        weather_interval_minutes=30,
    )

    async def _exercise() -> None:
        app = create_app(data_dir, static_dir, state)
        async with TestClient(TestServer(app)) as client:
            # Before initial sync: /healthz is 200 ok, /data.json is 503, /school.ics is 404
            health = await client.get("/healthz")
            assert health.status == 200
            health_json = await health.json()
            assert health_json["status"] == "ok"
            assert health_json["sync_interval_minutes"] == 60

            missing_data = await client.get("/data.json")
            assert missing_data.status == 503

            missing_ics = await client.get("/school.ics")
            assert missing_ics.status == 404

            # Static index and immutable assets work; traversal outside assets is rejected
            index = await client.get("/")
            assert index.status == 200
            assert "Dashboard" in await index.text()

            asset = await client.get("/assets/app.js")
            assert asset.status == 200
            assert "immutable" in asset.headers["Cache-Control"]

            traversal = await client.get("/assets/../../secret.txt")
            assert traversal.status == 404

            # After data.json and school.ics are materialized into /data/output/web/
            web_out = data_dir / "output" / "web"
            web_out.mkdir(parents=True)
            (web_out / "data.json").write_text(
                json.dumps({"synced_at": "2026-12-01T22:05:00+01:00", "school": "example-school"}),
                encoding="utf-8",
            )
            (web_out / "school.ics").write_text("BEGIN:VCALENDAR\r\nEND:VCALENDAR\r\n", encoding="utf-8")

            live_data = await client.get("/data.json")
            assert live_data.status == 200
            assert live_data.headers["Cache-Control"] == "no-store"
            assert (await live_data.json())["school"] == "example-school"

            live_ics = await client.get("/school.ics")
            assert live_ics.status == 200
            assert "text/calendar" in live_ics.headers["Content-Type"]

            health_after = await client.get("/healthz")
            assert (await health_after.json())["synced_at"] == "2026-12-01T22:05:00+01:00"

    asyncio.run(_exercise())


def test_run_portal_sync_once_first_run_backfill_subsequent_sync_and_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    cfg = Config(
        school="example-school",
        base_url="https://example-school.edookit.net",
        login="parent@example.com",
        password="pw",
        data_dir=data_dir,
        session_file=data_dir / "session.json",
    )
    state = ServerState(
        started_at="2026-12-01T22:00:00+01:00",
        sync_interval_minutes=60,
        weather_interval_minutes=30,
    )
    lock = asyncio.Lock()
    calls: list[str] = []

    async def fake_backfill(config, **kwargs):
        calls.append(f"backfill:{kwargs['weeks']}:{kwargs['max_messages']}")
        (config.data_dir / "timetable_history.json").write_text("{}", encoding="utf-8")
        return {
            "synced_at": "2026-12-01T22:01:00+01:00",
            "timetable": {"lessons": [{}]},
            "inbox": [{}],
        }

    async def fake_sync(config, **kwargs):
        calls.append(f"sync:{kwargs['max_messages']}")
        return {
            "synced_at": "2026-12-01T23:01:00+01:00",
            "timetable": {"lessons": [{}, {}]},
            "inbox": [{}, {}],
        }

    monkeypatch.setattr(server_mod, "backfill_portal", fake_backfill)
    monkeypatch.setattr(server_mod, "sync_portal", fake_sync)

    # First run: timetable_history.json does not exist -> backfill
    ok1 = asyncio.run(
        run_portal_sync_once(
            cfg,
            state,
            lock,
            max_messages=10,
            backfill_on_first_run=True,
            backfill_weeks=52,
        )
    )
    assert ok1 is True
    assert calls == ["backfill:52:200"]
    assert state.last_sync_ok is True
    assert state.last_sync_at == "2026-12-01T22:01:00+01:00"
    assert state.sync_in_progress is False

    # Second run: timetable_history.json exists -> regular sync
    ok2 = asyncio.run(
        run_portal_sync_once(
            cfg,
            state,
            lock,
            max_messages=10,
            backfill_on_first_run=True,
            backfill_weeks=52,
        )
    )
    assert ok2 is True
    assert calls == ["backfill:52:200", "sync:10"]
    assert state.last_sync_at == "2026-12-01T23:01:00+01:00"

    # Transient failure must not raise and must record error on state
    async def failing_sync(config, **kwargs):
        raise RuntimeError("portal offline")

    monkeypatch.setattr(server_mod, "sync_portal", failing_sync)
    ok3 = asyncio.run(run_portal_sync_once(cfg, state, lock))
    assert ok3 is False
    assert state.last_sync_ok is False
    assert state.last_sync_error == "RuntimeError: portal offline"
    assert state.sync_in_progress is False
