"""Invarianten van de environment-laag.

De actie-decodering en de observatie zijn de twee plekken waar een fout
stil doorwerkt: de agent lijkt dan simpelweg niet te leren. Zie
.claude/skills/rl-experiment/SKILL.md stap 3 en 4.
"""

import numpy as np
import pytest

from factosim.sim import (Config, N_ENT, N_ITEM, PLACEABLE, BELT, DRILL,
                          CHEST, FURNACE, ORE)
from factosim.env import (FactoEnv, GERICHT, ONGERICHT, N_GERICHT,
                          N_ONGERICHT, KLAAR, NOOP, EERSTE_PLAATSING)
from factosim.tasks import TASKS, ORE_PATCH


def make_env(n_envs=4, h=8, w=8, **kw):
    return FactoEnv(Config(n_envs=n_envs, height=h, width=w,
                           ore_patch=(1, 1, 2, 2)), **kw)


# ------------------------------------------------------------- acties

def test_actieruimte_grootte():
    """v2: niets doen + klaar + gerichte plaatsingen + ongerichte."""
    env = make_env(h=12, w=12)
    hw = 12 * 12
    assert env.n_actions == 2 + hw * N_GERICHT * 4 + hw * N_ONGERICHT
    assert env.n_actions == 2162


def test_decode_is_exacte_inverse_van_encode():
    """Elke actie moet via decode -> encode exact terugkomen. Een off-by-one
    hier laat een agent stil falen; dit is de belangrijkste test van dit
    bestand."""
    env = make_env(h=6, w=7)
    a = np.arange(EERSTE_PLAATSING, env.n_actions)
    place, y, x, ent, d = env.decode(a)

    assert place.all()
    assert (env.encode(y, x, ent, d) == a).all()

    assert (y >= 0).all() and (y < env.cfg.height).all()
    assert (x >= 0).all() and (x < env.cfg.width).all()
    assert (d >= 0).all() and (d < 4).all()
    assert set(np.unique(ent)) == set(PLACEABLE)


def test_ongerichte_types_hebben_maar_een_actie_per_cel():
    """Furnace, assembler en chest krijgen geen richting meer aangeboden:
    die deed mechanisch niets, in onze sim niet en in het spel niet
    (SPELREGELS.md N14). Vier keer dezelfde actie aanbieden kostte alleen
    leertijd."""
    env = make_env(h=6, w=7)
    for ent in ONGERICHT:
        acties = {int(env.encode(2, 3, ent, d)) for d in range(4)}
        assert len(acties) == 1, f"{ent} hoort 1 actie te hebben, niet 4"
    for ent in GERICHT:
        acties = {int(env.encode(2, 3, ent, d)) for d in range(4)}
        assert len(acties) == 4, f"{ent} hoort wel 4 richtingen te hebben"


def test_ongerichte_plaatsing_zet_richting_op_nul():
    env = make_env()
    _, y, x, ent, d = env.decode(np.array([env.encode(3, 3, FURNACE)]))
    assert int(ent[0]) == FURNACE and int(d[0]) == 0


def test_actie_nul_is_noop_en_actie_een_is_klaar():
    env = make_env()
    place, *_ = env.decode(np.array([NOOP, KLAAR]))
    assert not place.any()
    assert list(env.is_klaar(np.array([NOOP, KLAAR]))) == [False, True]


def test_illegale_plaatsing_wordt_bestraft():
    env = make_env(illegal_penalty=0.5)
    env.reset()
    # drill buiten erts -> illegaal. ore_patch = (1,1,2,2), dus (5,5) is leeg.
    a = np.full(env.sim.N, env.encode(5, 5, DRILL, 1))

    _, reward, _, info = env.step(a)
    assert info["illegal"].all()
    assert (reward < 0).all()


def test_legale_plaatsing_landt_in_het_grid():
    env = make_env()
    env.reset()
    a = np.full(env.sim.N, env.encode(4, 4, BELT, 1))

    _, _, _, info = env.step(a)
    assert not info["illegal"].any()
    assert (env.sim.ent[:, 4, 4] == BELT).all()


# -------------------------------------------------------------- klaar

def test_klaar_stopt_het_bouwen_maar_niet_de_wereld():
    """`klaar` beëindigt alleen de bouwfase. De episode loopt even lang door,
    anders zou stoppen productie kosten en gebruikte geen agent het (N16)."""
    env = make_env(build_steps=4)
    env.reset()
    env.step(np.full(env.sim.N, KLAAR))
    assert info_klaar(env)

    # daarna telt een plaatsing niet meer, en kost ook geen boete
    _, reward, _, info = env.step(np.full(env.sim.N, env.encode(4, 4, BELT, 1)))
    assert (env.sim.ent[:, 4, 4] == 0).all(), "na klaar mag er niets meer bij"
    assert not info["illegal"].any(), "genegeerd is niet hetzelfde als illegaal"

    # en de episode loopt gewoon uit
    _, _, dones, _ = env.step(np.zeros(env.sim.N, int))
    assert not dones.any()
    _, _, dones, _ = env.step(np.zeros(env.sim.N, int))
    assert dones.all()


def info_klaar(env):
    return env._klaar.all()


def test_klaar_is_blijvend():
    env = make_env(build_steps=3)
    env.reset()
    env.step(np.array([KLAAR, NOOP, NOOP, NOOP]))
    _, _, _, info = env.step(np.full(env.sim.N, env.encode(4, 4, BELT, 1)))
    assert list(info["klaar"]) == [True, False, False, False]
    assert env.sim.ent[0, 4, 4] == 0
    assert env.sim.ent[1, 4, 4] == BELT


# -------------------------------------------------------- observatie

def test_obs_vorm_en_kanaalaantal():
    env = make_env(h=9, w=11)
    obs = env.reset()
    assert obs.shape == (env.sim.N, env.n_channels, 9, 11)
    assert obs.dtype == np.float32
    # +1 t.o.v. v1: het beurtnummer (N16)
    assert env.n_channels == N_ENT + 4 + 1 + (N_ITEM - 1) + 2 + 1
    assert env.n_channels == 18


def test_obs_bevat_het_beurtnummer():
    """Zonder dit kanaal kan de agent vroeg gedrag niet van laat
    onderscheiden -- op t4 (24 beurten) is dat het verschil tussen bouwen en
    afmaken (N16)."""
    env = make_env(build_steps=4)
    obs = env.reset()
    beurt = env.n_channels - 1
    assert obs[:, beurt].max() == 0.0

    env.step(np.zeros(env.sim.N, int))
    obs = env.observe()
    assert obs[:, beurt].min() == obs[:, beurt].max() == pytest.approx(0.25)


def test_obs_geeft_geen_richting_aan_een_furnace():
    """De richting van een furnace doet mechanisch niets (N14). Hem toch
    tonen is een verschil zonder gevolg om te leren."""
    env = make_env()
    env.reset()
    env.sim.place([0], [4], [4], [FURNACE], [2])
    obs = env.observe()
    for d in range(4):
        assert obs[0, N_ENT + d, 4, 4] == 0.0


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
    a = np.full(env.sim.N, env.encode(7, 5, BELT, 1))

    _, _, _, info = env.step(a)
    assert not info["illegal"].any()
    for _ in range(env.build_steps - 1):
        _, _, _, info = env.step(np.zeros(env.sim.N, int))
    assert (info["produced"] > 0).all(), "gat dichten hoort te scoren"
