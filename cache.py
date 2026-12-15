"""JSON file cache: cache/{namespace}/{key}.json. Entries expire after 24 h unless ttl says otherwise.

CACHE_ROOT is read on every call, so a live API run points it at its own temporary folder. Every write is
scrubbed of the run's keys first (keys.scrub): a key never reaches a cache file, whatever a response held."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time

import keys

ROOT = os.path.dirname(os.path.abspath(__file__))
CACHE_ROOT = os.path.join(ROOT, "cache")
DAY = 24 * 3600


def key_of(obj) -> str:
    """sha1 of the canonical JSON form of obj."""
    return hashlib.sha1(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def path(namespace: str, key: str) -> str:
    return os.path.join(CACHE_ROOT, namespace, f"{key}.json")


def read(namespace: str, key: str, ttl: float | None = DAY):
    """Cached value, or None if missing, unreadable, or older than ttl seconds (ttl=None: any age)."""
    p = path(namespace, key)
    try:
        if ttl is not None and time.time() - os.path.getmtime(p) > ttl:
            return None
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def write(namespace: str, key: str, data) -> None:
    """Atomic write (temp file + replace) so parallel readers never see a partial file."""
    p = path(namespace, key)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(p), suffix=".tmp")
    try:
        text = keys.scrub(json.dumps(data, ensure_ascii=False, indent=1))
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, p)
    except OSError:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
