"""Multi-key rotation pool for the Gemini REST API.

Lets us bypass per-key free-tier limits by rotating through N keys. Keys are
read from `[app].gemini_api_keys` (list of strings) in config.toml; the legacy
single-key field `gemini_api_key` is honored as a fallback for back-compat.

Behavior:
- Round-robin pick across keys on every call.
- On HTTP 429 with a per-minute (RPM) cooldown → mark that key with a Retry-After
  cooldown and move on.
- On HTTP 429/403 that looks like a per-day (RPD) exhaustion → drop the key for
  the lifetime of the process.
- On 5xx → small backoff, retry with another key.
- All state is in-memory; restarting the process re-enables everything.
"""
import json
import re
import threading
import time
from typing import Optional

import requests
from loguru import logger

from app.config import config

GEMINI_URL_TEMPLATE = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    "{model}:generateContent?key={key}"
)
DEFAULT_MODEL = "gemini-2.5-flash"
COOLDOWN_DEFAULT_SECONDS = 60.0
MAX_ATTEMPTS_FACTOR = 2  # try each key up to N times in one call


class GeminiKeyPool:
    """Thread-safe key rotator with cooldown + daily-exhaustion tracking."""

    def __init__(self, keys: list[str]):
        if not keys:
            raise RuntimeError(
                "No Gemini keys configured. Set [app].gemini_api_keys = [...] "
                "or [app].gemini_api_key in config.toml."
            )
        self.keys = list(keys)
        self.cooldowns: dict[str, float] = {}  # key → unix ts when unblocked
        self.daily_exhausted: set[str] = set()
        self._lock = threading.Lock()
        self._idx = 0
        logger.info(f"gemini key pool initialized with {len(self.keys)} keys")

    @staticmethod
    def _label(key: str) -> str:
        # last 6 chars only, never log the full key
        return f"...{key[-6:]}" if len(key) > 6 else "<key>"

    def _is_available(self, key: str, now: float) -> bool:
        if key in self.daily_exhausted:
            return False
        return self.cooldowns.get(key, 0) <= now

    def acquire(self) -> Optional[str]:
        """Return next available key (round-robin). None if all are blocked."""
        with self._lock:
            now = time.time()
            n = len(self.keys)
            for offset in range(n):
                idx = (self._idx + offset) % n
                key = self.keys[idx]
                if self._is_available(key, now):
                    self._idx = (idx + 1) % n
                    return key
            return None

    def shortest_wait(self) -> float:
        """Seconds until any key recovers; 0 if some available; inf if all daily-exhausted."""
        with self._lock:
            now = time.time()
            cooldowns = [
                self.cooldowns.get(k, 0)
                for k in self.keys
                if k not in self.daily_exhausted
            ]
            if not cooldowns:
                return float("inf")
            future = [cd - now for cd in cooldowns if cd > now]
            return min(future) if future else 0.0

    def mark_429(self, key: str, retry_after: float = COOLDOWN_DEFAULT_SECONDS) -> None:
        with self._lock:
            self.cooldowns[key] = time.time() + max(retry_after, 5.0)
        logger.warning(
            f"gemini key {self._label(key)} hit RPM 429, cooldown {retry_after:.0f}s"
        )

    def mark_daily(self, key: str) -> None:
        with self._lock:
            self.daily_exhausted.add(key)
        logger.warning(f"gemini key {self._label(key)} daily quota exhausted")


# ─── Singleton (rebuilt only when the configured key list changes) ────────────

_pool_instance: Optional[GeminiKeyPool] = None
_pool_keys_snapshot: tuple[str, ...] = ()


def _read_configured_keys() -> list[str]:
    """Read keys from config: prefer the list, fall back to single key."""
    raw_list = config.app.get("gemini_api_keys") or []
    if isinstance(raw_list, str):
        # tolerate "k1,k2,k3" instead of a TOML list
        raw_list = [part.strip() for part in raw_list.split(",")]
    keys = [k.strip() for k in raw_list if isinstance(k, str) and k.strip()]
    if keys:
        return keys
    single = (config.app.get("gemini_api_key") or "").strip()
    return [single] if single else []


def get_pool() -> GeminiKeyPool:
    """Return the process-wide pool, rebuilding it if the key list changed."""
    global _pool_instance, _pool_keys_snapshot
    keys = _read_configured_keys()
    snapshot = tuple(keys)
    if _pool_instance is None or snapshot != _pool_keys_snapshot:
        _pool_instance = GeminiKeyPool(keys)
        _pool_keys_snapshot = snapshot
    return _pool_instance


# ─── Error classification ─────────────────────────────────────────────────────


def _classify_error(status: int, body: str) -> str:
    """Return one of: 'cooldown' | 'daily' | 'transient' | 'fatal'."""
    if status == 429:
        # Body distinguishes per-day vs per-minute exhaustion.
        if (
            "RequestsPerDayPerProjectPerModel" in body
            or ("free_tier_requests" in body and "Day" in body)
        ):
            return "daily"
        return "cooldown"
    if status == 403 and "quota" in body.lower():
        return "daily"
    if status in (500, 502, 503, 504):
        return "transient"
    return "fatal"


def _parse_retry_after(headers: dict, body: str) -> float:
    """Pull retry-after from header or body's "retry in 38.2s" phrasing."""
    ra = headers.get("Retry-After") or headers.get("retry-after")
    if ra:
        try:
            return float(ra)
        except ValueError:
            pass
    m = re.search(r"retry in ([\d.]+)s", body)
    if m:
        return float(m.group(1))
    return COOLDOWN_DEFAULT_SECONDS


# ─── Public call helper ───────────────────────────────────────────────────────


def call_gemini(payload: dict, model: str = DEFAULT_MODEL, timeout: int = 120) -> dict:
    """POST to Gemini, rotating keys on 429/quota; raise if all attempts fail."""
    pool = get_pool()
    max_attempts = max(len(pool.keys) * MAX_ATTEMPTS_FACTOR, 1)
    last_err: Optional[Exception] = None

    for _ in range(max_attempts):
        key = pool.acquire()
        if key is None:
            wait = pool.shortest_wait()
            if wait == float("inf"):
                raise RuntimeError("all gemini keys daily-exhausted")
            sleep_s = max(min(wait, 30.0), 1.0)
            logger.info(f"all gemini keys cooling, sleeping {sleep_s:.0f}s")
            time.sleep(sleep_s)
            continue

        url = GEMINI_URL_TEMPLATE.format(model=model, key=key)
        try:
            resp = requests.post(url, json=payload, timeout=timeout)
        except requests.exceptions.Timeout as e:
            last_err = e
            time.sleep(3)
            continue
        except requests.exceptions.RequestException as e:
            last_err = e
            time.sleep(3)
            continue

        body = resp.text[:2000]
        if resp.status_code == 200:
            try:
                return resp.json()
            except json.JSONDecodeError as e:
                last_err = e
                logger.warning(f"gemini 200 with non-json body: {body[:200]}")
                continue

        cls = _classify_error(resp.status_code, body)
        if cls == "cooldown":
            pool.mark_429(key, _parse_retry_after(dict(resp.headers), body))
            continue
        if cls == "daily":
            pool.mark_daily(key)
            continue
        if cls == "transient":
            last_err = RuntimeError(f"gemini {resp.status_code}: {body[:200]}")
            time.sleep(5)
            continue
        # fatal — bad request, bad key, etc. Surface immediately.
        raise RuntimeError(f"gemini fatal {resp.status_code}: {body[:300]}")

    raise last_err or RuntimeError("gemini call failed after retries")
