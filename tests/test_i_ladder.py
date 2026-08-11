"""De I-ladder: drill en kist volledig vrij op het bord.

De dragende test is `test_scripted_haalt_alle_richtingen`. Zonder werkend
plafond is elke score betekenisloos -- en anders dan bij H.001 ligt de route
hier niet vast, dus de referentie moet echt plannen. Haalt het script geen
100 %, dan is de task stuk en niet de agent
(`.claude/rules/verification.md`).
"""
import numpy as np

from factosim.agents import ScriptedAgent
from factosim.sim import Config, BELT, CHEST, DRILL, INSERTER, EMPTY
from factosim.env import EERSTE_PLAATSING
from factosim.tasks import (ORE_PATCH, TASKS, i_opzetten, _i_bfs,
                            _drill_uitvoer, DRILL_H, DRILL_W)


def _env(n=1024, **kw):
    env = TASKS["I.001"](Config(n_envs=n, height=12, width=12,
                                ore_patch=ORE_PATCH, seed=0), **kw)
    env.reset()
    return env


def test_scripted_haalt_alle_richtingen():
    """Het plafond, per windrichting. Een gemiddelde verbergt een dode
    richting -- dat is op G.002 en H.001 allebei gebeurd."""
    env = _env()
    obs, agent = env.observe(), ScriptedAgent(env)
    for _ in range(env.build_steps):
        obs, _, _, info = env.step(agent.act(obs))
    sc = info["produced"] > 0
    for r in range(4):
        k = env.richting == r
        assert k.sum() > 50, f"te weinig werelden voor richting {r}"
        assert sc[k].all(), (
            f"richting {r}: {1 - sc[k].mean():.1%} haalt het niet")


def test_scripted_werkt_ook_met_alle_maskers():
    """`instroom` dwingt bouwen van bron naar doel af. De route in het
    doelplan staat in die volgorde; klopt dat niet, dan is de task met dat
    masker onoplosbaar in plaats van moeilijker."""
    env = _env(n=256, dyn_masker=True, frontier=True, instroom=True)
    obs, agent = env.observe(), ScriptedAgent(env)
    for _ in range(env.build_steps):
        a = agent.act(obs)
        geldig = env.geldige_acties()
        plaatst = a >= EERSTE_PLAATSING
        assert geldig[np.arange(env.sim.N), a][plaatst].all(), \
            "het masker verbiedt een zet van de scripted agent"
        obs, _, _, info = env.step(a)
    assert (info["produced"] > 0).all()


def test_uitvoertegel_blijft_van_de_rand():
    """Ligt de uitvoertegel tegen de rand, dan kan de keten geen kant op."""
    t = i_opzetten(12, 12, 4)
    uy, ux = _drill_uitvoer(t["anker_y"], t["anker_x"], t["richting"])
    assert (uy >= 1).all() and (uy <= 10).all()
    assert (ux >= 1).all() and (ux <= 10).all()


def test_richtingen_zijn_gelijk_verdeeld():
    t = i_opzetten(12, 12, 4)
    telling = np.bincount(t["richting"], minlength=4)
    assert (telling == telling[0]).all(), f"tabel is scheef: {telling}"
    env = _env(n=4096)
    getrokken = np.bincount(env.richting, minlength=4)
    assert getrokken.min() > 4096 / 4 * 0.85, f"trekking scheef: {getrokken}"


def test_kist_ligt_nooit_op_drill_erts_of_inserter():
    env = _env(n=512)
    n = np.arange(env.sim.N)
    assert (env.sim.ent[n, env.rij_kist, env.kol_kist] == CHEST).all()
    # de drill beslaat DRILL_H x DRILL_W vanaf zijn anker
    for dy in range(DRILL_H):
        for dx in range(DRILL_W):
            assert not ((env.rij_kist == env.rij_drill + dy)
                        & (env.kol_kist == env.kol_erts + dx)).any()
    # en er staat geen erts onder de kist
    assert not env.sim.ore[n, env.rij_kist, env.kol_kist].any()


def test_minimale_afstand_wordt_gerespecteerd():
    for m in (4, 6):
        t = i_opzetten(12, 12, m)
        uy, ux = _drill_uitvoer(t["anker_y"], t["anker_x"], t["richting"])
        manhattan = np.abs(t["kist_y"] - uy) + np.abs(t["kist_x"] - ux)
        assert manhattan.min() >= m, f"min_manhattan {m}: kreeg {manhattan.min()}"


def test_route_is_aaneengesloten_en_vrij():
    """Elke stap één cel, en nooit door de drill of de kist heen."""
    t = i_opzetten(12, 12, 4)
    for i in range(0, len(t["anker_y"]), 373):      # steekproef
        L = int(t["route_len"][i])
        ys, xs = t["route_y"][i, :L], t["route_x"][i, :L]
        stappen = np.abs(np.diff(ys)) + np.abs(np.diff(xs))
        assert (stappen == 1).all(), f"opzet {i}: route springt"
        ay, ax = t["anker_y"][i], t["anker_x"][i]
        for y, x in zip(ys, xs):
            assert not (ay <= y < ay + DRILL_H and ax <= x < ax + DRILL_W), \
                f"opzet {i}: route loopt door de drill"
            assert (y, x) != (t["kist_y"][i], t["kist_x"][i])


def test_bfs_vindt_een_omweg_waar_een_l_vorm_faalt():
    """De reden dat het BFS is en geen L-vorm: een L dekt 98,8 %, en juist de
    gevallen waar de kist achter de drill ligt vragen een omweg."""
    verboden = {(5, c) for c in range(2, 10)}       # muur met één opening
    verboden.discard((5, 6))
    pad = _i_bfs((3, 3), (7, 3), verboden, 12, 12)
    assert pad is not None
    assert pad[0] == (3, 3) and pad[-1] == (7, 3)
    assert len(pad) > 5, "een rechte lijn zou door de muur gaan"
    assert not (set(pad) & verboden)


def test_doelplan_telt_alleen_de_echte_route():
    """De padding herhaalt de laatste cel; die mag niet als extra zet tellen."""
    env = _env(n=256)
    mz = np.atleast_1d(env.min_zetten)
    t = i_opzetten(12, 12, 4)
    assert mz.min() >= 2 and mz.max() <= int(t["route_len"].max()) - 1
    # elke wereld vraagt route_len - 1 belts (de uitvoertegel staat er al)
    n = np.arange(env.sim.N)[:, None]
    staat = env.sim.ent[n, env.doel_y, env.doel_x]
    ontbreekt = ((staat != env.doel_ent) & env.doel_geldig).sum(axis=1)
    assert (ontbreekt == mz).all()
