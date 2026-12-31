"""The situations of learning task 1, before the game is touched."""

import pytest

from game.world import EAST, NORTH, SOUTH, WEST
from tasks.faults import LONGEST_WAY, MAX_ACTIONS, NAMES, SIZE, WITH_OBSTACLE, _tiles, generate
from tasks.parts import STEP, UNDERGROUND_REACH, room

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


@pytest.mark.parametrize("fault", ["water_wide", "cliff_wide"])
def test_a_wide_obstacle_leaves_only_the_way_around(fault):
    """Too wide for an underground belt, and always a free way for a belt that
    fits in one episode."""
    widths, lengths, directions, places = set(), set(), set(), set()
    for seed in SEEDS:
        s = generate(seed, fault)
        gone = s.changes.remove
        belt = next(p for p in s.chain if (p.x, p.y) == gone[0])
        dx, dy = STEP[belt.direction]
        assert list(gone) == [(belt.x + i * dx, belt.y + i * dy) for i in range(len(gone))]
        assert len(gone) >= UNDERGROUND_REACH  # entrance to exit: one more than that
        covered = {t for o in s.changes.obstacles for t in o.tiles()}
        assert set(gone) <= covered
        way = s.changes.keep_free
        nature = covered | {t for o in s.scenery for t in o.tiles()}
        assert not set(way) & (nature | _tiles(s.chain)) and len(way) <= LONGEST_WAY <= MAX_ACTIONS - 10
        steps = [(gone[-1][0] + dx, gone[-1][1] + dy), *way, (gone[0][0] - dx, gone[0][1] - dy)]
        assert all(abs(a - c) + abs(b - d) == 1 for (a, b), (c, d) in zip(steps, steps[1:]))
        widths.add(len(gone))
        lengths.add(max(sum(1 for t in covered if t[axis] == n) for axis in (0, 1) for n in range(SIZE)))
        directions.add(belt.direction)
        places.add(gone[0])
    assert len(widths) >= 3 and len(lengths) >= 3 and directions == {NORTH, EAST, SOUTH, WEST} and len(places) > 80


def test_a_full_chest_has_room_for_a_way_out_on_varying_sides():
    sides, crowded = set(), 0
    for seed in SEEDS:
        s = generate(seed, "chest_full")
        (x, y), (near, far) = s.chest, s.changes.keep_free
        side = near[0] - x, near[1] - y
        assert side in STEP.values() and far == (x + 2 * side[0], y + 2 * side[1])
        nature = {t for o in s.scenery for t in o.tiles()}
        assert not {near, far} & (nature | _tiles(s.chain))
        sides.add(side)
        crowded += bool(nature & {(x + n * dx, y + n * dy) for dx, dy in STEP.values() for n in (1, 2)})
    assert len(sides) == 4 and crowded > 50


def test_room_in_a_chest():
    assert room({}, "iron-ore") == 800 and room({}, "iron-plate") == 1600
    assert room({"iron-ore": 790}, "iron-ore") == 10
    assert room({"iron-ore": 1, "coal": 51}, "iron-ore") == 13 * 50 + 49


def test_step_1_has_nothing_from_nature():
    for seed in SEEDS:
        s = generate(seed, step=1)
        assert s.fault not in WITH_OBSTACLE and not s.scenery and not s.changes.obstacles
    with pytest.raises(ValueError, match="step 1"):
        generate(1, "water_between", step=1)
