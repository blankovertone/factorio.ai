"""Het dynamische actiemasker.

De invariant die alles draagt: **het masker en `sim.place()` zijn het eens**.
Laat het masker een zet door die de sim weigert, dan verliest de agent nog
steeds beurten; neemt het een zet weg die de sim zou accepteren, dan snijden
we oplossingen weg zonder het te merken. Allebei stil, allebei fataal voor
een trainingsresultaat.
"""
import numpy as np
import pytest

from factosim.sim import (Config, FactoSim, EMPTY, BELT, INSERTER, DRILL,
                          FURNACE, CHEST, PLACEABLE)
from factosim.env import FactoEnv, NOOP, KLAAR, EERSTE_PLAATSING
from factosim.tasks import ORE_PATCH, TASKS


def _env(dyn=True, frontier=False, n=32, grid=12, task="B.005"):
    cfg = Config(n_envs=n, height=grid, width=grid, ore_patch=ORE_PATCH, seed=3)
    env = TASKS[task](cfg, dyn_masker=dyn, frontier=frontier)
    env.reset()
    return env


def test_masker_komt_overeen_met_place():
    """Voor elke actie en elke wereld: masker == wat place() beslist.

    Dit is de test die het geheel bewaakt. `_plaatsbaar()` is een tweede
    implementatie van de regels in `place()`, en twee kopieën lopen uiteen
    zodra iemand er één aanpast.
    """
    env = _env(n=16)
    geldig = env.geldige_acties()

    for a in range(EERSTE_PLAATSING, env.n_actions, 7):     # steekproef
        place, y, x, ent, d = env.decode(np.array([a]))
        if not place[0]:
            continue
        proef = FactoSim(env.cfg)
        proef.reset()
        for veld in ("ent", "dirn", "anker", "ore", "chest_bron", "fuel"):
            getattr(proef, veld)[:] = getattr(env.sim, veld)
        proef._refresh_targets()

        ids = np.arange(env.sim.N)
        ok = proef.place(ids, np.repeat(y, env.sim.N), np.repeat(x, env.sim.N),
                         np.repeat(ent, env.sim.N), np.repeat(d, env.sim.N))
        in_palette = env.action_mask()[a]
        verwacht = ok & in_palette
        assert (geldig[:, a] == verwacht).all(), (
            f"actie {a} ({env.describe(a)}): masker en place() oneens")


def test_noop_en_klaar_blijven_altijd_toegestaan():
    """Een volgebouwd bord mag geen lege verdeling opleveren -- `Categorical`
    trekt dan uit niets en geeft NaN, en de training stopt zonder log."""
    env = _env()
    env.sim.ent[:] = BELT          # alles vol
    env.sim._refresh_targets()
    geldig = env.geldige_acties()
    assert geldig[:, NOOP].all()
    assert geldig[:, KLAAR].all()
    assert geldig.sum(axis=1).min() >= 2


def test_bezette_cel_valt_weg():
    """De kern van de ingreep: een cel die de agent zojuist vulde is daarna
    geen optie meer. Zonder dit herhaalt een geconvergeerde policy zijn eigen
    zet tot het budget op is."""
    env = _env()
    a = env.encode(2, 2, BELT, 1).item()
    # De opzet varieert per wereld, dus (2,2) is niet overal leeg. Precies de
    # werelden die hem nu mogen, mogen hem straks niet meer.
    mocht = env.geldige_acties()[:, a].copy()
    assert mocht.any(), "in geen enkele wereld was deze cel vrij"
    env.step(np.full(env.sim.N, a))
    na = env.geldige_acties()[:, a]
    assert not na[mocht].any(), "een zojuist gevulde cel hoort te vervallen"
    assert not na[~mocht].any(), "een bezette cel hoort bezet te blijven"


def test_drill_alleen_op_erts():
    """Voorwaarde 3 uit place(): minstens één hoektegel op erts."""
    cfg = Config(n_envs=8, height=12, width=12, ore_patch=ORE_PATCH, seed=1)
    env = FactoEnv(cfg, build_steps=6, dyn_masker=True)
    env.reset()
    geldig = env.geldige_acties()
    for y in range(cfg.height):
        for x in range(cfg.width):
            a = env.encode(y, x, DRILL, 1).item()
            if geldig[0, a]:
                ids = np.array([0])
                proef = FactoSim(cfg)
                proef.reset()
                ok = proef.place(ids, np.array([y]), np.array([x]),
                                 np.array([DRILL]), np.array([1]))
                assert ok[0], f"masker laat drill op ({y},{x}) toe, place() niet"


def test_frontier_snijdt_losse_cellen_weg():
    """Met `frontier` blijven alleen cellen over die aan iets grenzen."""
    zonder = _env(frontier=False)
    met = _env(frontier=True)
    # Generiek, niet op één cel: elke toegestane BOUWactie moet op een cel
    # mikken die aan iets grenst. De opzet varieert per wereld, dus een vaste
    # cel als "hoek die niets raakt" is geen betrouwbare aanname.
    geldig = met.geldige_acties()
    grenst = met._frontier()
    bouw = np.arange(met.n_actions) >= EERSTE_PLAATSING
    n = np.arange(met.sim.N)[:, None]
    raakt_iets = grenst[n, met._a_y[None], met._a_x[None]]
    assert not (geldig & bouw & ~raakt_iets).any(), \
        "frontier laat een zet toe die nergens aan grenst"
    # en het is strikt krapper, nooit ruimer
    assert (met.geldige_acties() <= zonder.geldige_acties()).all()
    assert geldig[:, EERSTE_PLAATSING:].sum() < \
        zonder.geldige_acties()[:, EERSTE_PLAATSING:].sum()


def test_frontier_houdt_het_gat_bereikbaar():
    """De belangrijkste vraag bij frontier: snijdt het de oplossing weg?

    Bij B.001 ligt het gat per definitie tussen twee belts, dus het moet
    bereikbaar blijven. Zou dat niet zo zijn, dan maakt het filter de task
    onoplosbaar in plaats van makkelijker.
    """
    from factosim.tasks import RIJ_VAST, B001_GAT
    env = _env(frontier=True, task="B.001")
    geldig = env.geldige_acties()
    a = env.encode(RIJ_VAST, B001_GAT, BELT, 1).item()
    assert geldig[:, a].all(), "het gat zelf moet altijd te vullen zijn"


def test_uit_verandert_niets():
    """Default uit: dan is dit exact het palette-masker, uitgesmeerd over N.
    Zo blijven alle metingen tot en met F36 reproduceerbaar."""
    env = _env(dyn=False)
    geldig = env.geldige_acties()
    assert geldig.shape == (env.sim.N, env.n_actions)
    assert (geldig == env.action_mask()[None]).all()


def test_random_baseline_trekt_alleen_geldig():
    """De vloer moet door hetzelfde filter, anders meet je het masker als
    winst van de agent."""
    env = _env()
    rng = np.random.default_rng(0)
    for _ in range(env.build_steps):
        a = env.random_actions(rng, place_prob=1.0)
        geldig = env.geldige_acties()
        assert geldig[np.arange(env.sim.N), a].all(), "random koos een ongeldige zet"
        _, _, _, info = env.step(a)
        assert not info["illegal"].any(), "met masker hoort niets af te ketsen"
