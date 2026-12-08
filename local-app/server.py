#!/usr/bin/env python3
"""
Local HTTP server for the AG Grid test harness.

Two jobs:

1. Serve the static harness (``public/``) so Selenium and Cypress have an
   offline, deterministic target.

2. Expose a small JSON data API under ``/api/`` so JMeter has something
   meaningful to measure. The API does real work per request -- filtering,
   sorting and slicing a 1000-row dataset -- which is what makes a response
   time figure interesting rather than a measurement of static file I/O.

Deliberately dependency-free: Python 3's standard library only, so nothing
needs installing and nothing consumes disk.

    python3 local-app/server.py --port 8000

Endpoints
    GET /                     -> harness page
    GET /api/health           -> {"status": "ok"}
    GET /api/rows             -> paged/sorted/filtered rows
                                 query: page, size, sortBy, sortDir, q,
                                        country, minBalance, maxBalance
    GET /api/summary          -> aggregate statistics over the dataset
"""

import argparse
import json
import pathlib
import threading
from http.server import HTTPServer, SimpleHTTPRequestHandler
from socketserver import ThreadingMixIn
from urllib.parse import parse_qs, urlparse

PUBLIC_DIR = pathlib.Path(__file__).parent / "public"
DATASET_PATH = PUBLIC_DIR / "data" / "employees.json"

_dataset_lock = threading.Lock()
_dataset: list[dict] | None = None


def dataset() -> list[dict]:
    """Loads the dataset once and keeps it in memory for the process lifetime."""
    global _dataset
    with _dataset_lock:
        if _dataset is None:
            if not DATASET_PATH.is_file():
                raise FileNotFoundError(
                    f"{DATASET_PATH} is missing. Run: python3 local-app/generate-dataset.py"
                )
            _dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
        return _dataset


def _first(params: dict, key: str, default: str = "") -> str:
    return params.get(key, [default])[0]


def _as_int(raw: str, default: int, low: int, high: int) -> int:
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return default
    return max(low, min(high, value))


class HarnessHandler(SimpleHTTPRequestHandler):
    """Serves ``public/`` plus the ``/api/`` endpoints."""

    server_version = "AgGridHarness/1.0"

    # HTTP/1.1 keeps the connection open between requests. The base class
    # defaults to HTTP/1.0, which closes the socket after every response; under
    # JMeter load that turned into constant connect/teardown churn and the
    # client saw java.net.SocketException on a third of its requests. Every
    # response this handler sends carries a Content-Length, which is what
    # HTTP/1.1 keep-alive requires.
    protocol_version = "HTTP/1.1"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(PUBLIC_DIR), **kwargs)

    # --------------------------------------------------------------- routing

    def do_GET(self):  # noqa: N802 - name fixed by the base class
        route = urlparse(self.path).path
        if route.startswith("/api/"):
            self._handle_api(route)
            return
        super().do_GET()

    def _handle_api(self, route: str):
        params = parse_qs(urlparse(self.path).query)
        try:
            if route == "/api/health":
                self._send_json({"status": "ok", "rows": len(dataset())})
            elif route == "/api/rows":
                self._send_json(self._rows(params))
            elif route == "/api/summary":
                self._send_json(self._summary())
            else:
                self._send_json({"error": "unknown endpoint", "path": route}, status=404)
        except Exception as error:  # surfaced to the client, never swallowed
            self._send_json({"error": type(error).__name__, "detail": str(error)}, status=500)

    # -------------------------------------------------------------- handlers

    def _rows(self, params: dict) -> dict:
        rows = dataset()

        # --- filtering -----------------------------------------------------
        text = _first(params, "q").strip().lower()
        if text:
            rows = [
                r for r in rows
                if text in r["name"].lower()
                or text in r["country"].lower()
                or text in r["language"].lower()
                or text in r["game"].lower()
            ]

        country = _first(params, "country").strip().lower()
        if country:
            rows = [r for r in rows if r["country"].lower() == country]

        min_balance = _first(params, "minBalance")
        if min_balance:
            threshold = _as_int(min_balance, 0, 0, 10_000_000)
            rows = [r for r in rows if r["bankBalance"] >= threshold]

        max_balance = _first(params, "maxBalance")
        if max_balance:
            ceiling = _as_int(max_balance, 10_000_000, 0, 10_000_000)
            rows = [r for r in rows if r["bankBalance"] <= ceiling]

        # --- sorting -------------------------------------------------------
        sort_by = _first(params, "sortBy")
        if sort_by in {"id", "name", "language", "country", "game", "bankBalance", "score"}:
            descending = _first(params, "sortDir", "asc").lower() == "desc"
            rows = sorted(rows, key=lambda r: r[sort_by], reverse=descending)

        # --- paging --------------------------------------------------------
        total = len(rows)
        size = _as_int(_first(params, "size", "100"), 100, 1, 1000)
        page = _as_int(_first(params, "page", "1"), 1, 1, 10_000)
        start = (page - 1) * size

        return {
            "page": page,
            "size": size,
            "total": total,
            "totalPages": (total + size - 1) // size if total else 0,
            "rows": rows[start:start + size],
        }

    def _summary(self) -> dict:
        rows = dataset()
        balances = sorted(r["bankBalance"] for r in rows)
        return {
            "rowCount": len(rows),
            "countries": sorted({r["country"] for r in rows}),
            "languages": sorted({r["language"] for r in rows}),
            "games": sorted({r["game"] for r in rows}),
            "bankBalance": {
                "min": balances[0],
                "max": balances[-1],
                "mean": round(sum(balances) / len(balances), 2),
                "median": balances[len(balances) // 2],
            },
            "activeCount": sum(1 for r in rows if r["active"]),
        }

    # ----------------------------------------------------------------- utils

    def _send_json(self, payload: dict, status: int = 200):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        # Quiet by default: a JMeter run at even modest load would otherwise
        # flood the console and the logging itself would distort the timings.
        if self.server.verbose:  # type: ignore[attr-defined]
            super().log_message(fmt, *args)


class ThreadingHarnessServer(ThreadingMixIn, HTTPServer):
    """One thread per request, so concurrent JMeter threads are not serialised."""

    daemon_threads = True
    allow_reuse_address = True

    # The standard library default is 5. That backlog overflowed as soon as
    # twenty JMeter threads connected at once, and the kernel refused the
    # excess connections -- which looked like an application failure in the
    # results but was purely a socket-accept queue that was too short.
    request_queue_size = 128

    def __init__(self, *args, verbose: bool = False, **kwargs):
        self.verbose = verbose
        super().__init__(*args, **kwargs)


def main() -> None:
    parser = argparse.ArgumentParser(description="AG Grid local test harness server")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--verbose", action="store_true", help="log every request")
    args = parser.parse_args()

    dataset()  # fail fast if the dataset is missing

    server = ThreadingHarnessServer((args.host, args.port), HarnessHandler, verbose=args.verbose)
    print(f"AG Grid harness serving {PUBLIC_DIR} at http://{args.host}:{args.port}/")
    print(f"  dataset rows : {len(dataset())}")
    print(f"  api          : /api/health  /api/rows  /api/summary")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
