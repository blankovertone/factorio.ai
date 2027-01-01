"""The library of real maps, without a game."""

import pytest

from tasks import lands
from tasks.lands import Land


def found(ores):
    free = ["." * 4] * 4
    return {"ground": free, "ore": free, "blocked": ["0" * 4] * 4, "water": free, "ores": ores, "things": []}


def test_oil_on_the_edge_sticks_in_but_has_its_middle_outside():
    land = Land(1, found([["crude-oil", 4.5, 1.5, 900], ["crude-oil", 1.5, 4.5, 900], ["iron-ore", 3.5, 3.5, 70]]))
    assert land.amount[3, 3] == land.amount.sum() == 70
    assert len(land.near("ores", 0, 0, 4)) == 3  # it still lies in the strip around a field


@pytest.mark.parametrize("kind", lands.MAPS)
def test_every_collected_map_loads(kind):
    numbers = [n for n in lands.MAPS[kind][1] if lands._file(n).exists()]
    if not numbers:
        pytest.skip("no library here; see python -m tasks.lands")
    for n in numbers:
        assert lands.load.__wrapped__(n).amount.sum() > 0
