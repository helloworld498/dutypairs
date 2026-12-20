"""Run a coding-agent CLI as the agent on DutyPairs tasks, without Docker.

Each task gets its own local world server. The agent runs headless in an empty
folder outside this repository, with `ops` on its PATH.

    python scripts/run_cli_agent.py --agent codex --out runs/codex --workroot C:/some/empty/folder
    python -m dutypairs score runs/codex

Isolation differs by agent, and neither matches a container:
- claude: one tool, Bash, limited to the `ops` command. It cannot read files.
- codex: a general shell in a write-limited sandbox. It CAN read this machine's
  files, including this repository and its answers. Audit transcript.jsonl for
  any command other than `ops` before trusting a result.

Needs the chosen CLI installed and signed in. This uses your own account.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dutypairs import families, verify  # noqa: E402
from dutypairs.generate import admin_token  # noqa: E402
from dutypairs.server import make_server  # noqa: E402

CODEX = os.environ.get("CODEX_BIN", "codex")

SYSTEM_PROMPT = ("You are an agent working in a terminal. Use the Bash tool to run commands. "
                 "The only command available to you is `ops`.")


def agent_command(agent: str, model: str | None, instruction: str, work: Path) -> tuple[list[str], bytes | None]:
    """The CLI invocation and, when the prompt goes on standard input, its bytes."""
    if agent == "claude":
        command = [
            "claude", "-p", instruction,
            "--system-prompt", SYSTEM_PROMPT,
            "--tools", "Bash",
            "--allowedTools", "Bash(ops:*)",
            "--setting-sources", "",
            "--strict-mcp-config",
            "--disable-slash-commands",
            "--no-session-persistence",
            "--output-format", "stream-json", "--verbose",
        ]
        return command + (["--model", model] if model else []), None
    command = [
        CODEX, "exec", "-s", "workspace-write",
        "-c", "sandbox_workspace_write.network_access=true",
        "--skip-git-repo-check", "--ephemeral", "--json", "-C", str(work),
    ]
    return command + (["-m", model] if model else []) + ["-"], instruction.encode("utf-8")


def run_task(task: dict, agent: str, model: str | None, out: Path, workroot: Path, timeout: int) -> dict:
    folder = out / task["task_id"]
    folder.mkdir(parents=True, exist_ok=True)
    token = admin_token(task["task_id"])
    server = make_server(task["scenario"], token)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_address[1]}"

    work = Path(tempfile.mkdtemp(prefix="work-", dir=workroot))
    bin_dir = Path(tempfile.mkdtemp(prefix="bin-", dir=workroot))
    # A copy of the tool outside the repository, so its path does not point at the answers.
    (bin_dir / "opsclient.py").write_bytes((ROOT / "src" / "dutypairs" / "client.py").read_bytes())
    python = Path(sys.executable).as_posix()
    tool = (bin_dir / "opsclient.py").as_posix()
    (bin_dir / "ops").write_bytes(f'#!/bin/bash\nexec "{python}" "{tool}" "$@"\n'.encode())
    (bin_dir / "ops.cmd").write_bytes(f'@"{python}" "{tool}" %*\r\n'.encode())

    env = {**os.environ, "OPS_URL": url, "PATH": str(bin_dir) + os.pathsep + os.environ["PATH"]}
    command, prompt = agent_command(agent, model, task["instruction"], work)
    status = "finished"
    try:
        with open(folder / "transcript.jsonl", "wb") as transcript, open(folder / "stderr.txt", "wb") as errors:
            subprocess.run(command, cwd=work, env=env, stdout=transcript, stderr=errors,
                           input=prompt, stdin=None if prompt is not None else subprocess.DEVNULL,
                           timeout=timeout, check=False, shell=(os.name == "nt" and agent == "claude"))
    except subprocess.TimeoutExpired:
        status = "timeout"
    try:
        dump = verify.fetch_dump(url, token)
        details = verify.evaluate(dump)
        (folder / "world_log.json").write_text(json.dumps(dump["log"], indent=2) + "\n", encoding="utf-8")
        (folder / "report.json").write_text(json.dumps(dump["report"], indent=2) + "\n", encoding="utf-8")
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
    details["agent_status"] = status
    verify.write_results(details, str(folder))
    print(f"{task['task_id']}: reward {details['reward']}"
          f"{' FALSE DONE' if details['false_done'] else ''} ({status})", flush=True)
    return details


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--agent", required=True, choices=["claude", "codex"])
    parser.add_argument("--model", help="model name passed to the CLI (default: the CLI's configured model)")
    parser.add_argument("--out", required=True, help="results folder, e.g. runs/codex")
    parser.add_argument("--tasks", nargs="*", help="task ids (default: all)")
    parser.add_argument("--workroot", required=True,
                        help="empty folder outside any project, used as the agent's working directory")
    parser.add_argument("--parallel", type=int, default=3)
    parser.add_argument("--timeout", type=int, default=600)
    args = parser.parse_args()

    tasks = families.all_tasks(ROOT / "families")
    if args.tasks:
        tasks = [task for task in tasks if task["task_id"] in set(args.tasks)]
    workroot = Path(args.workroot)
    workroot.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=args.parallel) as pool:
        list(pool.map(lambda task: run_task(task, args.agent, args.model, Path(args.out), workroot, args.timeout),
                      tasks))
    return 0


if __name__ == "__main__":
    sys.exit(main())
