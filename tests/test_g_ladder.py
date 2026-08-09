"""De G-ladder: lokaal bouwen, alle vier de richtingen.

De C-ladder legt de kist ergens op het bord; om te weten welke kant je op
moet, moet je alles zien. De G-ladder zet het doel op vaste korte afstand,
zodat de agent genoeg heeft aan zijn directe omgeving -- en daarmee wordt de
conv-kop bruikbaar, die als enige met de bordgrootte meeschaalt.
"""
import numpy as np
import pytest

from factosim.agents import ScriptedAgent
from factosim.sim import Config, FactoSim, BELT, CHEST, DRILL, INSERTER
from factosim.env import EERSTE_PLAATSING
from factosim.tasks import (ORE_PATCH, TASKS, g_opzetten,
                            _drill_uitvoer, DRILL_H)

# drill + de uitvoertegel die eruit steekt
DRILL_LENGTE = DRILL_H + 1


def _env(n=256, grid=12, **kw):
    env = TASKS["G.001"](Config(n_envs=n, height=grid, width=grid,
                                ore_patch=ORE_PATCH, seed=0), **kw)
    env.reset()
    return env


def test_g001_uitvoer_klopt_met_de_simulator():
    """`_drill_uitvoer` is een tweede berekening van `sim.uit`. Lopen die
    uiteen, dan bouwt de task een keten die niet aansluit op de drill -- en
    dat is aan de score niet te zien, alleen aan een vloer van nul."""
    for d in range(4):
        for ay in range(0, 9, 3):
            for ax in range(0, 9, 3):
                sim = FactoSim(Config(n_envs=1, height=12, width=12,
                                      ore_patch=(ay, ax, 2, 2)))
                sim.reset()
                assert sim.place([0], [ay], [ax], [DRILL], [d])[0]
                y, x = _drill_uitvoer(np.int64(ay), np.int64(ax), np.int64(d))
                op_bord = 0 <= int(y) < 12 and 0 <= int(x) < 12
                # Valt de uitvoer buiten het bord, dan zet de sim `uit_ok` op
                # False en is de waarde in `uit` betekenisloos -- niet iets om
                # tegen te vergelijken. `g_opzetten` sluit zulke ankers ook uit.
                assert bool(sim.uit_ok.reshape(1, -1)[0, ay * 12 + ax]) == op_bord, \
                    f"uit_ok wijkt af, richting {d}, anker ({ay},{ax})"
                if op_bord:
                    cel = int(sim.uit[0, ay * 12 + ax])
                    assert (int(y), int(x)) == (cel // 12, cel % 12), \
                        f"richting {d}, anker ({ay},{ax})"


def test_g001_alle_vier_de_richtingen_komen_voor():
    """Vanaf de eerste stap, gelijk verdeeld. Traint hij eerst op één
    richting, dan leert hij een vuistregel die later afgebroken moet worden --
    dat kostte bij B.001 -> B.002 zo'n 250k steps."""
    env = _env(n=2048)
    telling = np.bincount(env.richting, minlength=4)
    assert (telling > 0).all(), f"niet alle richtingen: {telling}"
    # uniform getrokken, dus rond 512 per richting; ruime marge voor ruis
    assert telling.min() > 2048 / 4 * 0.8, f"scheef verdeeld: {telling}"


def test_g001_vraagt_precies_drie_zetten():
    env = _env()
    mz = np.atleast_1d(env.min_zetten)
    assert (mz == 3).all(), f"verwacht 3, kreeg {np.unique(mz)}"
    assert env.build_steps == 6, "budget is het dubbele van het minimum"


def test_g001_keten_ligt_op_een_lijn_en_op_het_bord():
    env = _env(n=512)
    H = W = 12
    assert (env.doel_y >= 0).all() and (env.doel_y < H).all()
    assert (env.doel_x >= 0).all() and (env.doel_x < W).all()
    # de drie belts + inserter + kist liggen achter elkaar in één richting
    # Alles behalve index 0: dat is het drill-ANKER, en dat ligt per definitie
    # naast de keten (de uitvoertegel steekt uit de footprint).
    for w in range(0, 512, 37):
        ys, xs = env.doel_y[w, 1:], env.doel_x[w, 1:]
        assert np.ptp(ys) == 0 or np.ptp(xs) == 0, (
            f"wereld {w}: keten is niet recht, y={ys} x={xs}")


def test_g001_scripted_haalt_het_plafond():
    """Zonder haalbaar plafond is elk trainingscijfer betekenisloos."""
    for grid in (12, 16):
        env = _env(n=256, grid=grid)
        obs, agent = env.observe(), ScriptedAgent(env)
        for _ in range(env.build_steps):
            obs, _, _, info = env.step(agent.act(obs))
        assert (info["produced"] > 0).all(), f"grid {grid}: niet alles scoort"


def test_g001_scripted_werkt_ook_met_instroom():
    """De instroomregel dwingt bouwen van bron naar doel af. De keten in het
    doelplan staat in die volgorde; klopt dat niet, dan is de task met dat
    masker onoplosbaar in plaats van makkelijker."""
    env = TASKS["G.001"](Config(n_envs=128, height=12, width=12,
                                ore_patch=ORE_PATCH, seed=1),
                         dyn_masker=True, frontier=True, instroom=True)
    obs, agent = env.reset(), ScriptedAgent(env)
    for _ in range(env.build_steps):
        a = agent.act(obs)
        geldig = env.geldige_acties()
        plaatst = a >= EERSTE_PLAATSING
        assert geldig[np.arange(env.sim.N), a][plaatst].all(), \
            "het masker verbiedt een zet van de scripted agent"
        obs, _, _, info = env.step(a)
    assert (info["produced"] > 0).all()


def test_g_opzetten_houdt_alles_op_het_bord():
    for grid in (10, 12, 16):
        for afstand in (3, 4, 6):
            tabel = g_opzetten(grid, grid, afstand)
            # drill(3) + uitvoer + belts + inserter + kist moet erop passen;
            # op een klein bord met een lange keten kán dat niet, en een lege
            # tabel is dan het juiste antwoord.
            if DRILL_LENGTE + afstand + 2 > grid:
                assert len(tabel) == 0, f"{grid} is te klein voor afstand {afstand}"
                continue
            assert len(tabel), f"geen opzetten voor {grid}, afstand {afstand}"
            ay, ax, d = tabel[:, 0], tabel[:, 1], tabel[:, 2]
            uy, ux = _drill_uitvoer(ay, ax, d)
            dy = np.array([-1, 0, 1, 0])[d]
            dx = np.array([0, 1, 0, -1])[d]
            for stap in (0, afstand + 2):
                assert (0 <= uy + dy * stap).all() and (uy + dy * stap < grid).all()
                assert (0 <= ux + dx * stap).all() and (ux + dx * stap < grid).all()
            assert set(np.unique(d)) == {0, 1, 2, 3}
