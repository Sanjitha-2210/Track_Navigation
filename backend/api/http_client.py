"""Shared resilient HTTP client with bounded retries, exponential backoff, jitter, and Retry-After support."""
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
import logging
import random
import time
from typing import Any, Callable

import requests

logger = logging.getLogger("api.http_client")

TRANSIENT_STATUS_CODES = {429, 500, 502, 503, 504}
PERMANENT_CLIENT_ERROR_CODES = {400, 401, 403, 404, 405, 406, 409, 422}


class HttpClientError(Exception):
    """Structured error from resilient_request distinguishing failure modes."""

    def __init__(
        self,
        *,
        kind: str,
        message: str,
        status_code: int | None = None,
        retry_after: float | None = None,
        attempts: int = 1,
    ) -> None:
        super().__init__(message)
        self.kind = kind  # timeout | rate_limited | auth_error | client_error | server_error | connection_error | invalid_json
        self.message = message
        self.status_code = status_code
        self.retry_after = retry_after
        self.attempts = attempts


@dataclass
class RetryConfig:
    connect_timeout: float = 4.0
    read_timeout: float = 10.0
    max_retries: int = 2
    base_delay_seconds: float = 0.4
    max_delay_seconds: float = 4.0
    jitter_seconds: float = 0.25
    total_budget_seconds: float = 18.0


def parse_retry_after(header_value: str | None) -> float | None:
    """Parse HTTP Retry-After header (seconds or HTTP-date) into delay seconds."""
    if not header_value:
        return None
    raw = str(header_value).strip()
    if not raw:
        return None
    try:
        seconds = float(raw)
        return max(0.0, seconds) if seconds >= 0 else None
    except ValueError:
        pass
    try:
        dt = parsedate_to_datetime(raw)
        delta = dt.timestamp() - time.time()
        return max(0.0, delta)
    except (TypeError, ValueError):
        return None


def _compute_backoff(attempt: int, config: RetryConfig, retry_after: float | None = None) -> float:
    if retry_after is not None:
        return min(config.max_delay_seconds, max(0.05, retry_after))
    exp = config.base_delay_seconds * (2 ** attempt)
    jitter = random.uniform(0.0, config.jitter_seconds)
    return min(config.max_delay_seconds, exp + jitter)


def resilient_request(
    method: str,
    url: str,
    *,
    config: RetryConfig | None = None,
    params: dict[str, Any] | None = None,
    data: dict[str, Any] | str | None = None,
    json_body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
    request_fn: Callable[..., requests.Response] | None = None,
) -> tuple[requests.Response, dict[str, Any]]:
    """Execute an HTTP request with bounded retries, backoff+jitter, and budget enforcement.

    Returns (response, telemetry_dict) on HTTP 2xx.
    Raises HttpClientError on permanent errors, exhausted retries, or budget exhaustion.
    """
    cfg = config or RetryConfig()
    caller = request_fn or requests.request
    start = time.monotonic()
    deadline = start + max(1.0, cfg.total_budget_seconds)
    attempts = 0
    last_error: HttpClientError | None = None

    for attempt in range(cfg.max_retries + 1):
        remaining = deadline - time.monotonic()
        if remaining <= 0.2:
            break

        attempts += 1
        conn_timeout = min(cfg.connect_timeout, max(0.5, remaining * 0.5))
        read_timeout = min(cfg.read_timeout, max(0.5, remaining))

        try:
            call_kwargs: dict[str, Any] = {
                "params": params,
                "headers": headers,
                "timeout": (conn_timeout, read_timeout),
            }
            if data is not None:
                call_kwargs["data"] = data
            if json_body is not None:
                call_kwargs["json"] = json_body

            if request_fn is not None:
                response = caller(url, **call_kwargs)
            else:
                response = caller(method=method.upper(), url=url, **call_kwargs)
        except requests.Timeout as exc:
            last_error = HttpClientError(
                kind="timeout",
                message=f"Request to {url} timed out.",
                attempts=attempts,
            )
            logger.warning("http_timeout url=%s attempt=%d/%d", url, attempts, cfg.max_retries + 1)
            if attempt < cfg.max_retries:
                delay = _compute_backoff(attempt, cfg)
                if time.monotonic() + delay < deadline - 0.5:
                    sleep_fn(delay)
                    continue
            raise last_error from exc
        except requests.RequestException as exc:
            last_error = HttpClientError(
                kind="connection_error",
                message=f"Connection error communicating with {url}.",
                attempts=attempts,
            )
            logger.warning(
                "http_connection_error url=%s attempt=%d/%d err=%s",
                url,
                attempts,
                cfg.max_retries + 1,
                type(exc).__name__,
            )
            if attempt < cfg.max_retries:
                delay = _compute_backoff(attempt, cfg)
                if time.monotonic() + delay < deadline - 0.5:
                    sleep_fn(delay)
                    continue
            raise last_error from exc

        status_code = response.status_code

        if 200 <= status_code < 300:
            elapsed_ms = round((time.monotonic() - start) * 1000.0, 1)
            return response, {"attempts": attempts, "elapsed_ms": elapsed_ms, "status_code": status_code}

        if status_code in (401, 403):
            raise HttpClientError(
                kind="auth_error",
                message=f"Authentication failed with upstream provider (HTTP {status_code}).",
                status_code=status_code,
                attempts=attempts,
            )

        if status_code in PERMANENT_CLIENT_ERROR_CODES:
            raise HttpClientError(
                kind="client_error",
                message=f"Upstream provider rejected request (HTTP {status_code}).",
                status_code=status_code,
                attempts=attempts,
            )

        if status_code == 429:
            retry_after = parse_retry_after(response.headers.get("Retry-After"))
            last_error = HttpClientError(
                kind="rate_limited",
                message="Upstream provider rate limit reached.",
                status_code=429,
                retry_after=retry_after,
                attempts=attempts,
            )
            logger.warning(
                "http_rate_limited url=%s attempt=%d retry_after=%s",
                url,
                attempts,
                retry_after,
            )
            if attempt < cfg.max_retries:
                # Respect Retry-After only if it fits comfortably within our request budget
                if retry_after is not None and retry_after > cfg.max_delay_seconds:
                    raise last_error
                delay = _compute_backoff(attempt, cfg, retry_after=retry_after)
                if time.monotonic() + delay < deadline - 0.5:
                    sleep_fn(delay)
                    continue
            raise last_error

        if status_code in TRANSIENT_STATUS_CODES or status_code >= 500:
            last_error = HttpClientError(
                kind="server_error",
                message=f"Upstream provider returned HTTP {status_code}.",
                status_code=status_code,
                attempts=attempts,
            )
            logger.warning(
                "http_transient_error url=%s status=%d attempt=%d/%d",
                url,
                status_code,
                attempts,
                cfg.max_retries + 1,
            )
            if attempt < cfg.max_retries:
                delay = _compute_backoff(attempt, cfg)
                if time.monotonic() + delay < deadline - 0.5:
                    sleep_fn(delay)
                    continue
            raise last_error

        raise HttpClientError(
            kind="client_error",
            message=f"Upstream provider returned unexpected HTTP {status_code}.",
            status_code=status_code,
            attempts=attempts,
        )

    if last_error is not None:
        raise last_error
    raise HttpClientError(
        kind="timeout",
        message=f"Request budget ({cfg.total_budget_seconds}s) exhausted for {url}.",
        attempts=attempts,
    )
