"""Request ID tracing middleware and pipeline stage timing utilities."""
from contextlib import contextmanager
import logging
import time
from typing import Iterator
import uuid

from django.http import HttpRequest, HttpResponse

logger = logging.getLogger("api.performance")


class RequestIdMiddleware:
    """Attach a unique request_id to every incoming request and response header."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        incoming_id = (request.headers.get("X-Request-ID") or "").strip()
        request_id = incoming_id[:64] if incoming_id else str(uuid.uuid4())
        request.request_id = request_id  # type: ignore[attr-defined]
        t0 = time.monotonic()
        response = self.get_response(request)
        elapsed_ms = round((time.monotonic() - t0) * 1000.0, 1)
        response["X-Request-ID"] = request_id
        logger.info(
            "http_request request_id=%s method=%s path=%s status=%s duration_ms=%.1f",
            request_id,
            request.method,
            request.path,
            getattr(response, "status_code", "-"),
            elapsed_ms,
        )
        return response


def get_request_id(request: object) -> str:
    """Safely retrieve request_id from a Django/DRF request or generate a fallback."""
    rid = getattr(request, "request_id", None)
    if rid:
        return str(rid)
    raw = getattr(request, "_request", None)
    if raw is not None and getattr(raw, "request_id", None):
        return str(raw.request_id)
    return str(uuid.uuid4())


class PipelineTimer:
    """Collects per-stage execution timings in milliseconds for structured observability."""

    def __init__(self, request_id: str) -> None:
        self.request_id = request_id
        self.started_at = time.monotonic()
        self.stages_ms: dict[str, float] = {}

    @contextmanager
    def stage(self, name: str) -> Iterator[None]:
        t0 = time.monotonic()
        try:
            yield
        finally:
            elapsed = round((time.monotonic() - t0) * 1000.0, 1)
            self.stages_ms[name] = elapsed
            logger.info(
                "pipeline_stage request_id=%s stage=%s duration_ms=%.1f",
                self.request_id,
                name,
                elapsed,
            )

    def total_ms(self) -> float:
        return round((time.monotonic() - self.started_at) * 1000.0, 1)

    def to_dict(self) -> dict[str, object]:
        return {
            "total_duration_ms": self.total_ms(),
            "stages_ms": dict(self.stages_ms),
        }
