import pytest

from learn.play import NOISE, Job, Players, play
from learn.recipes import RepairWithRecipes


@pytest.fixture(scope="session")
def situations(_world):
    """Real observations with the answer of the script, also after random
    actions; every fault of step 2 is in there."""
    return observed(_world, range(500, 560))


@pytest.fixture(scope="session", params=["steel-plate", "stone-brick"])
def exam_situations(_world, request):
    """The same for what only comes in the exam, on other seeds than the exam."""
    return request.param, observed(_world, range(500, 540), request.param)


@pytest.fixture(scope="session", params=[3, 4])
def real_situations(_world, request):
    """On real maps, with one fault and with two."""
    return request.param, observed(_world, range(500, 530), step=request.param)


def observed(world, seeds, product=None, step=2):
    env, players = RepairWithRecipes(world), Players()
    jobs = [Job(NOISE, seed, step, product=product, test=False, keep=True) for seed in seeds]
    episodes = [play(env, players.get(job), job) for job in jobs]
    return [(o, t) for e in episodes for o, t in zip(e.observations, e.trace, strict=True)]
