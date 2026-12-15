"""Offline guard: when on, the engine never calls SerpApi, Tavily, Anthropic or Seattle's open data portal.

BLOCKSCOUT_OFFLINE=1 turns it on, BLOCKSCOUT_OFFLINE=0 turns it off. When the variable is unset it is on
only if the run under way has no API key at all (a fresh clone is offline by default). Any other value counts
as on, so a typo fails safe. Keys come from the run (keys.activate), never from the environment: even with
the guard off, a service whose key the run was not given is never called.

guard(service) is called at every point where the engine is about to leave the machine and raises
OfflineError instead. Cached responses and saved runs are still served: reading a file is not a call out.
OfflineError is not a RuntimeError on purpose: the engine's "service unavailable" handlers must not
swallow it and carry on with an empty result.
"""
from __future__ import annotations

import os

ENV_VAR = "BLOCKSCOUT_OFFLINE"
KEY_VARS = {     # where local development keeps each key (keys.Keys.from_env reads them; nothing else does)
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
                         f"Set {ENV_VAR}=0 and give the run its API keys for live runs.")


def keys_configured() -> dict[str, bool]:
    """Which services the run under way has a key for. Never returns or logs the keys themselves."""
    import keys   # keys imports this module for OfflineError
    return keys.current().present()


def reason() -> str | None:
    """Why the guard is on, or None when it is off. Read from the environment on every call."""
    raw = (os.getenv(ENV_VAR) or "").strip().lower()
    if raw:
        return None if raw in _OFF else f"{ENV_VAR}={raw}"
    return None if any(keys_configured().values()) else "no API keys configured"


def is_offline() -> bool:
    return reason() is not None


def guard(service: str) -> None:
    """Raise OfflineError if the guard is on, or if the run has no key for this service (a service that needs
    none, such as Seattle's open data, passes on the switch alone). Call right before any outbound request."""
    why = reason()
    if why is not None:
        raise OfflineError(service, why)
    if service in KEY_VARS and not keys_configured().get(service):
        raise OfflineError(service, f"this run has no {service} key")


def status() -> dict:
    """For the UI and API: {"offline", "reason", "keys": {service: bool}}."""
    why = reason()
    return {"offline": why is not None, "reason": why, "keys": keys_configured()}
