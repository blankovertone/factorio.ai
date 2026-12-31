import pytest

from learn.play import NOISE, Job, Players, play
from learn.recipes import RepairWithRecipes


@pytest.fixture(scope="session")
def situations(_world):
    """Real observations with the answer of the script, also after random
    actions; every fault of step 2 is in there."""
    env, players = RepairWithRecipes(_world), Players()
    jobs = [Job(NOISE, seed, step=2, test=False, keep=True) for seed in range(500, 560)]
    episodes = [play(env, players.get(job), job) for job in jobs]
    return [(o, t) for e in episodes for o, t in zip(e.observations, e.trace, strict=True)]
