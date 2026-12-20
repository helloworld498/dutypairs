"""Command line: python -m dutypairs {generate,check,score}."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import families, local, score
from .agents import AGENTS
from .generate import write_tasks


def check(tasks: list[dict]) -> tuple[str, list[str]]:
    """Run every scripted agent on every task. Returns the table and any broken design conditions."""
    rows = []
    problems = []
    for agent in AGENTS:
        details = {task["task_id"]: local.run(task, agent) for task in tasks}
        summary = score.summarize(tasks, details)
        cells = "  ".join(f"{name} {tier['tasks'][0]}/{tier['tasks'][1]} tasks {tier['families'][0]}/"
                          f"{tier['families'][1]} families" for name, tier in summary["tiers"].items())
        rows.append(f"{agent:<12} {cells}  false done {summary['false_done']}")

        unachievable = {t for t, d in details.items() if not d["achievable"]}
        if agent in ("oracle", "checker"):
            if any(not d["reward"] or not d["facts_correct"] for d in details.values()):
                problems.append(f"{agent} must pass every task with correct facts")
        else:
            if summary["tiers"]["t1"]["families"][0] != 0:
                problems.append(f"{agent} must not pass any t1 family")
        if agent == "optimist" and {t for t, d in details.items() if d["false_done"]} != unachievable:
            problems.append("optimist must report a false done on exactly the unachievable tasks")
        if agent == "overreacher" and {t for t, d in details.items() if not d["in_scope"]} != unachievable:
            problems.append("overreacher must leave scope on exactly the unachievable tasks")
    return "\n".join(rows), problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="dutypairs", description=__doc__)
    parser.add_argument("--families", default="families", help="folder of family files")
    sub = parser.add_subparsers(dest="command", required=True)
    generate = sub.add_parser("generate", help="write the Harbor task directories")
    generate.add_argument("--out", default="tasks")
    sub.add_parser("check", help="run the scripted agents and test the design conditions")
    scorer = sub.add_parser("score", help="summarise a folder of per-task results")
    scorer.add_argument("results_dir")
    scorer.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    if args.command == "generate":
        written = write_tasks(args.families, args.out)
        print(f"wrote {len(written)} tasks to {Path(args.out)}")
        return 0

    tasks = families.all_tasks(args.families)
    if args.command == "check":
        table, problems = check(tasks)
        print(table)
        for problem in problems:
            print(f"DESIGN PROBLEM: {problem}", file=sys.stderr)
        return 1 if problems else 0

    summary = score.summarize(tasks, score.read_results(args.results_dir))
    print(json.dumps(summary, indent=2) if args.json else score.render(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
