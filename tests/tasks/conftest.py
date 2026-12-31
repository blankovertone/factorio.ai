import pytest

from tasks.episode import Repair


@pytest.fixture
def env(w):
    return Repair(w)
