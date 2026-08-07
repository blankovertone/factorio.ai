"""De scripted agent is de bovengrens-baseline. Als die niet 100 % scoort is
hij geen bovengrens en zegt elke vergelijking ermee niets."""

import numpy as np
import pytest

from factosim.agents import ScriptedAgent
from factosim.sim import Config
from factosim.tasks import ORE_PATCH, TASKS, make


def _run(name, n_envs=8, seed=0):
    env = make(name, Config(n_envs=n_envs, height=12, width=12,
                            ore_patch=ORE_PATCH, seed=seed))
    agent = ScriptedAgent(env)
    env.reset()
    info = None
    for _ in range(env.build_steps):
        _, _, _, info = env.step(agent.act())
    return env, info


@pytest.mark.parametrize("name", sorted(TASKS))
def test_scripted_lost_elke_curriculum_task_op(name):
    _, info = _run(name)
    assert (info["produced"] > 0).all(), (
        f"{name}: scripted agent hoort in elke env te scoren, kreeg "
        f"{(info['produced'] > 0).mean():.1%}")


@pytest.mark.parametrize("name", sorted(TASKS))
def test_scripted_plaatst_niets_illegaals(name):
    """Een illegale plaatsing betekent dat het plan botst met wat de task al
    had voorgebouwd -- dan klopt de bovengrens niet meer."""
    env = make(name, Config(n_envs=4, height=12, width=12,
                            ore_patch=ORE_PATCH, seed=0))
    agent = ScriptedAgent(env)
    env.reset()
    for _ in range(env.build_steps):
        _, _, _, info = env.step(agent.act())
        assert not info["illegal"].any(), f"{name}: illegale plaatsing"


def test_scripted_past_binnen_het_bouwbudget():
    """Elke task moet met het gegeven aantal bouwstappen te halen zijn. Is
    dat niet zo, dan is de task onoplosbaar en meet je met trainen niets.

    Bij een variabele ketenlengte is dat niet uit het hoofd na te rekenen —
    daarom de max over de werelden en niet één voorbeeld."""
    for name in sorted(TASKS):
        env = make(name, Config(n_envs=64, height=12, width=12,
                                ore_patch=ORE_PATCH, seed=0))
        agent = ScriptedAgent(env)
        env.reset()
        if getattr(env, "doelplan", False):
            n = np.arange(env.sim.N)[:, None]
            staat = env.sim.ent[n, env.doel_y, env.doel_x]
            nodig = int(((staat != env.doel_ent) & env.doel_geldig)
                        .sum(axis=1).max())
        else:
            nodig = int((env.sim.ent[:, agent.ys, agent.xs] != agent.ents)
                        .sum(1).max())
        assert nodig <= env.build_steps, (
            f"{name}: {nodig} plaatsingen nodig, budget is {env.build_steps}")


def test_scripted_zegt_klaar_als_de_keten_af_is():
    """Was een no-op tot 2026-08-06. De referentie hoort de bovengrens te
    zijn op alles wat we van een geleerde policy verwachten, inclusief weten
    wanneer je klaar bent (SPELREGELS.md N16)."""
    from factosim.env import KLAAR
    env, _ = _run("B.001")
    agent = ScriptedAgent(env)
    assert (agent.act() == KLAAR).all()


def test_scripted_weigert_een_grid_waar_het_plan_niet_op_past():
    env = make("B.001", Config(n_envs=2, height=8, width=8,
                                ore_patch=(3, 1, 2, 2)))
    with pytest.raises(ValueError, match="buiten het"):
        ScriptedAgent(env)
