"""Deterministic Python client for the Edookit parent portal."""

from .config import Config, load_config, parse_school_slug

__all__ = ["Config", "load_config", "parse_school_slug"]
