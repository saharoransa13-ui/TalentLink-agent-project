"""Small client for the O*NET Web Services API (version 2.0).

The key is read from ONET_API_KEY in .env and sent in the X-API-Key header.
Responses are cached in data/role_sources/onet/ for 90 days, so each
occupation is requested from O*NET at most once every three months.

Data source credit (required by the O*NET licence): this project incorporates
information from O*NET Web Services by the U.S. Department of Labor,
Employment and Training Administration (USDOL/ETA).
"""
import hashlib
import json
import os
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = ROOT / "data" / "role_sources" / "onet"
BASE_URL = "https://api-v2.onetcenter.org"
CACHE_SECONDS = 90 * 24 * 3600   # three months
TIMEOUT = 30

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass


class OnetError(RuntimeError):
    """A request to O*NET failed; the message never contains the API key."""


def _api_key() -> str:
    key = os.getenv("ONET_API_KEY", "").strip()
    if not key:
        raise OnetError("ONET_API_KEY is missing in .env")
    return key


def _cache_path(path: str, params: dict) -> Path:
    raw = path + "?" + json.dumps(params or {}, sort_keys=True)
    name = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]
    return CACHE_DIR / f"{name}.json"


def get(path: str, params: dict | None = None, use_cache: bool = True) -> dict:
    """GET an O*NET API path (for example "/online/search") and return the JSON body."""
    params = params or {}
    cache_file = _cache_path(path, params)
    if use_cache and cache_file.exists() and time.time() - cache_file.stat().st_mtime < CACHE_SECONDS:
        return json.loads(cache_file.read_text(encoding="utf-8"))["body"]

    try:
        response = requests.get(
            BASE_URL + path,
            params=params,
            headers={"X-API-Key": _api_key(), "Accept": "application/json"},
            timeout=TIMEOUT,
        )
    except requests.RequestException as exc:
        raise OnetError(f"Could not reach O*NET: {type(exc).__name__}") from None

    if response.status_code == 401:
        raise OnetError("O*NET rejected the API key (HTTP 401). Check ONET_API_KEY in .env.")
    if response.status_code == 429:
        raise OnetError("O*NET rate limit reached (HTTP 429). Wait a minute and try again.")
    if not response.ok:
        raise OnetError(f"O*NET returned HTTP {response.status_code} for {path}")

    body = response.json()
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file.write_text(
        json.dumps({"path": path, "params": params, "fetched_at": int(time.time()), "body": body},
                   ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    return body


def search(keyword: str, limit: int = 5) -> list[dict]:
    """Occupations whose title best matches the keyword: [{"code", "title"}, ...]."""
    body = get("/online/search", {"keyword": keyword, "start": 1, "end": limit})
    return [{"code": o["code"], "title": o["title"]} for o in body.get("occupation", [])]
