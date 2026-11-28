"""Lightweight TTL file cache to keep searches fast and polite to public APIs."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any


class TTLCache:
    """Simple JSON-backed TTL cache stored in user cache directory."""

    def __init__(self, cache_dir: Path | None = None, default_ttl_seconds: int = 900) -> None:
        if cache_dir is None:
            env_dir = os.environ.get("OPPORTUNITY_SCANNER_CACHE_DIR")
            if env_dir:
                cache_dir = Path(env_dir)
            else:
                xdg = os.environ.get("XDG_CACHE_HOME")
                base = Path(xdg) if xdg else Path.home() / ".cache"
                cache_dir = base / "opportunity-scanner"
        self.cache_dir = cache_dir
        self.default_ttl_seconds = default_ttl_seconds
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            self.cache_dir = Path(tempfile.gettempdir()) / "opportunity-scanner-cache"
            self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _path_for(self, key: str) -> Path:
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:24]
        return self.cache_dir / f"{digest}.json"

    def get(self, key: str) -> Any | None:
        path = self._path_for(key)
        if not path.exists():
            return None
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        expires_at = payload.get("expires_at", 0)
        if time.time() > expires_at:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
            return None
        return payload.get("value")

    def set(self, key: str, value: Any, ttl_seconds: int | None = None) -> None:
        ttl = self.default_ttl_seconds if ttl_seconds is None else ttl_seconds
        path = self._path_for(key)
        payload = {
            "key": key,
            "stored_at": time.time(),
            "expires_at": time.time() + ttl,
            "value": value,
        }
        try:
            path.write_text(json.dumps(payload), encoding="utf-8")
        except OSError:
            pass
