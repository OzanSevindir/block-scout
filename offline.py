"""Offline guard: when on, the engine never calls SerpApi, Tavily, Anthropic or Seattle's open data portal.

BLOCKSCOUT_OFFLINE=1 turns it on, BLOCKSCOUT_OFFLINE=0 turns it off. When the variable is unset it is on
only if no API key is configured at all (a fresh clone is offline by default). Any other value counts
as on, so a typo fails safe.

guard(service) is called at every point where the engine is about to leave the machine and raises
OfflineError instead. Cached responses and saved runs are still served: reading a file is not a call out.
OfflineError is not a RuntimeError on purpose: the engine's "service unavailable" handlers must not
swallow it and carry on with an empty result.
"""
from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"), override=True)

ENV_VAR = "BLOCKSCOUT_OFFLINE"
KEY_VARS = {
    "Anthropic": ("ANTHROPIC_API_KEY", "CLAUDE_API"),
    "Tavily": ("TAVILY_API_KEY", "Tavily_API"),
    "SerpApi": ("SERPAPI_API_KEY",),
}
_OFF = {"0", "false", "no", "off"}


class OfflineError(Exception):
    """An outbound call to SerpApi, Tavily or Anthropic was attempted while offline."""

    def __init__(self, service: str, why: str):
        self.service = service
        super().__init__(f"Offline ({why}): {service} was not called. "
                         f"Set {ENV_VAR}=0 and configure API keys for live runs.")


def keys_configured() -> dict[str, bool]:
    """Which services have a key set. Never returns or logs the keys themselves."""
    return {svc: any((os.getenv(v) or "").strip() for v in names) for svc, names in KEY_VARS.items()}


def reason() -> str | None:
    """Why the guard is on, or None when it is off. Read from the environment on every call."""
    raw = (os.getenv(ENV_VAR) or "").strip().lower()
    if raw:
        return None if raw in _OFF else f"{ENV_VAR}={raw}"
    return None if any(keys_configured().values()) else "no API keys configured"


def is_offline() -> bool:
    return reason() is not None


def guard(service: str) -> None:
    """Raise OfflineError if the guard is on. Call right before any outbound request."""
    why = reason()
    if why is not None:
        raise OfflineError(service, why)


def status() -> dict:
    """For the UI and API: {"offline", "reason", "keys": {service: bool}}."""
    why = reason()
    return {"offline": why is not None, "reason": why, "keys": keys_configured()}
