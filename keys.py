"""The API keys for one run: Anthropic, Tavily and SerpApi.

The engine never reads a key from the environment by itself. A run is handed a Keys object
(block_scout.scout(keys=...), scan.collect(keys=...), where.build(keys=...)); activate() gives it to serp,
tavily_tools and llm for the length of the run and takes it back afterwards. Local development fills one from
.env with Keys.from_env(); the API fills one from the request's headers and never from its own environment.

A key is never stored, logged, cached or echoed:
  - repr() and str() say only which keys are set;
  - scrub() blanks every active key out of a piece of text (cache.write, run files and error text use it);
  - while a run is active, every log record is scrubbed as it is made (the record factory), traceback included.

KeyProblem is what a service's refusal becomes: an invalid key, an account out of credits, or a rate limit.
It is an OfflineError on purpose: every handler that must never swallow a failed call out re-raises
OfflineError, so a refused key stops the run instead of leaving an empty stage behind.
"""
from __future__ import annotations

import logging
import os
import threading
from contextlib import contextmanager
from dataclasses import dataclass

import offline

ROOT = os.path.dirname(os.path.abspath(__file__))
SERVICES = ("Anthropic", "Tavily", "SerpApi")
FIELDS = {"Anthropic": "anthropic", "Tavily": "tavily", "SerpApi": "serpapi"}
# where local development keeps each key (the first name set wins); only Keys.from_env() reads these
ENV_NAMES = {"Anthropic": ("ANTHROPIC_API_KEY", "CLAUDE_API"), "Tavily": ("TAVILY_API_KEY", "Tavily_API"),
             "SerpApi": ("SERPAPI_API_KEY",)}
MIN_SCRUB_LEN = 6          # shorter values are not keys, and blanking them would mangle ordinary text
MASK = "***"
KINDS = ("invalid_key", "out_of_credits", "rate_limited")


@dataclass(frozen=True, repr=False)
class Keys:
    anthropic: str | None = None
    tavily: str | None = None
    serpapi: str | None = None

    def __post_init__(self):
        for f in ("anthropic", "tavily", "serpapi"):
            v = getattr(self, f)
            object.__setattr__(self, f, (v.strip() or None) if isinstance(v, str) else None)

    def get(self, service: str) -> str | None:
        return getattr(self, FIELDS[service]) if service in FIELDS else None

    def has(self, service: str) -> bool:
        return bool(self.get(service))

    def present(self) -> dict[str, bool]:
        """Which services have a key. Never the keys themselves."""
        return {s: self.has(s) for s in SERVICES}

    def any(self) -> bool:
        return any(self.present().values())

    def values(self) -> list[str]:
        return [v for v in (self.anthropic, self.tavily, self.serpapi) if v]

    def __repr__(self) -> str:
        return "Keys(" + ", ".join(f"{FIELDS[s]}={'set' if self.has(s) else 'missing'}" for s in SERVICES) + ")"

    __str__ = __repr__

    @classmethod
    def from_env(cls) -> "Keys":
        """For local development only: the keys in the environment (load_local_env() puts .env there first)."""
        def first(service: str) -> str | None:
            return next((os.environ[n] for n in ENV_NAMES[service] if (os.environ.get(n) or "").strip()), None)
        return cls(anthropic=first("Anthropic"), tavily=first("Tavily"), serpapi=first("SerpApi"))


class KeyProblem(offline.OfflineError):
    """A service refused the key: kind is invalid_key, out_of_credits or rate_limited. The message names the
    service and the kind, never the key."""

    def __init__(self, service: str, kind: str, detail: str = ""):
        Exception.__init__(self, f"{service}: {kind.replace('_', ' ')}" + (f" ({scrub(detail)[:200]})" if detail else ""))
        self.service, self.kind = service, kind if kind in KINDS else "invalid_key"


_lock = threading.Lock()
_active = Keys()
_resets: list = []          # functions that drop a module's cached client when the keys change


def current() -> Keys:
    """The keys of the run under way; Keys() (none) when no run is active."""
    return _active


def on_change(fn) -> None:
    """Register a module's 'drop your cached client' function. Called when keys are activated or put back."""
    if fn not in _resets:
        _resets.append(fn)


def _set(keys: Keys) -> None:
    global _active
    with _lock:
        _active = keys
    for fn in list(_resets):
        fn()


@contextmanager
def activate(keys: Keys | None):
    """Hand keys to serp, tavily_tools and llm for the length of a run, then put back what was there.
    None keeps whatever is active (a CLI run activates its .env keys once, in main())."""
    if keys is None:
        yield current()
        return
    if not isinstance(keys, Keys):
        raise TypeError("activate() takes a Keys object")
    before = current()
    _install_log_scrubber()
    _set(keys)
    try:
        yield keys
    finally:
        _set(before)


def scrub(text, keys: Keys | None = None) -> str:
    """text with every key blanked out: the active run's keys, and keys when given."""
    if not isinstance(text, str):
        text = str(text)
    for v in set(current().values() + (keys.values() if keys else [])):
        if len(v) >= MIN_SCRUB_LEN and v in text:
            text = text.replace(v, MASK)
    return text


_factory_installed = False


def _install_log_scrubber() -> None:
    """Scrub every log record as it is made, from any logger, traceback included. Installed once."""
    global _factory_installed
    with _lock:
        if _factory_installed:
            return
        _factory_installed = True
    base = logging.getLogRecordFactory()
    formatter = logging.Formatter()

    def factory(*args, **kwargs):
        record = base(*args, **kwargs)
        if not current().any():
            return record
        try:
            record.msg, record.args = scrub(record.getMessage()), ()
        except Exception:  # noqa: BLE001 - a record that cannot be formatted is dropped to its bare message
            record.msg, record.args = scrub(str(record.msg)), ()
        if record.exc_info:
            record.exc_text, record.exc_info = scrub(formatter.formatException(record.exc_info)), None
        if record.stack_info:
            record.stack_info = scrub(record.stack_info)
        return record

    logging.setLogRecordFactory(factory)


def load_local_env() -> None:
    """Local development: put .env's settings (and keys) into the environment, as the CLI always has. Called by
    the command-line entry points only; nothing reads .env at import time, and the API never calls this."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    load_dotenv(os.path.join(ROOT, ".env"), override=True)
