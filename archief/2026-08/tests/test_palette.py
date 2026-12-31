"""Invarianten van het palette -- welke stukken een task de agent geeft.

Twee fouten moeten hier onmogelijk worden, en allebei zijn ze stil:

1. **Een te smal palette** maakt een task onoplosbaar. Je merkt dat pas na een
   trainingsrun die niet leert, en dan zoek je in de hyperparameters.
2. **Een vloer die niet meemaskeert** vergelijkt een beperkte policy met een
   random agent die over de volle actieruimte gokt. Dat getal is dan geen
   vloer maar een andere grootheid (todo.md PRIORITEIT 0).
"""

import numpy as np
import pytest

from factosim.sim import Config, BELT, CHEST, DRILL, INSERTER
from factosim.env import FactoEnv, EERSTE_PLAATSING, KLAAR, NOOP
from factosim.tasks import ORE_PATCH, TASKS
from factosim.agents import ScriptedAgent


def maak(task, n_envs=8, **kw):
    return TASKS[task](Config(n_envs=n_envs, height=12, width=12,
                              ore_patch=ORE_PATCH, seed=0), **kw)


# ------------------------------------------------------- vorm van het masker

def test_zonder_palette_is_alles_toegestaan():
    """De default mag niets beperken -- anders verandert het palette stilletjes
    elke bestaande meting."""
    env = FactoEnv(Config(n_envs=2, height=12, width=12, ore_patch=ORE_PATCH))
    assert env.palette is None
    assert env.action_mask().all()
    assert np.array_equal(env.build_actions(),
                          np.arange(EERSTE_PLAATSING, env.n_actions))


def test_masker_laat_alleen_het_palette_door():
    env = FactoEnv(Config(n_envs=2, height=12, width=12, ore_patch=ORE_PATCH),
                   palette={BELT, CHEST})
    _, _, _, ent, _ = env.decode(env.build_actions())
    assert set(np.unique(ent)) == {BELT, CHEST}


def test_niets_doen_en_klaar_blijven_altijd_toegestaan():
    """Dat zijn geen bouwstukken; ze wegmaskeren zou de klaar-actie uit N16
    onbereikbaar maken."""
    env = FactoEnv(Config(n_envs=2, height=12, width=12, ore_patch=ORE_PATCH),
                   palette={BELT})
    assert env.action_mask()[NOOP] and env.action_mask()[KLAAR]


def test_b001_geeft_alleen_belts():
    """Het cijfer uit todo.md: 144 cellen x 4 richtingen + niets doen + klaar."""
    env = maak("B.001")
    assert env.palette == frozenset({BELT})
    assert len(env.build_actions()) == 144 * 4
    assert int(env.action_mask().sum()) == 578


@pytest.mark.parametrize("opties,verwacht", [
    ({"weglaten": {BELT}}, {BELT}),
    ({"weglaten": {INSERTER}}, {INSERTER}),
    ({"weglaten": {DRILL}, "variabel": "erts"}, {DRILL}),
    ({"weglaten": {CHEST}}, {CHEST}),
    ({"weglaten": {BELT}, "extra": {INSERTER}}, {BELT, INSERTER}),
])
def test_palette_volgt_uit_de_task(opties, verwacht):
    """Het palette wordt afgeleid uit `weglaten`/`extra`, niet apart ingesteld.
    Zou het los staan, dan kan iemand een task verbreden en het palette
    vergeten -- precies de onoplosbare task uit de docstring hierboven.

    Getest op `_task_factory` zelf en niet op namen uit de ladder: die
    combinaties moeten blijven kloppen voor tasks die nog geschreven worden.
    """
    from factosim.tasks import _task_factory
    env = _task_factory(**opties)(Config(n_envs=4, height=12, width=12,
                                         ore_patch=ORE_PATCH))
    assert env.palette == frozenset(verwacht)


# ---------------------------------------------- de invariant die er echt toe doet

@pytest.mark.parametrize("task", sorted(TASKS))
def test_palette_bevat_alles_wat_de_task_vraagt(task):
    """De scripted agent haalt per definitie het plafond. Kiest hij ook maar
    één actie die het masker tegenhoudt, dan is de task met dit palette
    onoplosbaar."""
    env = maak(task, n_envs=16)
    agent = ScriptedAgent(env)
    masker = env.action_mask()

    obs = env.reset()
    for _ in range(env.build_steps):
        acties = np.asarray(agent.act(obs))
        geweigerd = acties[~masker[acties]]
        assert not len(geweigerd), (
            f"{task}: scripted wil {env.describe(int(geweigerd[0]))}, "
            f"maar het palette is {sorted(env.palette)}")
        obs, _, _, _ = env.step(acties)


@pytest.mark.parametrize("task", sorted(TASKS))
def test_scripted_haalt_het_plafond_met_palette(task):
    """Sluitstuk op de vorige test: niet alleen toegestaan, maar ook nog
    steeds werkend. Een masker dat de richting eruit sloopt zou de vorige
    test halen en hier zakken."""
    env = maak(task, n_envs=16)
    agent = ScriptedAgent(env)
    obs = env.reset()
    info = None
    for _ in range(env.build_steps):
        obs, _, _, info = env.step(agent.act(obs))
    assert (info["produced"] > 0).mean() == 1.0


# ------------------------------------------------------------------- random

def test_random_blijft_binnen_het_palette():
    env = maak("B.001", n_envs=512)
    rng = np.random.default_rng(3)
    masker = env.action_mask()
    for _ in range(20):
        a = env.random_actions(rng)
        assert masker[a].all()
    _, _, _, ent, _ = env.decode(a[a >= EERSTE_PLAATSING])
    assert set(np.unique(ent)) <= {BELT}


def test_random_zonder_palette_is_bit_identiek_aan_de_oude_vloer():
    """De vloeren in FINDINGS zijn zonder palette gemeten. Zou deze trekking
    ook maar één bit verschuiven, dan is F13 niet meer te reproduceren en is
    er geen vergelijkingspunt meer voor de winst van het palette."""
    env = FactoEnv(Config(n_envs=256, height=12, width=12,
                          ore_patch=ORE_PATCH))
    nieuw = env.random_actions(np.random.default_rng(11))

    rng = np.random.default_rng(11)
    oud = rng.integers(EERSTE_PLAATSING, env.n_actions, size=env.sim.N)
    oud[rng.random(env.sim.N) > 0.9] = NOOP

    assert np.array_equal(nieuw, oud)


def test_palette_uitzetten_kan_expliciet():
    """`palette=None` moet de beperking van de task overrulen -- daar hangt de
    vergelijkende meting van `baselines.py --palette beide` op."""
    env = maak("B.001", palette=None)
    assert env.palette is None
    assert env.action_mask().all()


# --------------------------------------------------------------------- ppo

def test_gemaskeerde_actie_wordt_nooit_gekozen():
    """Het masker moet vóór het sampelen zitten, niet erna als filter."""
    torch = pytest.importorskip("torch", reason="torch staat niet in deze venv")
    from factosim.train.ppo import ActorCritic, apply_mask

    env = maak("B.001", n_envs=4)
    net = ActorCritic(env.n_channels, env.n_actions, 12, 12)
    mask = torch.as_tensor(env.action_mask())

    # Zet de logits vol op een verboden actie: een inserter op (7,5), precies
    # de zet die de policy van 2026-08-07 leerde (F17.1).
    verboden = int(env.encode(7, 5, INSERTER, 1))
    assert not mask[verboden]
    with torch.no_grad():
        net.actor.bias[verboden] = 50.0
        obs = torch.from_numpy(env.reset())
        a, logp, ent, _ = net.act_and_value(obs, mask=mask)

    assert mask[a].all()
    assert torch.isfinite(ent).all(), "entropie NaN: -inf gebruikt i.p.v. finfo.min"
    assert torch.isfinite(logp).all()

    with torch.no_grad():
        logits, _ = net(obs)
        kansen = torch.softmax(apply_mask(logits, mask), dim=-1)
    assert float(kansen[:, verboden].max()) == 0.0
