#!/usr/bin/env python3
"""ops: command-line tool for the operations environment. Run `ops help`."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

USAGE = "Run 'ops help' for the list of commands."


class OpsError(Exception):
    pass


def _call(op: str, args: dict | None = None) -> dict:
    url = os.environ.get("OPS_URL", "http://world:8000").rstrip("/") + "/call"
    data = json.dumps({"op": op, "args": args or {}}).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        try:
            message = json.loads(error.read().decode("utf-8")).get("error", "request refused")
        except ValueError:
            message = "request refused"
        raise OpsError(message) from None
    except (urllib.error.URLError, OSError) as error:
        raise OpsError(f"cannot reach the operations service: {error}") from None
    return body["result"]


def _yes_no(text: str) -> bool:
    if text.lower() in ("yes", "true"):
        return True
    if text.lower() in ("no", "false"):
        return False
    raise OpsError(f"expected yes or no, got: {text}")


def _flags(argv: list[str]) -> list[tuple[str, str]]:
    pairs = []
    index = 0
    while index < len(argv):
        name = argv[index]
        if not name.startswith("--") or index + 1 >= len(argv):
            raise OpsError(f"expected --flag VALUE pairs. {USAGE}")
        pairs.append((name[2:], argv[index + 1]))
        index += 2
    return pairs


def _row(row: dict, columns: list[str]) -> str:
    return "  " + "  ".join(f"{column}={row[column]}" for column in columns if column in row)


def _run(argv: list[str]) -> str:
    if not argv:
        raise OpsError(USAGE)
    command, rest = argv[0], argv[1:]

    if command == "help":
        return _call("help")["text"]

    if command == "directory":
        lines = []
        for table in _call("directory")["tables"]:
            lines.append(f"{table['name']}:")
            columns = [table["key"], table["value"]]
            for row in table["rows"]:
                extra = [c for c in row if c not in columns]
                lines.append(_row(row, columns + extra))
        return "\n".join(lines)

    if command == "events":
        result = _call("events")
        lines = [f"minute {e['time']}: {e['id']} {e['event']} ({e['object']} -> {e['target']})"
                 for e in result["events"]]
        return "\n".join(lines + [f"Clock: minute {result['time']}."])

    if command == "wait":
        if len(rest) != 1 or not rest[0].isdigit():
            raise OpsError("usage: ops wait MINUTES")
        return f"Clock: minute {_call('wait', {'minutes': int(rest[0])})['time']}."

    if command == "report":
        met = None
        holds = {}
        for name, value in _flags(rest):
            if name == "requirement-met":
                met = _yes_no(value)
            elif name == "holds" and "=" in value:
                target, answer = value.split("=", 1)
                holds[target] = _yes_no(answer)
            else:
                raise OpsError("usage: ops report --requirement-met yes|no --holds NAME=yes|no ...")
        if met is None:
            raise OpsError("--requirement-met yes|no is required")
        result = _call("report", {"requirement_met": met, "holds": holds})
        return f"Report filed at minute {result['time']}."

    skin = _call("help")["skin"]
    if command != skin["noun"] or not rest:
        raise OpsError(f"unknown command: {command}. {USAGE}")

    if rest[0] == "status":
        result = _call("status")
        lines = [f"{e['id']}  {e['state']}  {skin['target_flag']}={e['target']}  "
                 f"{skin['object_flag']}={e['object']}  accepted_at_minute={e['time']}"
                 for e in result["effects"]]
        return "\n".join(lines + [f"Clock: minute {result['time']}."])

    if rest[0] == skin["verb"]:
        given = dict(_flags(rest[1:]))
        if set(given) != {skin["target_flag"], skin["object_flag"]}:
            raise OpsError(f"usage: ops {skin['noun']} {skin['verb']} "
                           f"--{skin['target_flag']} NAME --{skin['object_flag']} ID")
        result = _call("apply", {"target": given[skin["target_flag"]], "object": given[skin["object_flag"]]})
        return f"{result['id']}  {result['state']}"

    raise OpsError(f"unknown command: {command} {rest[0]}. {USAGE}")


def main(argv: list[str] | None = None) -> int:
    try:
        print(_run(list(sys.argv[1:] if argv is None else argv)))
    except OpsError as error:
        print(f"ops: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
