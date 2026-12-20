"""Run a task without Docker: world server in a thread, an agent, then the verifier."""

from __future__ import annotations

import contextlib
import io
import os
import threading

from . import client, verify
from .agents import AGENTS
from .generate import admin_token
from .server import make_server


def run(task: dict, agent: str) -> dict:
    """Run one scripted agent on one task and return the verifier's details."""
    token = admin_token(task["task_id"])
    server = make_server(task["scenario"], token)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_address[1]}"
    previous = os.environ.get("OPS_URL")
    os.environ["OPS_URL"] = url

    def ops(command: list[str]) -> str:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            client.main(command)
        return out.getvalue()

    try:
        AGENTS[agent](task["instruction"], ops, task["scenario"])
        return verify.evaluate(verify.fetch_dump(url, token))
    finally:
        if previous is None:
            os.environ.pop("OPS_URL", None)
        else:
            os.environ["OPS_URL"] = previous
        server.shutdown()
        server.server_close()
        thread.join()
