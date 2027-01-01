"""Everything the script needs reaches the network, and every answer comes back."""

import copy
import json

import numpy as np
import pytest
from decoding import decode

from game.chains import PRODUCTS
from learn.actions import DONE, Label, same_effect, to_action, to_label
from learn.encoding import CHANNEL, FAR, encode
from learn.recipes import Recipes
from tasks.episode import BUILDINGS, KINDS, MAX_ACTIONS, Action
from tasks.teacher import script

BLANK = {"assignment": {"product": "iron-ore", "chest": [9, 9]}, "ground": ["." * 32] * 32,
         "blocked": ["0" * 32] * 32, "prices": {}, "steps": {"iron-ore": 0}, "fuels": ["coal"], "ores": [], "state": [],
         "ground_items": [], "failed": None, "failed_at": None, "at_start": [], "actions_left": MAX_ACTIONS}


def test_the_script_answers_the_same_from_the_encoding(situations):
    """So two observations with different answers never look the same."""
    assert len(situations) > 150
    for observation, t in situations:
        answer = Action(**t["script"])
        assert script(decode(encode(observation))) == answer
        assert to_action(to_label(answer)) == answer


def test_nothing_is_lost_on_real_maps(real_situations):
    """There the script also looks at other ore, rocks and cliffs."""
    step, situations = real_situations
    assert len(situations) > 100
    for observation, t in situations:
        back = decode(encode(observation))
        assert script(back) == Action(**t["script"])
        assert back["blocked"] == observation["blocked"]
        assert [r.replace("#", ".") for r in observation["ground"]] == back["ground"]
        assert [(o["x"], o["y"], o["amount"]) for o in back["ores"]] == sorted(
            ((o["x"], o["y"], o["amount"]) for o in observation["ores"]), key=lambda o: (o[1], o[0]))
    assert any(len({o["name"] for o in observation["ores"]}) > 1 for observation, _ in situations)


def test_the_encoding_keeps_what_the_script_does_not_use_yet(situations):
    assert any(o["failed_at"] for o, _ in situations)
    # Something that stood there at the start is gone or stands another way.
    assert any({tuple(e) for e in o["at_start"]} - {(e["name"], e["x"], e["y"]) for e in o["state"]} for o, _ in situations)
    for observation, _ in situations:
        back = decode(encode(observation))
        assert back["assignment"]["chest"] == observation["assignment"]["chest"]
        for key in ("failed", "failed_at", "at_start", "actions_left"):
            assert back[key] == observation[key], key
        assert back["blocked"] == observation["blocked"]
        assert back["prices"] == pytest.approx(observation["prices"])
        assert [r.replace("#", ".") for r in observation["ground"]] == back["ground"]
        assert [(o["x"], o["y"], o["amount"]) for o in back["ores"]] == [
            (o["x"], o["y"], o["amount"]) for o in observation["ores"]]
        for e, was in zip(back["state"], observation["state"], strict=True):
            for key in ("name", "x", "y", "w", "h", "direction", "underground", "status", "fuel"):
                assert e.get(key) == was.get(key), key


def test_exam_products_come_through_as_well(exam_situations):
    """The encoding is as it was when the networks were trained; the script still
    gets everything it needs out of it."""
    product, situations = exam_situations
    assert len(situations) > 100
    steps = {"steel-plate": {"steel-plate": 0, "iron-plate": 1, "iron-ore": 2}, "stone-brick": {"stone-brick": 0, "stone": 1}}
    seen = set()
    for observation, t in situations:
        assert observation["assignment"]["product"] == product
        assert observation["steps"] == steps[product]
        back = decode(encode(observation))
        assert script(back) == Action(**t["script"])
        assert sorted(back["steps"].values()) == sorted(observation["steps"].values())
        for e in observation["state"]:
            for item in e["contents"]:
                role = "holds:" + ("product" if item == product else "input" if item in steps[product] else "fuel")
                value = _values(observation, e["x"], e["y"])
                assert value[role] > 0, (e["name"], item)
                if role == "holds:input":
                    assert value["steps:least"] <= steps[product][item] / FAR <= value["steps:most"]
                seen.add(item)
    assert steps[product].keys() <= seen


def test_ground_with_an_unknown_name_is_still_blocked():
    lava = copy.deepcopy(BLANK) | {"ground": ["L" + "." * 31] + ["." * 32] * 31,
                                   "blocked": ["1" + "0" * 31] + ["0" * 32] * 31}
    assert set(encode(lava).index) - set(encode(BLANK).index) == {CHANNEL["blocked"] * 32 * 32}


def test_where_an_action_failed_and_what_stood_there_at_the_start():
    observation = BLANK | {"failed": "occupied", "failed_at": [31, 4],
                           "at_start": [["burner-mining-drill", 3, 4], ["transport-belt", 5, 4]]}
    back = decode(encode(observation))
    assert (back["failed_at"], back["at_start"]) == ([31, 4], observation["at_start"])
    assert decode(encode(BLANK))["failed_at"] is None and decode(encode(BLANK))["at_start"] == []


def _values(observation: dict, x: int, y: int) -> dict[str, float]:
    e = encode(observation)
    return {name: float(v) for i, v in zip(e.index, e.value, strict=True)
            for name, c in CHANNEL.items() if i == (c * 32 + y) * 32 + x}


def test_steel_needs_no_other_input():
    """Two recipes away from the ore: the same numbers, only further."""
    recipes = Recipes({"iron-plate": ["iron-ore"], "steel-plate": ["iron-plate"]}, ["coal"])
    furnace = {"name": "stone-furnace", "x": 4, "y": 4, "w": 2, "h": 2, "direction": 0, "fuel": {"coal": 5},
               "contents": {"coal": 5, "iron-ore": 7, "iron-plate": 3}}
    ore = [{"name": "iron-ore", "x": 1, "y": 1, "amount": 80}]
    seen = {}
    for product in ("iron-plate", "steel-plate"):
        o = BLANK | {"assignment": {"product": product, "chest": [9, 9]}, "steps": recipes.steps(product),
                     "state": [furnace], "ores": ore}
        seen[product] = _values(o, 4, 4) | {"of the ore": _values(o, 1, 1)["ore_steps"]}
    plate, steel = seen["iron-plate"], seen["steel-plate"]
    assert plate["holds:product"] > 0 and "holds:product" not in steel
    assert (plate["steps:least"], plate["steps:most"], plate["of the ore"]) == (1 / FAR, 1 / FAR, 1 / FAR)
    assert (steel["steps:least"], steel["steps:most"], steel["of the ore"]) == (1 / FAR, 2 / FAR, 2 / FAR)
    assert "holds:other" not in steel


def test_the_recipes_come_from_the_game(w):
    recipes = Recipes.read(w)
    for product, ore in PRODUCTS.items():  # without steel
        assert recipes.steps(product) == {product: 0} | ({ore: 1} if ore != product else {})
    assert recipes.steps("stone-brick") == {"stone-brick": 0, "stone": 1}
    assert recipes.steps("steel-plate") == {"steel-plate": 0, "iron-plate": 1, "iron-ore": 2}
    assert recipes.steps("automation-science-pack")["copper-ore"] == 2
    assert {"coal", "wood"} <= set(recipes.fuels) and "iron-ore" not in recipes.fuels


def test_the_fault_cannot_leak():
    """Whatever else is in the observation, the network does not get it."""
    a, b = encode(BLANK), encode(BLANK | {"fault": "belt_gap"})
    assert all(np.array_equal(p, q) for p, q in zip(a, b, strict=True))


def test_another_size_is_refused():
    with pytest.raises(ValueError, match="32x32"):
        encode(BLANK | {"ground": ["." * 64] * 64})


def test_iron_and_copper_look_the_same(situations):
    seen = 0
    for observation, _ in situations:
        if observation["assignment"]["product"].startswith("iron"):
            copper = json.loads(json.dumps(observation).replace("iron", "copper"))
            assert all(np.array_equal(p, q) for p, q in zip(encode(observation), encode(copper), strict=True))
            seen += 1
    assert seen


def every_action():
    for kind in KINDS:
        if kind == "done":
            yield Action("done")
        elif kind != "place":
            yield from (Action(kind, x, y) for x in range(32) for y in range(32))
    for name in BUILDINGS:
        for end in ("entrance", "exit") if name == "underground-belt" else (None,):
            yield from (Action("place", x, y, name, d, end) for x in (0, 7, 31) for y in (0, 9, 31) for d in (0, 2, 4, 6))


def test_every_action_comes_back():
    actions = list(every_action())
    labels = [to_label(a) for a in actions]
    assert [to_action(label) for label in labels] == actions
    assert len(set(labels)) == len(labels)
    assert Label(DONE) in labels


def test_same_effect():
    drill = {"name": "burner-mining-drill", "x": 4, "y": 4, "w": 2, "h": 2}
    o = {"state": [drill]}
    assert same_effect(o, Action("remove", 4, 4), Action("remove", 5, 5))
    assert not same_effect(o, Action("remove", 4, 4), Action("fill", 4, 4))
    assert not same_effect(o, Action("remove", 4, 4), Action("remove", 6, 4))
    assert same_effect(o, Action("place", 1, 1, "wooden-chest", 0), Action("place", 1, 1, "wooden-chest", 2))
    assert not same_effect(o, Action("place", 1, 1, "transport-belt", 0), Action("place", 1, 1, "transport-belt", 2))
