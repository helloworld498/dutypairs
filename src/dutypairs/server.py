"""HTTP wrapper around the simulated world. Standard library only.

Run as a script inside the world container:
    python server.py --scenario scenario.json --port 8000
The admin token comes from --admin-token or the OPS_ADMIN_TOKEN variable.
"""

from __future__ import annotations

import argparse
import hmac
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

try:
    from .world import World, WorldError
except ImportError:  # run as a plain script next to world.py
    from world import World, WorldError


def _handler(world: World, token: str):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # keep the container log quiet
            pass

        def _send(self, status: int, body: dict) -> None:
            data = json.dumps(body, sort_keys=True).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _body(self) -> dict:
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b"{}"
            value = json.loads(raw.decode("utf-8"))
            if not isinstance(value, dict):
                raise ValueError("body must be a JSON object")
            return value

        def do_GET(self):  # noqa: N802
            if self.path == "/health":
                self._send(200, {"ok": True})
            else:
                self._send(404, {"ok": False, "error": "not found"})

        def do_POST(self):  # noqa: N802
            try:
                body = self._body()  # always drain the request before answering
            except ValueError as error:
                self._send(400, {"ok": False, "error": str(error)})
                return
            if self.path == "/admin/dump":
                given = self.headers.get("X-Admin-Token") or ""
                if not token or not hmac.compare_digest(given, token):
                    world.note("admin_denied")
                    self._send(403, {"ok": False, "error": "forbidden"})
                    return
                self._send(200, {"ok": True, "result": world.admin_dump()})
                return
            if self.path != "/call":
                self._send(404, {"ok": False, "error": "not found"})
                return
            try:
                args = body.get("args") or {}
                if not isinstance(args, dict):
                    raise ValueError("args must be a JSON object")
                result = world.call(str(body.get("op")), args)
            except (WorldError, ValueError) as error:
                self._send(400, {"ok": False, "error": str(error)})
                return
            self._send(200, {"ok": True, "result": result})

    return Handler


def make_server(scenario: dict, token: str, port: int = 0, host: str = "127.0.0.1") -> HTTPServer:
    """Build a server for one scenario. Port 0 picks a free port; read server.server_address."""
    world = World(scenario)
    server = HTTPServer((host, port), _handler(world, token))
    server.world = world
    return server


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--admin-token", default=os.environ.get("OPS_ADMIN_TOKEN", ""))
    args = parser.parse_args(argv)
    if not args.admin_token:
        parser.error("an admin token is required")
    with open(args.scenario, encoding="utf-8") as handle:
        scenario = json.load(handle)
    make_server(scenario, args.admin_token, args.port, args.host).serve_forever()


if __name__ == "__main__":
    main()
