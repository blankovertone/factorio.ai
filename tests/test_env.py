"""Invarianten van de environment-laag.

De actie-decodering en de observatie zijn de twee plekken waar een fout
stil doorwerkt: de agent lijkt dan simpelweg niet te leren. Zie
.claude/skills/rl-experiment/SKILL.md stap 3 en 4.
"""

import numpy as np
import pytest

from factosim.sim import (Config, N_ENT, N_ITEM, PLACEABLE, BELT, DRILL,
                          CHEST, ORE)
from factosim.env import FactoEnv, N_PLACEABLE
from factosim.tasks import TASKS, ORE_PATCH


def make_env(n_envs=4, h=8, w=8, **kw):
    return FactoEnv(Config(n_envs=n_envs, height=h, width=w,
                           ore_patch=(1, 1, 2, 2)), **kw)


# ------------------------------------------------------------- acties

def test_actieruimte_grootte():
    env = make_env(h=12, w=12)
    assert env.n_actions == 1 + 12 * 12 * N_PLACEABLE * 4


def test_decode_is_exacte_inverse_van_de_encoding():
    """a = 1 + ((cell * 6) + t) * 4 + d moet exact terugkomen. Een
    off-by-one hier laat een agent stil falen."""
    env = make_env(h=6, w=7)
    a = np.arange(1, env.n_actions)
    place, y, x, ent, d = env.decode(a)

    assert place.all()
    cell = y * env.cfg.width + x
    t = np.array([PLACEABLE.index(int(e)) for e in ent])
    her = 1 + ((cell * N_PLACEABLE) + t) * 4 + d
    assert (her == a).all()

    assert (y >= 0).all() and (y < env.cfg.height).all()
    assert (x >= 0).all() and (x < env.cfg.width).all()
    assert (d >= 0).all() and (d < 4).all()


def test_actie_nul_is_noop():
    env = make_env()
    place, *_ = env.decode(np.zeros(4, int))
    assert not place.any()


def test_illegale_plaatsing_wordt_bestraft():
    env = make_env(illegal_penalty=0.5)
    env.reset()
    # drill buiten erts -> illegaal. ore_patch = (1,1,2,2), dus (5,5) is leeg.
    cell = 5 * env.cfg.width + 5
    t = PLACEABLE.index(DRILL)
    a = np.full(env.sim.N, 1 + (cell * N_PLACEABLE + t) * 4 + 1)

    _, reward, _, info = env.step(a)
    assert info["illegal"].all()
    assert (reward < 0).all()


def test_legale_plaatsing_landt_in_het_grid():
    env = make_env()
    env.reset()
    cell = 4 * env.cfg.width + 4
    t = PLACEABLE.index(BELT)
    a = np.full(env.sim.N, 1 + (cell * N_PLACEABLE + t) * 4 + 1)

    _, _, _, info = env.step(a)
    assert not info["illegal"].any()
    assert (env.sim.ent[:, 4, 4] == BELT).all()


# -------------------------------------------------------- observatie

def test_obs_vorm_en_kanaalaantal():
    env = make_env(h=9, w=11)
    obs = env.reset()
    assert obs.shape == (env.sim.N, env.n_channels, 9, 11)
    assert obs.dtype == np.float32
    assert env.n_channels == N_ENT + 4 + 1 + (N_ITEM - 1) + 2


def test_obs_kanalen_kloppen_met_de_wereld():
    env = make_env()
    env.reset()
    env.sim.place([0], [4], [4], [BELT], [2])   # zuid
    obs = env.observe()

    assert obs[0, BELT, 4, 4] == 1.0
    assert obs[0, 0, 4, 4] == 0.0               # niet meer EMPTY
    assert obs[0, N_ENT + 2, 4, 4] == 1.0       # richting 2 = zuid
    assert obs[0, N_ENT + 1, 4, 4] == 0.0

    ore_ch = N_ENT + 4
    assert obs[0, ore_ch, 1, 1] == 1.0          # ore_patch = (1,1,2,2)
    assert obs[0, ore_ch, 6, 6] == 0.0


def test_obs_toont_item_op_belt():
    env = make_env()
    env.reset()
    env.sim.place([0], [4], [4], [BELT], [1])
    env.sim.item[0, 4, 4] = ORE
    obs = env.observe()
    item_ch = N_ENT + 4 + 1                     # eerste item-kanaal = ORE
    assert obs[0, item_ch, 4, 4] == 1.0


# ------------------------------------------------------------ reward

def test_eerste_item_bonus_valt_precies_een_keer():
    env = make_env(first_item_bonus=5.0)
    env.reset()
    env.sim.place([0], [4], [3], [BELT], [1])
    env.sim.place([0], [4], [4], [CHEST], [1])
    env.sim.place([0], [4], [2], [DRILL], [1])  # geen erts -> mislukt, prima

    # forceer productie: zet items op de belt en een inserter ernaartoe
    env.sim.place([0], [4], [3], [BELT], [1])
    env.sim.chest[0, env.target] = 0
    assert not env._scored[0]

    env.sim.chest[0, env.target] = 3            # simuleer 3 geleverde items
    _, reward, _, _ = env.step(np.zeros(env.sim.N, int))
    assert reward[0] == pytest.approx(3 + 5.0)
    assert env._scored[0]

    env.sim.chest[0, env.target] += 2
    _, reward, _, _ = env.step(np.zeros(env.sim.N, int))
    assert reward[0] == pytest.approx(2.0), "bonus mag niet opnieuw vallen"


def test_episode_eindigt_na_build_steps():
    env = make_env(build_steps=3)
    env.reset()
    for i in range(2):
        _, _, dones, _ = env.step(np.zeros(env.sim.N, int))
        assert not dones.any(), f"stap {i} zou niet done moeten zijn"
    _, _, dones, _ = env.step(np.zeros(env.sim.N, int))
    assert dones.all()


# ------------------------------------------------------------- taken

@pytest.mark.parametrize("naam", list(TASKS))
def test_taak_bouwt_op_en_is_stapbaar(naam):
    env = TASKS[naam](Config(n_envs=8, height=12, width=12,
                             ore_patch=ORE_PATCH))
    obs = env.reset()
    assert obs.shape[0] == 8
    _, reward, _, info = env.step(np.zeros(8, int))
    assert reward.shape == (8,)
    assert "produced" in info


def test_t1_prebuild_laat_precies_een_gat():
    """t1 is de enige taak waar random signaal geeft (F3). Als het gat
    dichtslaat of verschuift, verdwijnt dat signaal stilletjes."""
    env = TASKS["t1_gap"](Config(n_envs=2, height=12, width=12,
                                 ore_patch=ORE_PATCH))
    env.reset()
    rij = env.sim.ent[0, 7, 2:8]
    leeg = int((rij == 0).sum())
    assert leeg == 1, f"verwacht precies 1 gat in de belt, kreeg {leeg}"
    assert env.sim.ent[0, 7, 5] == 0, "het gat hoort op x=5 te zitten"


def test_t1_wordt_opgelost_door_het_gat_te_dichten():
    """De belangrijkste end-to-end check: is de taak überhaupt oplosbaar?
    Zo niet, dan meet je met trainen niets."""
    env = TASKS["t1_gap"](Config(n_envs=2, height=12, width=12,
                                 ore_patch=ORE_PATCH))
    env.reset()
    cell = 7 * 12 + 5
    t = PLACEABLE.index(BELT)
    a = np.full(env.sim.N, 1 + (cell * N_PLACEABLE + t) * 4 + 1)

    _, _, _, info = env.step(a)
    assert not info["illegal"].any()
    for _ in range(env.build_steps - 1):
        _, _, _, info = env.step(np.zeros(env.sim.N, int))
    assert (info["produced"] > 0).all(), "gat dichten hoort te scoren"
