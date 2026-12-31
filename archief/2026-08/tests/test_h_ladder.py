"""De H-ladder: de kist ligt niet meer op de lijn, dus de keten buigt af.

De dragende test is `test_h001_scripted_haalt_elk_patroon`. Een verkeerd
gedraaide belt of inserter wordt door `place()` gewoon geaccepteerd, ziet er
in de render correct uit, en levert nul erts op -- dat foutbeeld ga je bij de
agent zoeken terwijl de task stuk is (H-LADDER.md §7.1). Bij het bouwen van
h001 gebeurde dat ook echt: de bochtcel wees bij offset -1 van de keten af.
"""
import numpy as np

from factosim.agents import ScriptedAgent
from factosim.sim import Config, BELT, CHEST, DRILL, INSERTER
from factosim.env import EERSTE_PLAATSING
from factosim.tasks import ORE_PATCH, TASKS, h_opzetten, _h_kist, _drill_uitvoer


def _env(n=1024, **kw):
    env = TASKS["H.001"](Config(n_envs=n, height=12, width=12,
                                ore_patch=ORE_PATCH, seed=0), **kw)
    env.reset()
    return env


def test_h001_scripted_haalt_elk_patroon():
    """Alle vier de richtingen maal alle drie de offsets, elk 1,0000.

    Per combinatie apart: een gemiddelde van 0,68 verbergt dat één offset
    volledig stuk is, en dat is precies wat er gebeurde.
    """
    env = _env()
    obs, agent = env.observe(), ScriptedAgent(env)
    for _ in range(env.build_steps):
        obs, _, _, info = env.step(agent.act(obs))
    sc = info["produced"] > 0
    for r in range(4):
        for o in (-1, 0, 1):
            k = (env.richting == r) & (env.offset == o)
            assert k.sum() > 10, f"te weinig werelden voor richting {r}, offset {o}"
            assert sc[k].all(), (
                f"richting {r}, offset {o:+d}: {1 - sc[k].mean():.1%} faalt")


def test_h001_offset_nul_is_g001():
    """Met offset 0 hoort dit exact G.001 te zijn: drie belts, rechtdoor."""
    env = _env(n=512)
    k = env.offset == 0
    mz = np.atleast_1d(env.min_zetten)
    assert (mz[k] == 3).all(), f"offset 0 vraagt 3 zetten, kreeg {np.unique(mz[k])}"
    assert (mz[~k] == 4).all(), "offset +-1 vraagt er 4"


def test_h001_verdeling_is_gelijk():
    """Richting en offset worden apart en uniform getrokken. Uit de hele
    tabel trekken zou scheeftrekken zodra er van de ene combinatie meer
    plekken passen."""
    env = _env(n=4096)
    for telling, naam in ((np.bincount(env.richting, minlength=4), "richting"),
                          (np.array([(env.offset == o).sum()
                                     for o in (-1, 0, 1)]), "offset")):
        verwacht = env.sim.N / len(telling)
        assert telling.min() > verwacht * 0.8, f"{naam} scheef: {telling}"


def test_h001_kist_ligt_waar_de_geometrie_zegt():
    env = _env(n=512)
    y, x = _h_kist(*_drill_uitvoer(env.rij_drill, env.kol_erts, env.richting),
                   env.richting, env.offset, 3)
    assert (y == env.rij_kist).all() and (x == env.kol_kist).all()
    assert (env.sim.ent[np.arange(env.sim.N), env.rij_kist,
                        env.kol_kist] == CHEST).all()


def test_h001_alles_op_het_bord():
    for grid in (12, 14):
        tabel = h_opzetten(grid, grid, 3, (-1, 0, 1))
        assert len(tabel)
        ay, ax, d, off = tabel.T
        uy, ux = _drill_uitvoer(ay, ax, d)
        ky, kx = _h_kist(uy, ux, d, off, 3)
        for v, lim in ((uy, grid), (ux, grid), (ky, grid), (kx, grid)):
            assert (v >= 0).all() and (v < lim).all()
        assert set(np.unique(d)) == {0, 1, 2, 3}
        assert set(np.unique(off)) == {-1, 0, 1}


def test_h001_instroom_laat_de_bocht_door():
    """`_instroom` kijkt naar de DOELCEL en niet naar de richting die je daar
    kiest, dus dwars neerleggen op de bochtcel moet mogen (H-LADDER.md §3.3).
    Verifiëren en niet aannemen: klopt het niet, dan is de task met dat masker
    onoplosbaar in plaats van moeilijker."""
    env = TASKS["H.001"](Config(n_envs=256, height=12, width=12,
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
