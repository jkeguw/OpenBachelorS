import json
import logging
import os
from collections import deque
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import perf_counter_ns


REQUESTS_ENDPOINT = "/obc/diagnostics/requests"
REQUESTS_FILE = Path("diagnostics/recent-requests.json")
SKIPPED_PATHS = {REQUESTS_ENDPOINT, "/obc/health", "/obc/assist/state", "/admin/api/assist"}
MAX_REQUESTS = 100
logger = logging.getLogger(__name__)


class RequestDiagnostics:
    def __init__(self, path):
        self.path = path
        self.requests = deque(maxlen=MAX_REQUESTS)
        try:
            snapshot = json.loads(path.read_text(encoding="utf-8"))
            entries = snapshot.get("requests") if isinstance(snapshot, dict) else None
            if not isinstance(entries, list):
                raise ValueError("Invalid recent request snapshot")
            self.requests.extend(entries)
        except FileNotFoundError:
            self.save_snapshot()
        except (OSError, ValueError) as error:
            logger.warning("Could not load recent requests: %s", error)

    def snapshot(self):
        return {"requests": list(self.requests)}

    def record(self, method, path, status, duration_ms, error_code=None):
        record = {
            "timestamp": datetime.now(UTC).isoformat(timespec="milliseconds"),
            "method": method,
            "path": path,
            "status": status,
            "durationMs": duration_ms,
        }
        if error_code is not None:
            record["errorCode"] = error_code
        self.requests.append(record)
        self.save_snapshot()

    def save_snapshot(self):
        temporary = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=self.path.parent, delete=False
            ) as f:
                temporary = Path(f.name)
                json.dump(self.snapshot(), f, ensure_ascii=False, separators=(",", ":"))
            os.replace(temporary, self.path)
            temporary = None
        except OSError as error:
            logger.warning("Could not save recent requests: %s", error)
        finally:
            if temporary is not None:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError as error:
                    logger.warning("Could not remove temporary request snapshot: %s", error)


class RequestDiagnosticsMiddleware:
    def __init__(self, app, diagnostics):
        self.app = app
        self.diagnostics = diagnostics

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] in SKIPPED_PATHS:
            await self.app(scope, receive, send)
            return

        started = perf_counter_ns()
        # Starlette's outer error handler responds if the route raises before sending.
        status = 500

        async def capture_status(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, capture_status)
        finally:
            route = scope.get("route")
            path = getattr(route, "path", None)
            if path is None:
                raw_path = scope.get("raw_path")
                path = raw_path.decode("ascii", errors="replace") if raw_path else scope["path"]
            duration_ms = (perf_counter_ns() - started) // 1_000_000
            error_code = scope.get("state", {}).get("diagnostic_error_code")
            self.diagnostics.record(scope["method"], path, status, duration_ms, error_code)


def add_request_diagnostics(app, config):
    if "request_diagnostics" not in config or config["request_diagnostics"] is not True:
        return

    diagnostics = RequestDiagnostics(REQUESTS_FILE)
    app.add_middleware(RequestDiagnosticsMiddleware, diagnostics=diagnostics)

    @app.get(REQUESTS_ENDPOINT, include_in_schema=False)
    async def recent_requests():
        return diagnostics.snapshot()
