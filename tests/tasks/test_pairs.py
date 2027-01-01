"""Step 4: two faults at once, on real maps."""

import random
from dataclasses import replace

import pytest
from test_real import few_maps  # noqa: F401  (a fixture)

from game import chains
from tasks import real
from tasks.episode import Action
from tasks.faults import faults_in, generate
from tasks.measure import Outcome, report
from tasks.teacher import script

PAIRS = faults_in(4)


def test_pairs_are_two_different_faults():
    assert len(set(PAIRS)) == len(PAIRS) and all(len(set(p.split("+"))) == 2 for p in PAIRS)
    assert not any("no_fault" in p or "water" in p for p in PAIRS)
    assert set(faults_in(3)).isdisjoint(PAIRS)
    assert [generate(s, step=4) for s in range(30)] == [generate(s, step=4) for s in range(30)]


@pytest.mark.parametrize("fault", PAIRS)
def test_each_fault_has_its_own_part(fault):
    for seed in range(5):
        s = generate(seed, fault, 4)
        assert len(set(s.changes.remove)) == len(s.changes.remove)
        drill = s.chain[0].x, s.chain[0].y
        assert not (s.cut.spent and drill in s.changes.remove), "moving the drill would repair both"
        built = [t for p in s.changes.build for t in p.tiles()]
        assert len(set(built)) == len(built) and not set(built) & set(s.changes.keep_free)


def test_a_product_without_the_parts_is_refused():
    with pytest.raises(ValueError, match="no parts"):
        generate(1, "coal_gone+ore_gone", 4, "coal")
    assert generate(1, "inserter_turned+inserter_moved", 4).product in chains.SMELTED


@pytest.mark.parametrize("fault", random.Random(4).sample(PAIRS, 12))
def test_one_repair_is_not_enough_and_the_script_does_both(env, fault):
    """Each of the two, alone on the same chain, already stops the product."""
    s = generate(2000, fault, 4)
    names, found = fault.split("+"), []
    real_together = real._together
    real._together = lambda changes: found.append(changes) or real_together(changes)
    try:
        assert generate(2000, fault, 4) == s
    finally:
        real._together = real_together
    for name, changes in zip(sorted(names, key=lambda n: n not in real.OBSTACLES), found[-1], strict=True):
        if "cliff" in fault and "cliff" not in name:
            continue  # the chain without the cliff cannot be built there
        cut = s.cut if name == "ore_gone" else replace(s.cut, spent=())
        env.start(replace(s, changes=changes, cut=cut, warm_ticks=0 if changes.cold else s.warm_ticks))
        assert not env.step(Action("done"))[3]["success"], name
    observation, finished = env.start(s), False
    while not finished:
        observation, _, finished, info = env.step(script(observation))
    assert info["success"] and info["waste"] == 0


def test_every_pair_gets_its_own_line(capsys):
    report([Outcome("script", PAIRS[0], 1, True, 0.9, 5, 0, {}), Outcome("script", "coal_gone", 1, True, 0.9, 5, 0, {})], ["script"])
    lines = capsys.readouterr().out.splitlines()
    assert [line.split()[0] for line in lines[2:]] == ["coal_gone", PAIRS[0], "all"]
    assert len({line.index("|") for line in lines}) == 1
