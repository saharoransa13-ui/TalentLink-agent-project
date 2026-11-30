"""Small client for the ESCO web-service API (European Commission).

No API key or registration is needed. Responses are cached in
data/role_sources/esco/ for 90 days.

Data source credit: this project uses the ESCO classification of the
European Commission.
"""
import hashlib
import json
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = ROOT / "data" / "role_sources" / "esco"
BASE_URL = "https://ec.europa.eu/esco/api"
CACHE_SECONDS = 90 * 24 * 3600   # three months
TIMEOUT = 30


class EscoError(RuntimeError):
    """A request to ESCO failed."""


def _cache_path(path: str, params: dict) -> Path:
    raw = path + "?" + json.dumps(params or {}, sort_keys=True)
    name = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]
    return CACHE_DIR / f"{name}.json"


def get(path: str, params: dict | None = None, use_cache: bool = True) -> dict:
    """GET an ESCO API path (for example "/search") and return the JSON body."""
    params = params or {}
    cache_file = _cache_path(path, params)
    if use_cache and cache_file.exists() and time.time() - cache_file.stat().st_mtime < CACHE_SECONDS:
        return json.loads(cache_file.read_text(encoding="utf-8"))["body"]

    try:
        response = requests.get(BASE_URL + path, params=params,
                                headers={"Accept": "application/json"}, timeout=TIMEOUT)
    except requests.RequestException as exc:
        raise EscoError(f"Could not reach ESCO: {type(exc).__name__}") from None
    if response.status_code == 429:
        raise EscoError("ESCO rate limit reached (HTTP 429). Wait a minute and try again.")
    if not response.ok:
        raise EscoError(f"ESCO returned HTTP {response.status_code} for {path}")

    body = response.json()
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file.write_text(
        json.dumps({"path": path, "params": params, "fetched_at": int(time.time()), "body": body},
                   ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    return body


def occupation(uri: str, language: str = "en") -> dict:
    """One occupation with its essential and optional skills."""
    return get("/resource/occupation", {"uri": uri, "language": language})
