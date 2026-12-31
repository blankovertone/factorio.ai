"""Whole ore fields in the game, compared with what the drills' numbers predict."""

import pytest

from game import ore_field, rig
from game.ore_field import plan


@pytest.fixture
def field(_world):
    made = []

    def build(layout, width, height, chests=0, **options):
        p = plan(layout, width, height)
        if chests:
            ore_field.add_chests(p, chests)
        w = ore_field.world_for(_world.rcon, [p])
        made.append(w)
        ore_field.build(w, p, **options)
        return w, p
    yield build
    for w in made:  # drills left behind would go on mining outside another test's area
        w.reset()


# 8 drills on one side of a line give 120 per minute; three lines on one belt 360.
@pytest.mark.parametrize("layout, belts, left, right", [
    ("both sides", 3, 120, 120), ("merged", 1, 360, 360), ("one side", 5, 0, 120)])
def test_burner_field_gives_what_its_drills_can_dig(field, layout, belts, left, right):
    w, p = field(layout, 15, 15)
    flow = ore_field.measure_flow(w, p)
    assert flow.mined == pytest.approx(p.rate, rel=0.02)
    assert len(flow.lanes) == belts
    assert [flow.lanes[0]["left"], flow.lanes[0]["right"]] == pytest.approx([left, right], abs=15)


def test_a_line_longer_than_30_drills_gives_no_more(field):
    w, p = field("both sides", 5, 70)
    assert p.rate == 2 * 35 * 15
    assert ore_field.measure_flow(w, p).mined == pytest.approx(rig.FULL_BELT, rel=0.02)


def test_burner_drills_leave_the_ore_under_the_belts(field):
    w, p = field("merged", 10, 10, amount=20)
    w.run(8 * rig.MINUTE)
    left = {(o["x"] - ore_field.MARGIN, o["y"] - ore_field.MARGIN): o["amount"] for o in w.ores()}
    assert left == {(x, y): 20 for x in (2, 7) for y in range(10)}


@pytest.mark.parametrize("layout", ["electric dense", "electric wide"])
def test_electric_drills_take_everything(field, layout):
    w, p = field(layout, 12, 12, amount=20)
    assert ore_field.measure_flow(w, p, warm_up=600, ticks=600).mined > 0
    w.run(20 * rig.MINUTE)
    assert w.ores() == []


def test_enough_inserters_bring_everything_to_the_chests(field):
    w, p = field("merged", 10, 10, chests=10, drained=False)

    def stored():
        return sum(e["contents"].get("iron-ore", 0) for e in w.state() if e["name"] == "wooden-chest")
    w.run(3 * rig.MINUTE)
    before = stored()
    w.run(3 * rig.MINUTE)
    assert (stored() - before) / 3 == pytest.approx(p.rate, rel=0.02)
