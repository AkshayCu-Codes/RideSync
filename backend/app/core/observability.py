import re
import time
from contextvars import ContextVar
from uuid import uuid4

from prometheus_client import Counter, Gauge, Histogram
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

request_id_context: ContextVar[str | None] = ContextVar("request_id", default=None)

HTTP_REQUESTS = Counter(
    "ridesync_http_requests_total",
    "Total HTTP requests handled by RideSync.",
    ("method", "path", "status"),
)
HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "ridesync_http_request_duration_seconds",
    "HTTP request duration in seconds.",
    ("method", "path", "status"),
)
HTTP_REQUESTS_IN_PROGRESS = Gauge(
    "ridesync_http_requests_in_progress",
    "HTTP requests currently being processed by RideSync.",
    ("method",),
)

REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9-]{1,128}$")


def get_request_id() -> str | None:
    """Return the request identifier associated with the current execution context."""
    return request_id_context.get()


class ObservabilityMiddleware(BaseHTTPMiddleware):
    """Add correlation IDs and low-cardinality HTTP metrics to requests."""

    async def dispatch(self, request: Request, call_next: object) -> Response:
        request_id = request.headers.get("X-Request-ID")
        if request_id is None or not REQUEST_ID_PATTERN.fullmatch(request_id):
            request_id = str(uuid4())

        request_id_token = request_id_context.set(request_id)
        observe_request = request.url.path != "/metrics"
        started_at = time.perf_counter()

        if observe_request:
            HTTP_REQUESTS_IN_PROGRESS.labels(method=request.method).inc()

        try:
            response = await call_next(request)  # type: ignore[operator]
        except Exception:
            if observe_request:
                self._observe(request, status_code=500, started_at=started_at)
            raise
        else:
            response.headers["X-Request-ID"] = request_id
            if observe_request:
                self._observe(request, status_code=response.status_code, started_at=started_at)
            return response
        finally:
            if observe_request:
                HTTP_REQUESTS_IN_PROGRESS.labels(method=request.method).dec()
            request_id_context.reset(request_id_token)

    @staticmethod
    def _observe(request: Request, status_code: int, started_at: float) -> None:
        route = request.scope.get("route")
        path = getattr(route, "path", "unmatched")
        labels = {"method": request.method, "path": path, "status": str(status_code)}
        HTTP_REQUESTS.labels(**labels).inc()
        HTTP_REQUEST_DURATION_SECONDS.labels(**labels).observe(time.perf_counter() - started_at)
