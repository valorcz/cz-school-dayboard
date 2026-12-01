"""Secure local persistence for Edookit/Plus4U sessions."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import aiohttp
from pyedookit import EdookitClient, Session, login

from .config import Config


def load_session(path: Path) -> Session | None:
    """Load a persisted `Session` from disk, returning `None` if missing or invalid."""
    if not path.exists():
        return None
    try:
        raw = path.read_text(encoding="utf-8")
        if not raw.strip():
            return None
        return Session.from_json(raw)
    except (OSError, ValueError):
        return None


def save_session(path: Path, session: Session) -> None:
    """Persist `Session` atomically with `0o600` permissions."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = session.to_json()

    fd, tmp_name = tempfile.mkstemp(prefix=".session-", suffix=".tmp", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        os.chmod(tmp_path, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
        os.replace(tmp_path, path)
        os.chmod(path, 0o600)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


async def login_and_save(config: Config, http: aiohttp.ClientSession) -> Session:
    """Authenticate with Plus4U/Edookit and persist the resulting session."""
    session = await login(config.school, config.login, config.password, http=http)
    save_session(config.session_file, session)
    return session


def build_client(
    config: Config,
    session: Session,
    http: aiohttp.ClientSession,
) -> EdookitClient:
    """Create an `EdookitClient` wired to persist renewed sessions."""
    return EdookitClient(
        session,
        http=http,
        on_session_update=lambda updated: save_session(config.session_file, updated),
    )


async def get_authenticated_client(
    config: Config,
    http: aiohttp.ClientSession,
    *,
    force_login: bool = False,
) -> tuple[EdookitClient, bool]:
    """Return `(EdookitClient, used_cached_session)`."""
    session: Session | None = None
    used_cached = False

    if not force_login:
        session = load_session(config.session_file)
        if session is not None and getattr(session, "school", config.school) == config.school:
            used_cached = True
        else:
            session = None

    if session is None:
        session = await login_and_save(config, http)
        used_cached = False

    return build_client(config, session, http), used_cached
