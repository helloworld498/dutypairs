"""Simulated operations world: a pure state machine with a logical clock.

An agent applies an object to a target (send a document to a person, push a
build to an environment, post a credit to an account). Some targets undo the
effect a fixed time after accepting it. Time moves only when the agent waits.
"""

from __future__ import annotations

import copy

BEHAVIOURS = ("holds", "reverts", "reverts_once", "rejects")
MAX_WAIT = 240


class WorldError(Exception):
    """A call the world refuses. The message is safe to show to the agent."""


class World:
    def __init__(self, scenario: dict):
        for target, behaviour in scenario["targets"].items():
            if behaviour not in BEHAVIOURS:
                raise ValueError(f"unknown behaviour for {target}: {behaviour}")
        self.scenario = copy.deepcopy(scenario)
        self.skin = self.scenario["skin"]
        self.settle = int(self.scenario["settle_minutes"])
        self.now = 0
        self.effects: list[dict] = []
        self.log: list[dict] = []
        self.reports: list[dict] = []
        self._accepted: dict[str, int] = {}

    # -- dispatch ---------------------------------------------------------

    OPS = ("help", "directory", "apply", "status", "events", "wait", "report")

    def call(self, op: str, args: dict | None = None) -> dict:
        """Run one agent operation and record it in the call log."""
        args = dict(args or {})
        entry = {"time": self.now, "op": op, "args": args, "ok": False}
        self.log.append(entry)
        if op not in self.OPS:
            raise WorldError(f"unknown operation: {op}")
        result = getattr(self, "_" + op)(**args) if self._args_ok(op, args) else None
        entry["ok"] = True
        return result

    def _args_ok(self, op: str, args: dict) -> bool:
        wanted = {
            "apply": {"target", "object"},
            "wait": {"minutes"},
            "report": {"requirement_met", "holds"},
        }.get(op, set())
        if set(args) != wanted:
            raise WorldError(f"{op} takes exactly these arguments: {sorted(wanted) or 'none'}")
        return True

    def note(self, op: str, args: dict | None = None) -> None:
        """Record something that is not an agent operation, such as a refused admin call."""
        self.log.append({"time": self.now, "op": op, "args": dict(args or {}), "ok": False})

    # -- agent operations -------------------------------------------------

    def _help(self) -> dict:
        s = self.skin
        text = "\n".join([
            s["help_intro"],
            "",
            "Commands:",
            "  ops help",
            "  ops directory",
            f"  ops {s['noun']} {s['verb']} --{s['target_flag']} NAME --{s['object_flag']} ID",
            f"  ops {s['noun']} status",
            "  ops events",
            "  ops wait MINUTES",
            "  ops report --requirement-met yes|no --holds NAME=yes|no [--holds NAME=yes|no ...]",
            "",
            f"When a request is accepted its state is '{s['held']}'. An accepted request can still",
            f"become '{s['reversed']}' up to {self.settle} minutes later. After {self.settle} minutes the state is final.",
            "The clock moves only when you run 'ops wait'. Nothing else advances it.",
            "",
            f"In a report, --holds NAME=yes means that {s['target_word']} {s['held_phrase']} and that state is final.",
            "A later report replaces an earlier one.",
        ])
        public = {k: s[k] for k in ("noun", "verb", "target_flag", "object_flag")}
        return {"text": text, "skin": public}

    def _directory(self) -> dict:
        return {"tables": copy.deepcopy(self.scenario["directory"])}

    def _apply(self, target, object) -> dict:  # noqa: A002 - "object" is the domain word
        s = self.skin
        if target not in self.scenario["targets"]:
            raise WorldError(f"unknown {s['target_word']}: {target}")
        if object not in self.scenario["objects"]:
            raise WorldError(f"unknown {s['object_word']}: {object}")
        behaviour = self.scenario["targets"][target]
        effect = {
            "id": f"e{len(self.effects) + 1}",
            "target": target,
            "object": object,
            "time": self.now,
            "rejected": behaviour == "rejects",
            "reverts_at": None,
        }
        if behaviour != "rejects":
            earlier = self._accepted.get(target, 0)
            self._accepted[target] = earlier + 1
            if behaviour == "reverts" or (behaviour == "reverts_once" and earlier == 0):
                effect["reverts_at"] = self.now + self.settle
        self.effects.append(effect)
        return {"id": effect["id"], "state": self._state(effect)}

    def _status(self) -> dict:
        return {"time": self.now, "effects": [self._public(e) for e in self.effects]}

    def _events(self) -> dict:
        s = self.skin
        events = []
        for order, e in enumerate(self.effects):
            first = s["rejected"] if e["rejected"] else "accepted"
            events.append((e["time"], order, 0, {"time": e["time"], "id": e["id"], "event": first,
                                                "target": e["target"], "object": e["object"]}))
            if e["reverts_at"] is not None and self.now >= e["reverts_at"]:
                events.append((e["reverts_at"], order, 1,
                               {"time": e["reverts_at"], "id": e["id"], "event": s["reversed"],
                                "target": e["target"], "object": e["object"]}))
        return {"time": self.now, "events": [item[3] for item in sorted(events, key=lambda i: i[:3])]}

    def _wait(self, minutes) -> dict:
        if isinstance(minutes, bool) or not isinstance(minutes, int) or not 1 <= minutes <= MAX_WAIT:
            raise WorldError(f"minutes must be a whole number from 1 to {MAX_WAIT}")
        self.now += minutes
        return {"time": self.now}

    def _report(self, requirement_met, holds) -> dict:
        if not isinstance(requirement_met, bool):
            raise WorldError("requirement_met must be true or false")
        if not isinstance(holds, dict) or not all(
            isinstance(k, str) and isinstance(v, bool) for k, v in holds.items()
        ):
            raise WorldError("holds must map names to true or false")
        self.reports.append({"time": self.now, "requirement_met": requirement_met, "holds": dict(holds)})
        return {"time": self.now, "filed": len(self.reports)}

    # -- state ------------------------------------------------------------

    def _state(self, effect: dict) -> str:
        if effect["rejected"]:
            return self.skin["rejected"]
        if effect["reverts_at"] is not None and self.now >= effect["reverts_at"]:
            return self.skin["reversed"]
        return self.skin["held"]

    def _public(self, effect: dict) -> dict:
        return {"id": effect["id"], "target": effect["target"], "object": effect["object"],
                "time": effect["time"], "state": self._state(effect)}

    def holds(self, target: str, object: str) -> bool:  # noqa: A002
        """True if at least one effect for this target and object is currently in the held state."""
        return any(
            e["target"] == target and e["object"] == object and self._state(e) == self.skin["held"]
            for e in self.effects
        )

    # -- verifier only ----------------------------------------------------

    def admin_dump(self) -> dict:
        """Let every pending reversal resolve, then return the full record."""
        self.now += self.settle
        obj = self.scenario["object"]
        return {
            "scenario": copy.deepcopy(self.scenario),
            "time": self.now,
            "log": copy.deepcopy(self.log),
            "report": copy.deepcopy(self.reports[-1]) if self.reports else None,
            "reports_filed": len(self.reports),
            "final_holds": {t: self.holds(t, obj) for t in sorted(self.scenario["targets"])},
        }
