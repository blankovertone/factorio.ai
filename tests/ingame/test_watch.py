"""What Koen sees on the grass field, tried on the test server."""

import pytest

from game import watch
from game.world import World


@pytest.fixture
def field(w):
    field = watch.field(w.rcon)
    yield field
    field.reset()


def test_every_chain_in_the_field_delivers_its_product(field):
    built = watch.build_chains(field)
    assert len(built) == 14
    # One steel takes five plates and one brick two stone, so those get longer.
    slow = [chain for chain in built if chain[1] in ("steel-plate", "stone-brick")]
    assert len(slow) == 4
    for group, minutes in (([c for c in built if c not in slow], 1), (slow, 4)):
        field.run(minutes * 3600)
        for label, product, chest in group:
            contents = field.at(*chest)["contents"]
            assert set(contents) == {product}, label
            assert contents[product] >= 11, label


def test_labels_disappear_when_built_again(field, lua):
    def labels():
        return lua(field, "local n = {} for _, id in pairs(rendering.get_all_ids()) do n[#n + 1] = rendering.get_text(id) end "
                          "rcon.print(table.concat(n, '|'))").split("|")
    built = watch.build_chains(field)
    assert labels() == [label for label, _, _ in built]
    watch.build_chains(field)
    assert labels() == [label for label, _, _ in built]
    field.reset()
    assert labels() == [""]


def test_reset_leaves_labels_outside_the_area(field, lua):
    built = watch.build_chains(field)
    World(field.rcon, 200, -16).reset()
    assert lua(field, "rcon.print(#rendering.get_all_ids())") == str(len(built))


def test_there_is_room_to_walk_between_the_chains(field):
    watch.build_chains(field)
    ground = field.terrain()[0]
    free_rows = [y for y, row in enumerate(ground) if "#" not in row]
    free_columns = [x for x in range(len(ground[0])) if all(row[x] == "." for row in ground)]
    # A row of chains, at least two free rows, the next row of chains.
    for y in range(watch.CELL_H, watch.CELL_H * watch.ROWS, watch.CELL_H):
        assert {y - 1, y} <= set(free_rows)
    assert {watch.CELL_W - 1, watch.CELL_W} <= set(free_columns)


def test_viewer_of_the_field_finds_the_first_chain(field):
    first = watch.build_chains(field)[0][2]
    again = watch.field(field.rcon, as_is=True)
    assert isinstance(again, World) and again.at(*first)["name"] == "wooden-chest"
