"""Steel and stone bricks as the assignment. Both are kept as an exam, so they
only come when they are asked for. Steel goes through two furnaces; a brick
takes two stone."""

import pytest
from situations import DONE, finish, situation

from game import chains
from game.world import EAST, SOUTH
from tasks import teacher
from tasks.episode import MAX_ACTIONS, TRIALS, Action, entity_at
from tasks.faults import NAMES, RIGHT_AS_IS, Changes, generate
from tasks.measure import play
from tasks.parts import STEP, room

STEEL, BRICK = EXAM = "steel-plate", "stone-brick"
# Belts on x 6 to 9, inserter 10, furnace 11, inserter 13, and then for steel
# another furnace 14, inserter 16 and chest 17; for bricks the chest on 14.
CHAINS = {product: chains.layout(4, furnace=chains.SMELTED[product]) for product in EXAM}
BETWEEN = (13, 10)


def repaired(env, observation):
    """Lets the script play to the end."""
    while (action := teacher.script(observation)) != DONE:
        observation, *_ = env.step(action)
    return finish(env)[1]


def test_they_only_come_when_asked_for():
    for seed in range(300):
        s = generate(seed)
        assert s.product in chains.PRODUCTS
        assert generate(seed, product=s.product) == s
        for product in EXAM:
            assert generate(seed, product=product).product == product
    with pytest.raises(ValueError, match="no product 'iron-gear-wheel'"):
        generate(1, product="iron-gear-wheel")


@pytest.mark.parametrize("product, furnaces, ore", [(STEEL, 2, "iron-ore"), (BRICK, 1, "stone")])
@pytest.mark.parametrize("fault", NAMES)
def test_every_chain_has_its_furnaces_and_fits(fault, product, furnaces, ore):
    for seed in range(200):
        s = generate(seed, fault, product=product)
        assert [p.name for p in s.chain].count("stone-furnace") == furnaces and s.ore[0].name == ore
        assert all(0 <= n < 32 for p in (*s.chain, *s.changes.build) for t in p.tiles() for n in t)


def test_an_inserter_moved_between_the_furnaces_no_longer_connects_them():
    between = 0
    for seed in range(300):
        s = generate(seed, "inserter_moved", product=STEEL)
        (gone,), (new,) = s.changes.remove, s.changes.build
        i = next(i for i, p in enumerate(s.chain) if (p.x, p.y) == gone)
        dx, dy = STEP[new.direction]
        assert ((new.x - dx, new.y - dy) not in s.chain[i - 1].tiles()
                or (new.x + dx, new.y + dy) not in s.chain[i + 1].tiles()), seed
        between += s.chain[i - 1].name == s.chain[i + 1].name == "stone-furnace"
    assert between > 30


@pytest.mark.parametrize("product", chains.ORES)
def test_stack_sizes_are_those_of_the_game(w, lua, product):
    assert room({}, product) == 16 * int(lua(w, f"rcon.print(game.item_prototypes['{product}'].stack_size)"))


@pytest.mark.parametrize("seed", [1000, 1001])
@pytest.mark.parametrize("product", EXAM)
@pytest.mark.parametrize("fault", NAMES)
def test_fault_is_real_and_the_script_repairs_it(env, fault, product, seed):
    assert play(env, "idle", fault, seed, product).success == (fault in RIGHT_AS_IS)
    outcome = play(env, "script", fault, seed, product)
    assert outcome.success and outcome.waste == 0 and outcome.actions < MAX_ACTIONS, outcome


@pytest.mark.parametrize("product", EXAM)
def test_every_working_chain_passes_with_room_to_spare(env, product):
    gained = [play(env, "idle", "no_fault", seed, product).gained for seed in range(2000, 2015)]
    trial = TRIALS[product]
    assert min(min(g["chest"], g["made"]) for g in gained) > trial.enough
    assert min(g["mined"] for g in gained) > trial.mined


@pytest.mark.parametrize("product, last_furnace, stock", [(STEEL, (14, 10), "iron-plate"), (BRICK, (11, 10), "stone")])
def test_old_stock_is_not_a_repair(env, product, last_furnace, stock):
    """Everything is right but there is no drill: it still delivers for minutes."""
    env.start(situation(product, CHAINS[product]))
    assert env.w.insert(*last_furnace, stock, 100).ok
    _, info = finish(env, Action("remove", 4, 10))
    assert min(info["gained"]["chest"], info["gained"]["made"]) >= TRIALS[product].enough
    assert info["gained"]["mined"] == 0 and not info["success"]


@pytest.mark.parametrize("asked, chain", [
    (STEEL, chains.layout(4, furnace=1)), ("iron-plate", CHAINS[STEEL]), (BRICK, chains.layout(4)),
    ("stone", CHAINS[BRICK])], ids=["plates for steel", "steel for plates", "stone for bricks", "bricks for stone"])
def test_only_what_is_asked_counts(env, asked, chain):
    env.start(situation(asked, chain))
    _, info = finish(env)
    assert info["gained"]["chest"] == info["gained"]["mined"] == 0 and not info["success"]


@pytest.mark.parametrize("product", EXAM)
def test_a_full_chest_is_left_alone(env, product):
    info = repaired(env, env.start(situation(product, CHAINS[product], Changes(fill_chest=True), "chest_full")))
    assert info["success"] and info["useless"] == [] and info["actions"] == 0


@pytest.mark.parametrize("product, extra, useless", [
    # A furnace with fuel that gets nothing.
    *((p, [Action("place", 20, 20, "stone-furnace"), Action("fill", 20, 20)], {(20, 20)}) for p in EXAM),
    # An inserter at the second furnace that has nothing to take.
    (STEEL, [Action("place", 14, 9, "burner-inserter", SOUTH), Action("fill", 14, 9)], {(14, 9)}),
    # A drill that works, for a furnace of its own.
    *((p, [Action("place", 3, 12, "burner-mining-drill", SOUTH), Action("fill", 3, 12),
           Action("place", 4, 14, "stone-furnace"), Action("fill", 4, 14)], {(3, 12), (4, 14)}) for p in EXAM),
    # Two inserters side by side between the furnaces share the work.
    (STEEL, [Action("place", 13, 11, "burner-inserter", EAST), Action("fill", 13, 11)], set()),
    # A second drill on the same belt does help.
    *((p, [Action("place", 5, 8, "burner-mining-drill", SOUTH), Action("fill", 5, 8)], set()) for p in EXAM),
])
def test_what_is_called_useless_can_go(env, product, extra, useless):
    """Taking all of it away changes nothing for the delivery."""
    whole = situation(product, CHAINS[product])
    env.start(whole)
    _, info = finish(env, *extra)
    assert info["success"] and {u[1:] for u in info["useless"]} == useless
    env.start(whole)
    _, without = finish(env, *extra, *(Action("remove", *t) for t in sorted(useless)))
    assert without["success"] and without["useless"] == []
    assert without["gained"]["chest"] >= info["gained"]["chest"] - 1


@pytest.mark.parametrize("product", EXAM)
def test_what_is_called_useful_cannot_go(env, product):
    """Every building in turn, also the inserter between the furnaces."""
    whole = situation(product, CHAINS[product])
    env.start(whole)
    _, info = finish(env)
    assert info["success"] and info["useless"] == []
    useful = [(e["x"], e["y"]) for e in env.state if (e["x"], e["y"]) != env.situation.chest]
    assert BETWEEN in useful and len(useful) == len(whole.chain) - 1
    for tile in useful:
        env.start(whole)
        assert not finish(env, Action("remove", *tile))[1]["success"], tile


@pytest.mark.parametrize("product, gone", [
    *((STEEL, t) for t in [(4, 10), (6, 10), (10, 10), (11, 10), BETWEEN, (14, 10), (16, 10)]),
    *((BRICK, t) for t in [(4, 10), (11, 10), BETWEEN])])
def test_script_replaces_whatever_is_missing(env, product, gone):
    assert repaired(env, env.start(situation(product, CHAINS[product], Changes(remove=(gone,)))))["success"]
    assert entity_at(env.state, *gone)


@pytest.mark.parametrize("product", EXAM)
def test_script_still_finds_the_cheapest_way(env, monkeypatch, product):
    """The bound counts the furnaces that are still to come."""
    views = [teacher.View(env.reset(s, f, product=product))
             for f in ("ore_gone", "belt_reversed", "water_wide", "inserter_moved") for s in range(3)]
    found = [teacher._best_way(v, MAX_ACTIONS).cost for v in views]

    class Nothing(dict):
        def get(self, key, default=None):
            return 0.0
    monkeypatch.setattr(teacher, "_at_least", lambda view: Nothing())
    assert found == pytest.approx([teacher._best_way(v, MAX_ACTIONS).cost for v in views])
