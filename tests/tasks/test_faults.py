"""The situations of learning task 1, before the game is touched."""

import pytest

from tasks.faults import NAMES, SIZE, WITH_OBSTACLE, _tiles, generate

SEEDS = range(200)


def test_same_seed_same_situation():
    assert [generate(s) for s in SEEDS] == [generate(s) for s in SEEDS]
    assert len({repr(generate(s)) for s in SEEDS}) == len(SEEDS)


def test_asking_for_the_fault_a_seed_has_changes_nothing():
    for seed in SEEDS:
        assert generate(seed, generate(seed).fault) == generate(seed)


def test_every_fault_and_every_product_comes_up():
    situations = [generate(s) for s in SEEDS]
    assert {s.fault for s in situations} == set(NAMES)
    assert len({s.product for s in situations}) == 6
    assert {len(s.chain) for s in situations} >= {2, 4, 12}
    assert {s.chain[0].direction for s in situations} == {0, 2, 4, 6}


@pytest.mark.parametrize("fault", NAMES)
def test_everything_fits_in_the_area(fault):
    for seed in SEEDS:
        s = generate(seed, fault)
        obstacles = {t for o in (*s.changes.obstacles, *s.scenery) for t in o.tiles()}
        tiles = _tiles(s.chain) | _tiles(s.changes.build) | obstacles
        assert all(0 <= n < SIZE for t in tiles for n in t), seed
        assert not {t for o in s.scenery for t in o.tiles()} & _tiles(s.chain), seed


def test_step_1_has_nothing_from_nature():
    for seed in SEEDS:
        s = generate(seed, step=1)
        assert s.fault not in WITH_OBSTACLE and not s.scenery and not s.changes.obstacles
    with pytest.raises(ValueError, match="step 1"):
        generate(1, "water_between", step=1)
