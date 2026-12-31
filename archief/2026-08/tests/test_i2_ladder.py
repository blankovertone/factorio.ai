"""I.002 -- I.001 met een furnace ertussen: erts -> plaat.

Deze task heeft twee manieren om STIL te falen, en allebei zijn ze eerder in
dit project gebeurd:

1. Een furnace zonder brandstof produceert niets en meldt niets (DEC-23).
2. Een inserter die de verkeerde kant op staat pakt van de verkeerde cel.
   Dat kostte op H.001 bijna een dag -- 0 erts bij een inserter in de
   drillrichting, 29 bij de juiste.

Daar komt bij dat de opzet nu negen vaste entiteiten heeft die elkaar op een
12x12-bord makkelijk raken. Tijdens het bouwen landde de coal-bron op de
uitvoertegel van de drill, waar `_plaats` hem overschreef met de voorgebouwde
belt; de scripted agent zakte daardoor naar 98,0 % zonder dat er iets
illegaals in de simulator gebeurde. Vandaar `test_niets_overlapt_iets`.
"""
import numpy as np

from factosim.agents import ScriptedAgent
from factosim.sim import (Config, COAL, PLATE, BELT, CHEST, DRILL, FURNACE,
                          INSERTER)
from factosim.tasks import (ORE_PATCH, TASKS, i2_opzetten, DRILL_H, DRILL_W,
                            FURNACE_H, FURNACE_W)

DY, DX = (-1, 0, 1, 0), (0, 1, 0, -1)


def _env(n=1024, seed=0, **kw):
    env = TASKS["I.002"](Config(n_envs=n, height=12, width=12,
                                ore_patch=ORE_PATCH, seed=seed), **kw)
    env.reset()
    return env


def _blok(y, x, h, w):
    return {(int(y) + i, int(x) + j) for i in range(h) for j in range(w)}


def test_scripted_haalt_alle_richtingen():
    """Het plafond, per windrichting -- verplicht voor er getraind wordt.

    Een gemiddelde verbergt een dode richting; dat is op G.002 en H.001
    allebei gebeurd.
    """
    env = _env()
    obs, agent = env.observe(), ScriptedAgent(env)
    for _ in range(env.build_steps):
        obs, _, _, info = env.step(agent.act(obs))
    klaar, d = info["klaar"].astype(bool), env.richting
    for i, naam in enumerate("NOZW"):
        deel = klaar[d == i]
        assert deel.mean() == 1.0, f"richting {naam}: {deel.mean():.4f}"
    assert info["produced"].min() > 0


def test_zonder_brandstof_geen_platen():
    """DEC-23-regressie: haal de coal-bron weg en de hele keten levert nul.

    Dit is de test die het verschil laat zien tussen "de agent leert niet" en
    "de furnace stond stil". Zonder hem is dat verschil onzichtbaar.
    """
    env = _env(n=256)
    env.sim.chest_bron[:] = 0                 # geen coal meer, verder identiek
    obs, agent = env.observe(), ScriptedAgent(env)
    for _ in range(env.build_steps):
        obs, _, _, info = env.step(agent.act(obs))
    assert info["produced"].max() == 0


def test_coal_bron_grenst_aan_de_stoker_en_levert_coal():
    t = i2_opzetten(12, 12, 3, 8, n_doel=2000, seed=0)
    for k in range(t["n"]):
        st = (int(t["st_y"][k]), int(t["st_x"][k]))
        bron = (int(t["bron_y"][k]), int(t["bron_x"][k]))
        assert abs(st[0] - bron[0]) + abs(st[1] - bron[1]) == 1
        # de stoker pakt van de cel ACHTER zich, en dat moet de bron zijn
        r = int(t["rst"][k])
        assert bron == (st[0] - DY[r], st[1] - DX[r])

    env = _env(n=256)
    n = np.arange(env.sim.N)
    bron = env.sim.chest_bron
    assert (bron > 0).sum(axis=(1, 2)).min() == 1, "precies één bron per wereld"
    assert set(np.unique(bron[bron > 0])) == {COAL}


def test_niets_overlapt_iets():
    """Elke vaste entiteit staat op zijn eigen cel, in de simulator.

    Niet in de opzettabel gecontroleerd maar in `sim.ent`: een overlap die de
    tabel niet ziet wordt door `_plaats` stil overschreven, en dan staat er
    gewoon iets anders dan bedoeld.
    """
    env = _env(n=1024)
    t = i2_opzetten(12, 12, 3, 8, n_doel=8000, seed=0)
    ent, n = env.sim.ent, env.sim.N
    # aantallen per type: één drill, één furnace, twee kisten (doel + bron),
    # vier inserters
    for tp, aantal in ((DRILL, DRILL_H * DRILL_W),
                       (FURNACE, FURNACE_H * FURNACE_W),
                       (CHEST, 2), (INSERTER, 4)):
        tel = (ent == tp).sum(axis=(1, 2))
        assert (tel == aantal).all(), f"{tp}: {np.unique(tel)}"
    # en de twee voorgebouwde belts
    assert ((ent == BELT).sum(axis=(1, 2)) == 2).all()


def test_routes_zijn_aaneengesloten_en_mijden_alles():
    t = i2_opzetten(12, 12, 3, 8, n_doel=2000, seed=0)
    for k in range(t["n"]):
        drill = _blok(t["ay"][k], t["ax"][k], DRILL_H, DRILL_W)
        oven = _blok(t["fy"][k], t["fx"][k], FURNACE_H, FURNACE_W)
        vast = drill | oven | {(int(t["ky"][k]), int(t["kx"][k]))}
        for naam in ("i1", "i2", "st", "bron", "i3"):
            vast.add((int(t[naam + "_y"][k]), int(t[naam + "_x"][k])))

        paden = []
        for tag in ("p1", "p2"):
            L = int(t[tag + "_len"][k])
            pad = [(int(t[tag + "_y"][k, j]), int(t[tag + "_x"][k, j]))
                   for j in range(L)]
            for a, b in zip(pad, pad[1:]):
                assert abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1, "gat in route"
            assert not (set(pad) & vast), f"{tag} loopt door een entiteit"
            paden.append(pad)
        assert not (set(paden[0]) & set(paden[1])), "de routes kruisen"


def test_route_richtingen_wijzen_naar_de_volgende_cel():
    """Elke belt wijst naar zijn opvolger, de laatste naar zijn inserter.

    Dit is de fout die op H.001 een dag kostte: `place()` accepteert een belt
    die de verkeerde kant op wijst en de render ziet er goed uit.
    """
    t = i2_opzetten(12, 12, 3, 8, n_doel=2000, seed=0)
    for k in range(t["n"]):
        for tag, laatste in (("p1", "i1"), ("p2", "i3")):
            L = int(t[tag + "_len"][k])
            eind = (int(t[laatste + "_y"][k]), int(t[laatste + "_x"][k]))
            for j in range(L):
                cel = (int(t[tag + "_y"][k, j]), int(t[tag + "_x"][k, j]))
                volgend = ((int(t[tag + "_y"][k, j + 1]),
                            int(t[tag + "_x"][k, j + 1])) if j + 1 < L else eind)
                r = int(t[tag + "_d"][k, j])
                assert (cel[0] + DY[r], cel[1] + DX[r]) == volgend


def test_beide_routes_beginnen_voorgebouwd():
    """`_instroom()` erkent alleen een belt en een drill als bron.

    Een inserter die op een lege cel zet geeft geen instroom, dus zonder de
    voorgebouwde eerste belt van route 2 heeft de agent onder `--instroom`
    geen enkele geldige actie om die route te beginnen.
    """
    env = _env(n=256, instroom=True)
    t = i2_opzetten(12, 12, 3, 8, n_doel=8000, seed=0)
    ent = env.sim.ent
    belts = [(np.argwhere(ent[w] == BELT)) for w in range(4)]
    for b in belts:
        assert len(b) == 2
    assert env.geldige_acties().any(axis=1).all(), "wereld zonder zetten"


def test_de_agent_legt_alleen_belts():
    env = _env(n=8)
    assert env.palette == {BELT}


def test_doel_item_is_plaat():
    env = _env(n=8)
    assert env.target == PLATE
