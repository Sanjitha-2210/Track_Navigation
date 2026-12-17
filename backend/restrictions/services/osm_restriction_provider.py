"""OpenStreetMap Overpass API provider for Module 05 road restriction intelligence."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import logging
import random
import threading
import time
from typing import Any, Iterator

import requests
from django.conf import settings
from django.core.cache import cache
from rest_framework import status

from api.http_client import parse_retry_after

logger = logging.getLogger("restrictions.overpass")

OSM_ATTRIBUTION = "© OpenStreetMap contributors (ODbL)"
OVERPASS_RATE_LIMIT_KEY = "routewise:overpass:rate_limit_cooldown"
OVERPASS_COOLDOWN_SECONDS = 60
RETRYABLE_STATUS_CODES = {500, 502, 503, 504}

_INFLIGHT_GUARD = threading.Lock()
_INFLIGHT_LOCKS: dict[str, threading.Lock] = {}
_INFLIGHT_REFS: dict[str, int] = {}


@contextmanager
def _single_flight_lock(key: str) -> Iterator[None]:
    """Serialize concurrent Overpass requests for the same corridor key."""
    with _INFLIGHT_GUARD:
        lock = _INFLIGHT_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _INFLIGHT_LOCKS[key] = lock
            _INFLIGHT_REFS[key] = 0
        _INFLIGHT_REFS[key] += 1

    lock.acquire()
    try:
        yield
    finally:
        lock.release()
        with _INFLIGHT_GUARD:
            remaining = _INFLIGHT_REFS.get(key, 1) - 1
            if remaining <= 0:
                _INFLIGHT_REFS.pop(key, None)
                _INFLIGHT_LOCKS.pop(key, None)
            else:
                _INFLIGHT_REFS[key] = remaining


class RestrictionServiceError(Exception):
    """Base error raised when restriction provider retrieval fails."""

    def __init__(self, code: str, message: str, http_status: int) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


class RestrictionTimeoutError(RestrictionServiceError):
    def __init__(self) -> None:
        super().__init__(
            code="overpass_timeout",
            message="Road restriction service timed out. Please retry.",
            http_status=status.HTTP_504_GATEWAY_TIMEOUT,
        )


class RestrictionRateLimitError(RestrictionServiceError):
    def __init__(self) -> None:
        super().__init__(
            code="overpass_rate_limited",
            message="Overpass API rate limit reached. Please wait ~1 minute and retry.",
            http_status=status.HTTP_429_TOO_MANY_REQUESTS,
        )


class RestrictionProviderError(RestrictionServiceError):
    def __init__(
        self, message: str = "Road restriction service is currently unavailable."
    ) -> None:
        super().__init__(
            code="overpass_provider_error",
            message=message,
            http_status=status.HTTP_502_BAD_GATEWAY,
        )


def compute_corridor_bbox(
    coordinates: list[list[float]], padding_deg: float = 0.005
) -> tuple[float, float, float, float]:
    """Compute (south, west, north, east) bounding box around [lng, lat] coordinates."""
    lngs = [float(pt[0]) for pt in coordinates]
    lats = [float(pt[1]) for pt in coordinates]
    return (
        round(min(lats) - padding_deg, 4),
        round(min(lngs) - padding_deg, 4),
        round(max(lats) + padding_deg, 4),
        round(max(lngs) + padding_deg, 4),
    )


def _sample_polyline_points(
    routes: list[dict[str, Any]], max_points: int = 45
) -> list[tuple[float, float]]:
    """Sample representative (lat, lng) points along candidate routes for Overpass corridor queries."""
    sampled: list[tuple[float, float]] = []
    per_route_budget = max(2, max_points // max(1, len(routes)))
    for r in routes:
        coords = (r.get("geometry") or {}).get("coordinates") or []
        if not coords:
            continue
        if len(coords) <= per_route_budget:
            chosen = coords
        else:
            step = (len(coords) - 1) / (per_route_budget - 1)
            chosen = [coords[int(round(i * step))] for i in range(per_route_budget)]
        for pt in chosen:
            if isinstance(pt, (list, tuple)) and len(pt) >= 2:
                sampled.append((round(float(pt[1]), 4), round(float(pt[0]), 4)))
    return sampled


def build_overpass_query(
    bbox: tuple[float, float, float, float],
    corridor_points: list[tuple[float, float]] | None = None,
) -> str:
    """Build a tag-indexed Overpass QL query for truck restrictions and road hazards."""
    if corridor_points and len(corridor_points) >= 2:
        pts_str = ",".join(f"{lat},{lng}" for lat, lng in corridor_points)
        scope = f"(around:200,{pts_str})"
    else:
        s, w, n, e = bbox
        scope = f"({s},{w},{n},{e})"

    return (
        f"[out:json][timeout:8];"
        f"("
        f'way{scope}["maxheight"];'
        f'way{scope}["maxheight:physical"];'
        f'way{scope}["maxheight:conditional"];'
        f'way{scope}["maxweight"];'
        f'way{scope}["maxweight:conditional"];'
        f'way{scope}["maxaxleload"];'
        f'way{scope}["maxwidth"];'
        f'way{scope}["maxlength"];'
        f'way{scope}["hgv"~"^(no|destination)$"];'
        f'way{scope}["hgv:conditional"];'
        f'way{scope}["access"~"^(no|private)$"]["highway"];'
        f'way{scope}["motor_vehicle"~"^(no|private)$"]["highway"];'
        f'way{scope}["narrow"="yes"]["highway"];'
        f'way{scope}["hazard"];'
        f'way{scope}["highway"="construction"];'
        f'way{scope}["construction"]["highway"];'
        f'way{scope}["ford"="yes"];'
        f'way{scope}["flood_prone"="yes"];'
        f'way{scope}["smoothness"~"^(very_bad|horrible|very_horrible|impassable)$"];'
        f'node{scope}["maxheight"];'
        f'node{scope}["maxweight"];'
        f'node{scope}["maxwidth"];'
        f'node{scope}["hazard"];'
        f'node{scope}["ford"="yes"];'
        f");"
        f"out center tags;"
    )


def _get_overpass_endpoints() -> list[str]:
    primary = getattr(
        settings, "OVERPASS_BASE_URL", "https://overpass-api.de/api/interpreter"
    ).strip()
    fallbacks = getattr(
        settings,
        "OVERPASS_FALLBACK_URLS",
        [
            "https://overpass.private.coffee/api/interpreter",
            "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
        ],
    )
    endpoints = [primary]
    for url in fallbacks:
        cleaned = str(url).strip()
        if cleaned and cleaned not in endpoints:
            endpoints.append(cleaned)
    return endpoints


def _request_overpass(
    query: str,
    timeout_seconds: float,
    max_retries: int = 1,
    total_budget_seconds: float = 8.0,
) -> dict[str, Any]:
    """Execute Overpass POST request across configured endpoints within a strict time budget."""
    if cache.get(OVERPASS_RATE_LIMIT_KEY):
        raise RestrictionRateLimitError()

    endpoints = _get_overpass_endpoints()
    last_exc: Exception | None = None
    last_status: int | None = None
    deadline = time.monotonic() + total_budget_seconds

    for endpoint in endpoints:
        if time.monotonic() >= deadline:
            break
        for attempt in range(max_retries + 1):
            remaining = max(2.0, deadline - time.monotonic())
            read_timeout = min(timeout_seconds, remaining)
            try:
                response = requests.post(
                    endpoint,
                    data={"data": query},
                    headers={
                        "Accept": "application/json, text/plain, */*",
                        "User-Agent": "RouteWiseAI/1.0 (truck-navigation-osm-client)",
                    },
                    timeout=(min(3.0, read_timeout), read_timeout),
                )
            except requests.Timeout as exc:
                last_exc = exc
                if attempt < max_retries:
                    time.sleep(0.3 * (attempt + 1))
                    continue
                break
            except requests.RequestException as exc:
                last_exc = exc
                if attempt < max_retries:
                    time.sleep(0.3 * (attempt + 1))
                    continue
                break

            last_status = response.status_code

            if response.status_code == 429:
                retry_after = parse_retry_after(response.headers.get("Retry-After"))
                logger.warning(
                    "Overpass %s returned 429 (Retry-After=%s); trying next mirror if available.",
                    endpoint,
                    retry_after,
                )
                break

            if response.status_code in RETRYABLE_STATUS_CODES:
                snippet = (getattr(response, "text", "") or "").strip().replace("\n", " ")[:200]
                logger.warning(
                    "Overpass %s returned HTTP %s: %s",
                    endpoint,
                    response.status_code,
                    snippet or "empty response body",
                )
                if attempt < max_retries:
                    delay = min(1.5, 0.35 * (2 ** attempt) + random.uniform(0.0, 0.2))
                    if time.monotonic() + delay < deadline - 1.0:
                        time.sleep(delay)
                        continue
                break

            if response.status_code >= 400:
                snippet = (getattr(response, "text", "") or "").strip().replace("\n", " ")[:200]
                logger.warning(
                    "Overpass %s returned HTTP %s: %s",
                    endpoint,
                    response.status_code,
                    snippet or "empty response body",
                )
                raise RestrictionProviderError(
                    f"Road restriction provider returned status {response.status_code}."
                )

            try:
                payload = response.json()
            except ValueError as exc:
                last_exc = exc
                snippet = (getattr(response, "text", "") or "").strip().replace("\n", " ")[:150]
                logger.warning(
                    "Overpass %s returned non-JSON (status=%s): %s",
                    endpoint,
                    response.status_code,
                    snippet or "empty",
                )
                break

            if not isinstance(payload, dict) or not isinstance(payload.get("elements"), list):
                last_exc = RestrictionProviderError(
                    "Road restriction provider returned unexpected payload."
                )
                logger.warning("Overpass %s returned unexpected JSON structure.", endpoint)
                break
            return payload

    if last_status == 429:
        cache.set(OVERPASS_RATE_LIMIT_KEY, True, timeout=OVERPASS_COOLDOWN_SECONDS)
        raise RestrictionRateLimitError()
    if isinstance(last_exc, requests.Timeout):
        raise RestrictionTimeoutError() from last_exc
    if isinstance(last_exc, ValueError):
        raise RestrictionProviderError("Road restriction provider returned invalid JSON.") from last_exc
    if last_status is not None and last_status >= 400:
        raise RestrictionProviderError(
            f"Road restriction provider returned status {last_status}."
        )
    raise RestrictionProviderError() from last_exc


def fetch_restrictions_for_routes(routes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Fetch and cache OSM restriction elements covering all candidate routes."""
    all_coords: list[list[float]] = []
    for r in routes:
        coords = (r.get("geometry") or {}).get("coordinates") or []
        all_coords.extend(coords)

    if len(all_coords) < 2:
        return []

    bbox = compute_corridor_bbox(all_coords)
    bbox_hash = hashlib.sha256(str(bbox).encode("utf-8")).hexdigest()[:16]
    cache_key = f"routewise:overpass:bbox:{bbox_hash}"
    cache_ttl = int(getattr(settings, "OVERPASS_CACHE_TTL_SECONDS", 1800))

    cached = cache.get(cache_key)
    if isinstance(cached, list):
        logger.info(
            "overpass_telemetry cache=HIT bbox=%s elements=%d",
            bbox,
            len(cached),
        )
        return cached

    with _single_flight_lock(cache_key):
        cached = cache.get(cache_key)
        if isinstance(cached, list):
            logger.info(
                "overpass_telemetry cache=HIT bbox=%s elements=%d",
                bbox,
                len(cached),
            )
            return cached

        timeout_seconds = float(getattr(settings, "OVERPASS_TIMEOUT_SECONDS", 6.0))
        corridor_points = _sample_polyline_points(routes, max_points=36)
        query = build_overpass_query(bbox, corridor_points=corridor_points)
        payload = _request_overpass(query, timeout_seconds=timeout_seconds)

        retrieved_at = datetime.now(timezone.utc).isoformat()
        seen_ids: set[tuple[str, Any]] = set()
        elements: list[dict[str, Any]] = []
        for elem in payload["elements"]:
            key = (str(elem.get("type") or ""), elem.get("id"))
            if key not in seen_ids:
                seen_ids.add(key)
                if isinstance(elem, dict) and "_retrieved_at" not in elem:
                    elem = {**elem, "_retrieved_at": retrieved_at}
                elements.append(elem)
        cache.set(cache_key, elements, timeout=cache_ttl)
        logger.info(
            "overpass_telemetry cache=MISS bbox=%s elements=%d",
            bbox,
            len(elements),
        )
        return elements
