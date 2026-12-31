"""What Koen sees of the ore field and the balancers, tried on the test server."""

import pytest

from game import rig, showcase, watch
from game.balancers import DESIGNS
from game.showcase import BALANCERS, FIELDS, PARTS
from game.world import World
from tasks import show


@pytest.fixture(scope="module")
def built(_world):
    results = showcase.build(_world.rcon, let_pass=lambda w, ticks: w.run(ticks))
    w = showcase.whole(_world.rcon)
    yield w, results
    w.reset()


def labels(w, lua):
    return lua(w, "for _, id in pairs(rendering.get_all_ids()) do rcon.print(rendering.get_text(id)) end")


def test_it_stands_apart_from_everything_else_on_the_watch_server():
    assert showcase.X0 > watch.COLUMNS * watch.CELL_W + 8
    assert showcase.X0 > show.X0 - show.FRAME + show.FRAME_W
    taken = set()
    for (x, y), part in zip(showcase.places(), PARTS):
        w, h = part.size
        tiles = {(i, j) for i in range(x, x + w) for j in range(y, y + h)}
        assert not taken & tiles
        taken |= tiles


def test_measured_results_are_those_of_the_proposal(built):
    _, results = built
    assert results[:len(FIELDS)] == pytest.approx([2700, 2250], rel=0.02)
    for b, r in zip(BALANCERS, results[len(FIELDS):]):
        expected = 0.75 if b.name == "2 to 3 loop" else 1
        assert r.throughput == pytest.approx(expected, abs=0.03), b.title
        if not b.blocked and b.name != "3 to 1 simple":
            assert min(r.even_inputs, r.even_outputs) > 0.97, b.title


def test_every_part_has_its_labels(built, lua):
    w, _ = built
    text = labels(w, lua)
    for part in PARTS:
        assert part.title in text
    assert text.count("Measured") == text.count("Free:") == len(PARTS)


def test_there_is_fuel_for_four_hours_and_refuelling_fills_it_again(built):
    """Really running those four hours also works (tested once, 2026-12-31), but
    takes minutes, and far longer on a server with many maps open."""
    w, _ = built
    first = World(w.rcon, w.x0, w.y0, *FIELDS[0].size, as_is=True)
    w.run(10 * rig.MINUTE)
    drills = [e for e in w.state() if e["name"] == "burner-mining-drill"]
    burn = 150_000  # joules per second, the most a drill uses
    assert all(e["fuel"] == {"nuclear-fuel": 1} and e["burning"]["joules"] + 1.21e9 > 4 * 3600 * burn for e in drills)
    before = sum(o["amount"] for o in first.ores())
    w.run(rig.MINUTE)
    assert before - sum(o["amount"] for o in first.ores()) == pytest.approx(2700, rel=0.02)
    burners = [e for e in w.state() if "fuel" in e]
    assert rig.refuel(w) == len(burners) > 400
    assert all(e["fuel"] == {"nuclear-fuel": 1} and e["burning"]["joules"] > 1.2e9 for e in w.state() if "fuel" in e)


def test_all_designs_that_are_shown_exist():
    assert {b.name for b in BALANCERS} <= set(DESIGNS)


def test_remove_leaves_nothing_and_touches_nothing_else(built, w, lua):
    """The last one here: it takes away what the others look at."""
    w.place("wooden-chest", 5, 5)
    w.label("stays", 3, 3)
    assert built[0].state()
    showcase.remove(w.rcon)
    World(w.rcon)  # freezes time again, for the tests after this one
    assert built[0].state() == []
    assert w.at(5, 5) and labels(w, lua) == "stays"
