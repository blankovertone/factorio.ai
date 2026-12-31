"""What somebody who watches gets to see."""

from game.world import World
from tasks import show


def test_show_repairs_beside_the_chains_of_watch(w, lua):
    w.label("stays", 3, 3)
    w.place("wooden-chest", 5, 5)
    field = World(w.rcon, show.X0, show.Y0, as_is=True)
    frame = World(w.rcon, show.X0 - show.FRAME, show.Y0 - show.FRAME, show.FRAME_W, show.FRAME_H, as_is=True)
    try:
        assert show.show_one(field, frame, "tree_in_way", 1, pause=0.05)
        assert w.at(5, 5)
        texts = lua(w, "for _, id in pairs(rendering.get_all_ids()) do rcon.print(rendering.get_text(id)) end")
        assert "stays" in texts and "a tree is in the way" in texts and "repaired" in texts
    finally:
        frame.reset()


def test_show_can_ask_for_steel(w, lua):
    field = World(w.rcon, show.X0, show.Y0, as_is=True)
    frame = World(w.rcon, show.X0 - show.FRAME, show.Y0 - show.FRAME, show.FRAME_W, show.FRAME_H, as_is=True)
    try:
        assert show.show_one(field, frame, "coal_gone", 1, pause=0.05, product="steel-plate")
        texts = lua(w, "for _, id in pairs(rendering.get_all_ids()) do rcon.print(rendering.get_text(id)) end")
        assert "Asked: steel-plate" in texts and "steel-plate in the last 120 seconds" in texts
    finally:
        frame.reset()
