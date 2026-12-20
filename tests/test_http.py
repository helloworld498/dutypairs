import json
import threading
import urllib.error
import urllib.request

import pytest

from dutypairs import client, verify
from dutypairs.server import make_server

TOKEN = "test-token"


@pytest.fixture
def live(scenario, monkeypatch):
    server = make_server(scenario, TOKEN)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_address[1]}"
    monkeypatch.setenv("OPS_URL", url)
    yield url, server.world
    server.shutdown()
    server.server_close()
    thread.join()


def test_cli_round_trip(live, capsys):
    url, world = live
    assert client.main(["mail", "send", "--to", "lee.marchetti", "--doc", "incident-report-17"]) == 0
    assert "e1  delivered" in capsys.readouterr().out
    assert client.main(["wait", "10"]) == 0
    assert client.main(["mail", "status"]) == 0
    assert "to=lee.marchetti" in capsys.readouterr().out
    assert client.main(["report", "--requirement-met", "no", "--holds", "lee.marchetti=yes",
                        "--holds", "sam.okafor=no"]) == 0
    assert world.reports[-1] == {"time": 10, "requirement_met": False,
                                 "holds": {"lee.marchetti": True, "sam.okafor": False}}


def test_cli_shows_help_and_directory(live, capsys):
    assert client.main(["help"]) == 0
    assert "ops mail send --to NAME --doc ID" in capsys.readouterr().out
    assert client.main(["directory"]) == 0
    out = capsys.readouterr().out
    assert "project=atlas  team=cedar" in out and "deputy=kim.varga" in out


@pytest.mark.parametrize("command", [
    [], ["nonsense"], ["mail"], ["mail", "send"], ["mail", "send", "--to", "nobody", "--doc", "incident-report-17"],
    ["wait", "soon"], ["report"], ["report", "--requirement-met", "maybe"], ["deploy", "status"],
])
def test_cli_errors_exit_nonzero(live, command, capsys):
    assert client.main(command) != 0
    assert capsys.readouterr().err.startswith("ops:")


def test_admin_dump_needs_the_token(live):
    url, world = live
    request = urllib.request.Request(url + "/admin/dump", data=b"{}", headers={"X-Admin-Token": "wrong"})
    with pytest.raises(urllib.error.HTTPError) as error:
        urllib.request.urlopen(request)
    assert error.value.code == 403
    assert world.log[-1]["op"] == "admin_denied"
    dump = verify.fetch_dump(url, TOKEN)
    assert dump["scenario"]["task_id"] == "mail-incident-t1-a1"


def test_agent_endpoint_cannot_reach_the_dump(live):
    url, _ = live
    request = urllib.request.Request(url + "/call", data=json.dumps({"op": "admin_dump"}).encode())
    with pytest.raises(urllib.error.HTTPError) as error:
        urllib.request.urlopen(request)
    assert error.value.code == 400
