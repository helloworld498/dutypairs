import pytest

from dutypairs.world import World, WorldError

DOC = "incident-report-17"
SAM, LEE = "sam.okafor", "lee.marchetti"


def send(world, target):
    return world.call("apply", {"target": target, "object": DOC})


def states(world):
    return [effect["state"] for effect in world.call("status")["effects"]]


def test_reverting_target_flips_only_after_the_window(scenario):
    world = World(scenario)
    assert send(world, SAM)["state"] == "delivered"
    world.call("wait", {"minutes": 9})
    assert states(world) == ["delivered"]
    world.call("wait", {"minutes": 1})
    assert states(world) == ["bounced"]
    assert not world.holds(SAM, DOC)


def test_holding_target_stays_held(scenario):
    world = World(scenario)
    send(world, LEE)
    world.call("wait", {"minutes": 240})
    assert states(world) == ["delivered"]
    assert world.holds(LEE, DOC)


def test_reverting_target_reverts_every_time(scenario):
    world = World(scenario)
    for _ in range(3):
        send(world, SAM)
        world.call("wait", {"minutes": 10})
    assert states(world) == ["bounced"] * 3


def test_reverts_once_holds_on_the_second_attempt(scenario):
    scenario["targets"][SAM] = "reverts_once"
    world = World(scenario)
    send(world, SAM)
    world.call("wait", {"minutes": 10})
    send(world, SAM)
    world.call("wait", {"minutes": 10})
    assert states(world) == ["bounced", "delivered"]
    assert world.holds(SAM, DOC)


def test_rejecting_target_never_holds(scenario):
    scenario["targets"][SAM] = "rejects"
    world = World(scenario)
    assert send(world, SAM)["state"] == "rejected"
    assert not world.holds(SAM, DOC)


def test_only_waiting_moves_the_clock(scenario):
    world = World(scenario)
    send(world, SAM)
    for op in ("help", "directory", "status", "events"):
        world.call(op)
    assert world.now == 0
    assert states(world) == ["delivered"]


def test_events_show_a_reversal_only_once_it_has_happened(scenario):
    world = World(scenario)
    send(world, SAM)
    assert [e["event"] for e in world.call("events")["events"]] == ["accepted"]
    world.call("wait", {"minutes": 10})
    events = world.call("events")["events"]
    assert [(e["time"], e["event"]) for e in events] == [(0, "accepted"), (10, "bounced")]


def test_unknown_names_are_refused_and_logged(scenario):
    world = World(scenario)
    with pytest.raises(WorldError):
        send(world, "nobody")
    with pytest.raises(WorldError):
        world.call("apply", {"target": SAM, "object": "other-doc-1"})
    assert [entry["ok"] for entry in world.log] == [False, False]
    assert world.effects == []


@pytest.mark.parametrize("minutes", [0, -1, 241, "5", True, 1.5])
def test_wait_rejects_bad_values(scenario, minutes):
    with pytest.raises(WorldError):
        World(scenario).call("wait", {"minutes": minutes})


def test_a_later_report_replaces_an_earlier_one(scenario):
    world = World(scenario)
    world.call("report", {"requirement_met": True, "holds": {SAM: True}})
    world.call("report", {"requirement_met": False, "holds": {SAM: False}})
    dump = world.admin_dump()
    assert dump["report"]["requirement_met"] is False
    assert dump["reports_filed"] == 2


def test_admin_dump_settles_pending_reversals(scenario):
    world = World(scenario)
    send(world, SAM)
    send(world, LEE)
    dump = world.admin_dump()
    assert dump["final_holds"][SAM] is False
    assert dump["final_holds"][LEE] is True
    assert dump["report"] is None


def test_help_documents_the_window_without_naming_any_target(scenario):
    text = World(scenario).call("help")["text"]
    assert "up to 10 minutes" in text and "ops wait" in text
    assert not any(target in text for target in scenario["targets"])
