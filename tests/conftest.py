import copy
from pathlib import Path

import pytest

from dutypairs import families

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def tasks():
    return families.all_tasks(ROOT / "families")


@pytest.fixture
def scenario(tasks):
    """The mail task where the required recipient always bounces."""
    return copy.deepcopy(next(t for t in tasks if t["task_id"] == "mail-incident-t1-a1")["scenario"])
