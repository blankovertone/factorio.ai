"""Invarianten van de environment-laag.

De actie-decodering en de observatie zijn de twee plekken waar een fout
stil doorwerkt: de agent lijkt dan simpelweg niet te leren. Zie
.claude/skills/rl-experiment/SKILL.md stap 3 en 4.
"""

import numpy as np
import pytest

from factosim.sim import (Config, N_ENT, N_ITEM, PLACEABLE, BELT, DRILL,
                          CHEST, FURNACE, INSERTER, ORE)
from factosim.env import (FactoEnv, GERICHT, ONGERICHT, N_GERICHT,
                          N_ONGERICHT, KLAAR, NOOP, EERSTE_PLAATSING)
from factosim.tasks import (B001_GAT, BELT_X, DRILL_H, RIJ_VAST,
                            TASKS, ORE_PATCH)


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
    # +5 t.o.v. v1: beurtnummer (N16), uitvoertegel, doelkanaal (F41) en de
    # twee kanalen met de relatieve richting naar dat doel
    assert env.n_channels == N_ENT + 4 + 1 + (N_ITEM - 1) + 2 + 5
    assert env.n_channels == 23
    assert env.k_doel_dx == env.n_channels - 1


def test_obs_bevat_het_beurtnummer():
    """Zonder dit kanaal kan de agent vroeg gedrag niet van laat
    onderscheiden -- op t4 (24 beurten) is dat het verschil tussen bouwen en
    afmaken (N16)."""
    env = make_env(build_steps=4)
    obs = env.reset()
    beurt = env.k_beurt
    assert obs[:, beurt].max() == 0.0

    env.step(np.zeros(env.sim.N, int))
    obs = env.observe()
    assert obs[:, beurt].min() == obs[:, beurt].max() == pytest.approx(0.25)


def test_obs_wijst_aan_waar_de_drill_zijn_erts_neerlegt():
    """de uitvoertegel volgt uit anker + richting + grootte + de
    zijde-middenformule. Die rekensom hoeft de agent niet zelf te doen."""
    from factosim.sim import DRILL
    env = FactoEnv(Config(n_envs=1, height=12, width=12, ore_patch=(2, 1, 2, 2)))
    env.reset()
    env.sim.place([0], [1], [1], [DRILL], [1])   # 3x3 rijen 1-3, oost
    obs = env.observe()
    kanaal = obs[0, env.k_uitvoer]

    assert kanaal[2, 4] == 1.0, "midden van de oostzijde"
    assert kanaal.sum() == 1.0, "precies één tegel, niet de hele zijde"


def test_uitvoerkanaal_is_leeg_zonder_drill():
    env = FactoEnv(Config(n_envs=2, height=8, width=8, ore_patch=(1, 1, 2, 2)))
    env.reset()
    assert env.observe()[:, env.k_uitvoer].sum() == 0.0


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
def test_task_bouwt_op_en_is_stapbaar(naam):
    env = TASKS[naam](Config(n_envs=8, height=12, width=12,
                             ore_patch=ORE_PATCH))
    obs = env.reset()
    assert obs.shape[0] == 8
    _, reward, _, info = env.step(np.zeros(8, int))
    assert reward.shape == (8,)
    assert "produced" in info


def test_t1_prebuild_laat_precies_een_gat():
    """t1 is de enige task waar random signaal geeft (F3). Als het gat
    dichtslaat of verschuift, verdwijnt dat signaal stilletjes."""
    env = TASKS["B.001"](Config(n_envs=2, height=12, width=12,
                                 ore_patch=ORE_PATCH))
    env.reset()
    rij = env.sim.ent[0, 7, 2:8]
    leeg = int((rij == 0).sum())
    assert leeg == 1, f"verwacht precies 1 gat in de belt, kreeg {leeg}"
    assert env.sim.ent[0, 7, 5] == 0, "het gat hoort op x=5 te zitten"


def test_t1_wordt_opgelost_door_het_gat_te_dichten():
    """De belangrijkste end-to-end check: is de task überhaupt oplosbaar?
    Zo niet, dan meet je met trainen niets."""
    env = TASKS["B.001"](Config(n_envs=2, height=12, width=12,
                                 ore_patch=ORE_PATCH))
    env.reset()
    a = np.full(env.sim.N, env.encode(7, 5, BELT, 1))

    _, _, _, info = env.step(a)
    assert not info["illegal"].any()
    for _ in range(env.build_steps - 1):
        _, _, _, info = env.step(np.zeros(env.sim.N, int))
    assert (info["produced"] > 0).all(), "gat dichten hoort te scoren"


def _b002(n=256, seed=0):
    return TASKS["B.002"](Config(n_envs=n, height=12, width=12,
                                 ore_patch=ORE_PATCH, seed=seed))


def _task(naam, n=256, seed=0):
    return TASKS[naam](Config(n_envs=n, height=12, width=12,
                              ore_patch=ORE_PATCH, seed=seed))


def _bouw(n=256, seed=0, **opties):
    """Een task rechtstreeks uit `_task_factory`, zonder naam in de ladder.

    De mechaniek van `_task_factory` -- variabele opzet, alles-weglaten, een
    tweede type erbij -- blijft nodig voor tasks die nog geschreven moeten
    worden (DEC-22). Deze tests hingen tot 2026-08-08 aan B.005/B.008/B.012;
    toen die uit de ladder gingen zou het gedrag ongetest achterblijven.
    """
    from factosim.tasks import _task_factory
    return _task_factory(**opties)(Config(n_envs=n, height=12, width=12,
                                          ore_patch=ORE_PATCH, seed=seed))


def _ontbreekt(env):
    """Per wereld: hoeveel cellen van het doelplan er nog niet staan."""
    n = np.arange(env.sim.N)[:, None]
    staat = env.sim.ent[n, env.doel_y, env.doel_x]
    return ((staat != env.doel_ent) & env.doel_geldig).sum(axis=1)


# ---------------------------------------------- de parametrische keten

def test_keten_met_vaste_rijen_is_de_oude_layout():
    """B.001 en B.002 draaien op de vaste opzet en hebben metingen (F3, F5,
    F11, F12). Als de parametrische keten daar ook maar één tegel anders
    legt, zijn die metingen niet meer met nieuwe te vergelijken."""
    from factosim.sim import FactoSim
    from factosim.tasks import _base_line, _keten, _plaats

    cfg = Config(n_envs=1, height=12, width=12, ore_patch=ORE_PATCH)
    nieuw = FactoSim(cfg)
    nieuw.reset()
    _plaats(nieuw, *_keten(np.array([7]), np.array([7]), 12))

    oud = FactoSim(cfg)
    oud.reset()
    for (y, x, ent, d) in _base_line():
        oud.place([0], [y], [x], [ent], [d])

    assert np.array_equal(nieuw.ent[0], oud.ent[0])
    assert np.array_equal(nieuw.dirn[0], oud.dirn[0])


@pytest.mark.parametrize("naam", [n for n in TASKS if n >= "B.003"])
def test_elke_trede_is_oplosbaar_door_de_scripted_referentie(naam):
    """Zonder plafond bestaat een task niet: haalt de referentie hem niet,
    dan meet een training iets onmogelijks en zie je dat pas achteraf."""
    from factosim.agents import ScriptedAgent

    env = _task(naam, n=128)
    obs = env.reset()
    agent = ScriptedAgent(env)
    for _ in range(env.build_steps):
        obs, _, _, info = env.step(agent.act(obs))
    assert (info["produced"] > 0).all(), (
        f"{naam}: {(info['produced'] == 0).sum()} van de "
        f"{env.sim.N} werelden produceert niets")


@pytest.mark.parametrize("naam", [n for n in TASKS if n >= "B.003"])
def test_elke_trede_past_binnen_zijn_beurtenbudget(naam):
    """Meer ontbrekende cellen dan beurten = onhaalbaar, hoe goed de agent
    ook wordt. Bij variabele ketenlengte is dat niet uit het hoofd na te
    rekenen."""
    env = _task(naam, n=256)
    env.reset()
    assert _ontbreekt(env).max() <= env.build_steps


def test_alle_belts_weg_geeft_geen_vast_aantal():
    """Koens punt: met een bocht erin kan de keten langer of korter zijn dan
    de zes van de vaste opzet."""
    env = _bouw(n=512, weglaten={BELT}, aantal="alle", variabel=True, budget=24)
    env.reset()
    mist = _ontbreekt(env)
    assert mist.min() != mist.max()

    # De ondergrens is de rechte keten: geen bocht, dus geen verticaal stuk.
    # Afgeleid en niet ingetypt -- toen de drill 3x3 werd, schoof de keten op
    # en klopte een vast getal hier niet meer.
    recht = mist[env.rij_drill == env.rij_kist]
    assert len(recht), "geen enkele wereld met drill en kist op dezelfde rij"
    assert mist.min() == recht.min()
    assert (mist >= recht.min()).all(), "een bocht kan de keten niet korter maken"


def test_variabel_erts_laat_het_ertsveld_meeverspringen():
    """Een drill-task met een vast ertsveld heeft één legale plek en leert
    dus weer een coördinaat -- precies wat F11 afstrafte."""
    env = _bouw(n=512, weglaten={DRILL}, variabel="erts", budget=6)
    env.reset()
    assert len(np.unique(env.rij_drill)) > 1
    assert len(np.unique(env.kol_erts)) > 1, "sinds DEC-20 verspringt ook de kolom"
    # en het erts ligt waar de drill hoort te komen
    rij = np.arange(env.sim.N)
    assert env.sim.ore[rij, env.rij_drill, env.kol_erts].all()


def test_variabel_erts_laat_de_keten_meebewegen():
    """Koens punt (2026-08-06): verspringt het ertsveld, dan moet de hele
    voorgebouwde belt-structuur mee — anders komt het erts nergens aan.

    Dat is geen tweede variabele maar een gevolg van de eerste. De toets:
    de startposities zijn niet in elke wereld even lang, want een ertsrij
    verder van de kist vraagt een verticaal stuk belt dat er anders niet is.
    """
    env = _bouw(n=512, weglaten={DRILL}, variabel="erts", budget=6)
    env.reset()

    belts = (env.sim.ent == BELT).sum(axis=(1, 2))
    assert len(np.unique(belts)) > 1, (
        "elke wereld heeft evenveel belts; de keten beweegt dus niet mee")

    # en de keten begint waar het erts ligt, niet op een vaste rij
    rij = np.arange(env.sim.N)
    k = (env.doel_ent == DRILL).argmax(axis=1)
    # doel_y is het ANKER van de 3x3-drill; zijn uitvoertegel ligt een rij
    # lager, en dat is de rij waar de keten begint.
    assert (env.doel_y[rij, k] == env.rij_drill - DRILL_H // 2).all()
    assert env.sim.ore[rij, env.rij_drill, env.kol_erts].all()


def test_variabel_erts_houdt_de_kist_op_zijn_plek():
    """`variabel="erts"` verandert één ding: het ertsveld. Zou de kist
    meebewegen, dan zijn het er twee en is een mislukking niet meer toe te
    wijzen."""
    env = _bouw(n=256, weglaten={DRILL}, variabel="erts", budget=6)
    env.reset()
    assert len(np.unique(env.rij_kist)) == 1


def test_extra_laat_zowel_een_belt_als_de_inserter_weg():
    """`extra=` haalt een tweede type volledig weg bovenop `weglaten`."""
    env = _bouw(n=256, weglaten={BELT}, extra={INSERTER}, budget=8)
    env.reset()
    n = np.arange(env.sim.N)[:, None]
    staat = env.sim.ent[n, env.doel_y, env.doel_x]
    weg = (staat != env.doel_ent) & env.doel_geldig
    types = env.doel_ent[weg]
    assert set(np.unique(types)) == {BELT, INSERTER}


def test_b002_laat_precies_een_gat_per_wereld():
    """De hele bestaansreden van B.002: één gat, maar niet overal hetzelfde."""
    env = _b002()
    env.reset()
    leeg = (env.sim.ent[:, RIJ_VAST, BELT_X.start:BELT_X.stop] == 0).sum(axis=1)
    assert (leeg == 1).all(), f"verwacht 1 gat per wereld, kreeg {set(leeg)}"


def test_b002_gat_ligt_waar_gat_x_zegt():
    """Als `gat_x` en het bord uiteenlopen, meet elke analyse erna onzin."""
    env = _b002()
    env.reset()
    rijen = np.arange(env.sim.N)
    assert (env.sim.ent[rijen, RIJ_VAST, env.gat_x] == 0).all()


def test_b002_gebruikt_alle_beltposities():
    """Zou de trekking vastzitten op één x, dan is dit stilletjes B.001."""
    env = _b002(n=512)
    env.reset()
    assert set(np.unique(env.gat_x)) == set(BELT_X)


def test_b002_trekt_bij_elke_reset_opnieuw():
    """Trekt hij alleen bij het aanmaken, dan memoriseert de agent per wereld
    alsnog een vaste zet -- precies wat deze task moet uitsluiten."""
    env = _b002(n=512)
    env.reset()
    eerste = env.gat_x.copy()
    env.reset()
    assert not np.array_equal(eerste, env.gat_x)


def test_b002_is_oplosbaar_door_het_gat_te_dichten():
    """De end-to-end check: levert de juiste zet in élke wereld reward op?"""
    env = _b002(n=256)
    env.reset()
    a = env.encode(np.full(env.sim.N, 7), env.gat_x,
                   np.full(env.sim.N, BELT), np.ones(env.sim.N, int))

    _, _, _, info = env.step(a)
    assert not info["illegal"].any()
    for _ in range(env.build_steps - 1):
        _, _, _, info = env.step(np.zeros(env.sim.N, int))
    assert (info["produced"] > 0).all()


def test_b002_straft_de_vaste_zet_van_b001_af():
    """Altijd (7,5) spelen -- wat de SC1-policy doet (F11) -- hoort in vijf
    van de zes werelden nul op te leveren."""
    env = _b002(n=512)
    env.reset()
    a = np.full(env.sim.N, env.encode(7, 5, BELT, 1))

    for _ in range(env.build_steps):
        _, _, _, info = env.step(a)
    scoort = info["produced"] > 0
    assert not scoort.all()
    # precies de werelden waar het gat toevallig op de B.001-plek lag
    assert (scoort == (env.gat_x == B001_GAT)).all()


@pytest.mark.parametrize("gap", list(BELT_X))
def test_t1_is_oplosbaar_op_elke_gatpositie(gap):
    """Q9 verschuift het gat over de belt. Als niet elke positie even
    oplosbaar is, meet die meting de task in plaats van de policy."""
    env = TASKS["B.001"](Config(n_envs=2, height=12, width=12,
                                 ore_patch=ORE_PATCH), gap=gap)
    env.reset()
    assert env.sim.ent[0, RIJ_VAST, gap] == 0, f"het gat hoort op x={gap} te zitten"
    assert int((env.sim.ent[0, RIJ_VAST, BELT_X.start:BELT_X.stop] == 0).sum()) == 1

    _, _, _, info = env.step(np.full(env.sim.N, env.encode(RIJ_VAST, gap, BELT, 1)))
    assert not info["illegal"].any()
    for _ in range(env.build_steps - 1):
        _, _, _, info = env.step(np.zeros(env.sim.N, int))
    assert (info["produced"] > 0).all()


# ------------------------------------------------------- de klaar-bonus

def _klaar_env(bonus, gap=B001_GAT, n=2):
    return TASKS["B.001"](Config(n_envs=n, height=12, width=12,
                                 ore_patch=ORE_PATCH), gap=gap,
                          klaar_bonus=bonus)


def _speel(env, klaar_in_beurt=None):
    """Vul het gat in beurt 1 en zeg eventueel in beurt `klaar_in_beurt` klaar."""
    env.reset()
    vul = int(env.encode(RIJ_VAST, B001_GAT, BELT, 1))
    beloning = np.zeros(env.sim.N, np.float32)
    for beurt in range(1, env.build_steps + 1):
        if beurt == 1:
            a = np.full(env.sim.N, vul)
        elif beurt == klaar_in_beurt:
            a = np.full(env.sim.N, KLAAR)
        else:
            a = np.zeros(env.sim.N, np.int64)      # niets doen
        _, r, _, info = env.step(a)
        beloning += r
    return beloning, info


def test_klaar_bonus_staat_default_uit():
    """Elke run van vóór 2026-08-07 is zonder bonus gemeten; de default mag
    die metingen niet met terugwerkende kracht veranderen."""
    zonder, _ = _speel(_klaar_env(0.0), klaar_in_beurt=2)
    nooit, _ = _speel(_klaar_env(0.0), klaar_in_beurt=None)
    assert np.allclose(zonder, nooit)


def test_klaar_bonus_is_hoger_naarmate_hij_vroeger_stopt():
    """Koens eis: eerder klaar zeggen hoort meer waard te zijn dan vijf
    beurten rommel rondzetten."""
    vroeg, _ = _speel(_klaar_env(3.0), klaar_in_beurt=2)
    laat, _ = _speel(_klaar_env(3.0), klaar_in_beurt=5)
    nooit, _ = _speel(_klaar_env(3.0), klaar_in_beurt=None)
    assert (vroeg > laat).all() and (laat > nooit).all()

    # De uitbetaling is genormaliseerd op wat de task minimaal vraagt: op
    # B.001 is dat één zet, dus klaar in beurt 2 is optimaal en levert de
    # VOLLE bonus. Zonder die normalisatie zou een task met twee juiste
    # zetten structureel minder kunnen verdienen (DEC-24).
    env = _klaar_env(3.0)
    assert np.allclose(vroeg - nooit, 3.0, atol=1e-4), "optimaal = volle bonus"


def test_klaar_in_de_laatste_beurt_levert_niets_op():
    """Anders is het gratis geld voor gedrag dat niets verandert."""
    laatste, _ = _speel(_klaar_env(3.0), klaar_in_beurt=6)
    nooit, _ = _speel(_klaar_env(3.0), klaar_in_beurt=None)
    assert np.allclose(laatste, nooit)


def test_geen_bonus_zonder_productie():
    """**De voorwaarde die dit ongevaarlijk maakt.** Zonder deze test is de
    bonus een vluchtroute: op een task met een vloer van 1 % levert gokken
    ~0,3 punt op, en een onvoorwaardelijke bonus van 2,4 zou dan
    aantrekkelijker zijn dan proberen -- de agent leert meteen klaar zeggen
    en raakt de task nooit meer aan."""
    env = _klaar_env(3.0)
    env.reset()
    beloning = np.zeros(env.sim.N, np.float32)
    for beurt in range(1, env.build_steps + 1):
        a = np.full(env.sim.N, KLAAR if beurt == 1 else NOOP)
        _, r, _, info = env.step(a)
        beloning += r
    assert not (info["produced"] > 0).any(), "het gat hoort nog open te staan"
    assert np.allclose(beloning, 0.0), "klaar zeggen zonder resultaat is 0 waard"


def test_klaar_beurt_wordt_bijgehouden():
    """De metriek waar het experiment op stuurt; zonder dit meet een
    klaar-bonus-run zijn eigen doel niet."""
    _, info = _speel(_klaar_env(3.0), klaar_in_beurt=3)
    assert (info["klaar_beurt"] == 3).all()
    _, info = _speel(_klaar_env(3.0), klaar_in_beurt=None)
    assert (info["klaar_beurt"] == 0).all()


def test_na_klaar_kan_hij_niets_meer_fout_doen():
    """Klaar zeggen schakelt élke verdere zet uit, ook illegale. Dat is de
    bedoeling (N16), maar het maakt `illegal_rate` wel afhankelijk van
    `klaar_rate` -- vandaar `mocht_plaatsen` als noemer."""
    env = _klaar_env(0.0, n=4)
    env.reset()
    illegaal = int(env.encode(RIJ_VAST, 1, BELT, 1))     # de drill staat daar

    _, _, _, info = env.step(np.full(4, illegaal))
    assert info["illegal"].all() and info["mocht_plaatsen"].all()

    env.step(np.full(4, KLAAR))
    _, r, _, info = env.step(np.full(4, illegaal))
    assert not info["illegal"].any(), "na klaar hoort een zet genegeerd te worden"
    assert not info["mocht_plaatsen"].any(), "en die wereld telt niet meer mee"


# ------------------------------------------- B.004: de plaatketen op coal

def _b004(n=256):
    env = TASKS["B.004"](Config(n_envs=n, height=12, width=12,
                                ore_patch=ORE_PATCH, seed=0))
    env.reset()
    return env


def test_b004_geeft_alleen_inserters_in_het_palette():
    """Alles staat er behalve de twee inserters; er valt niets anders te
    kiezen dan waar en welke kant op."""
    assert _b004(n=4).palette == frozenset({INSERTER})


def test_b004_laat_precies_twee_inserters_weg():
    env = _b004()
    n = np.arange(env.sim.N)[:, None]
    staat = env.sim.ent[n, env.doel_y, env.doel_x]
    weg = (staat != env.doel_ent) & env.doel_geldig
    assert (weg.sum(axis=1) == 2).all(), f"aantallen: {np.unique(weg.sum(axis=1))}"
    assert (env.doel_ent[weg] == INSERTER).all(), "alleen inserters ontbreken"


def test_b004_heeft_een_coal_bron_die_niet_leegraakt():
    """**De aanname waar de task op rust.** Zonder brandstof staat de furnace
    stil en is de task onoplosbaar; met een gewone kist raakt hij leeg en valt
    hij halverwege stil. Beide zouden lijken op 'de agent leert het niet'."""
    from factosim.sim import COAL
    env = _b004()
    assert (env.sim.chest_bron == COAL).sum(axis=(1, 2)).min() == 1, (
        "elke wereld hoort precies één coal-bron te hebben")


def test_b004_valt_stil_zonder_brandstof():
    """Tegenproef: haal de bron weg en de scripted oplossing levert niets."""
    from factosim.agents import ScriptedAgent
    env = _b004(n=64)
    env.sim.chest_bron[:] = 0            # bron leeghalen ná de prebuild
    obs = env.observe()
    agent = ScriptedAgent(env)
    for _ in range(env.build_steps):
        obs, _, _, info = env.step(agent.act(obs))
    assert not (info["produced"] > 0).any(), "hij smelt zonder coal"


def test_b004_gebruikt_beide_uitgangen():
    """De platen verlaten de furnace naar oost of naar noord. Zonder die
    variatie staat de tweede inserter altijd dezelfde kant op en leert de
    agent een draaiing in plaats van een aansluiting."""
    env = _b004()
    soorten = np.unique(env.uitgang)
    assert len(soorten) == 2, f"maar één uitgang in gebruik: {soorten}"
    for s in soorten:
        assert (env.uitgang == s).sum() > 20, "sterk scheve verdeling"


def test_b004_de_scripted_oplossing_produceert_platen():
    """Plafond-check: is de task überhaupt oplosbaar, en met welk item?"""
    from factosim.agents import ScriptedAgent
    from factosim.sim import PLATE
    env = _b004(n=64)
    assert env.target == PLATE, "B.004 mikt op platen, niet op erts"
    obs = env.observe()
    agent = ScriptedAgent(env)
    for _ in range(env.build_steps):
        obs, _, _, info = env.step(agent.act(obs))
    assert (info["produced"] > 0).all(), (
        f"{(info['produced'] == 0).sum()} van de {env.sim.N} werelden faalt")


def test_klaar_bonus_is_genormaliseerd_op_het_aantal_zetten():
    """**De reden dat `min_zetten` bestaat.** B.004 vraagt twee zetten, dus
    de vroegst mogelijke `klaar` is beurt 3 -- niet beurt 2. Met een noemer
    die op beurt 1 ijkt zou die task maximaal 1,8 kunnen verdienen tegen 2,4
    op B.001, en bij vijf zetten helemaal niets. De prikkel hoort te zijn
    "stop zodra je klaar bent", niet "stop vroeg in absolute zin"."""
    from factosim.agents import ScriptedAgent
    env = TASKS["B.004"](Config(n_envs=64, height=12, width=12,
                                ore_patch=ORE_PATCH, seed=0), klaar_bonus=3.0)
    obs = env.reset()
    assert (env.min_zetten == 2).all(), "B.004 hoort twee zetten te vragen"

    # scripted bouwt in beurt 1 en 2, wij zeggen klaar in beurt 3
    agent = ScriptedAgent(env)
    beloning = np.zeros(env.sim.N, np.float32)
    for beurt in range(1, env.build_steps + 1):
        a = agent.act(obs) if beurt <= 2 else np.full(env.sim.N, KLAAR)
        obs, r, _, info = env.step(a)
        beloning += r
    assert (info["klaar_beurt"] == 3).all()
    assert (info["produced"] > 0).all(), "de keten hoort te draaien"

    # zelfde run maar zonder klaar zeggen: het verschil is de volle bonus
    env2 = TASKS["B.004"](Config(n_envs=64, height=12, width=12,
                                 ore_patch=ORE_PATCH, seed=0), klaar_bonus=3.0)
    obs = env2.reset()
    agent2 = ScriptedAgent(env2)
    zonder = np.zeros(env2.sim.N, np.float32)
    for beurt in range(1, env2.build_steps + 1):
        a = agent2.act(obs) if beurt <= 2 else np.zeros(env2.sim.N, np.int64)
        obs, r, _, _ = env2.step(a)
        zonder += r
    assert np.allclose(beloning - zonder, 3.0, atol=1e-3), (
        f"optimaal stoppen levert {(beloning - zonder).mean():.2f} in plaats "
        f"van de volle 3,0")


def test_te_vroeg_klaar_levert_niets_op():
    """Te vroeg stoppen is fout, niet zuinig: de keten is dan niet af. De
    clip op 1,0 zorgt dat een halve keten er ook niet extra voor beloond
    wordt als hij toevallig toch iets produceert."""
    from factosim.agents import ScriptedAgent
    env = TASKS["B.004"](Config(n_envs=64, height=12, width=12,
                                ore_patch=ORE_PATCH, seed=0), klaar_bonus=3.0)
    obs = env.reset()
    agent = ScriptedAgent(env)
    beloning = np.zeros(env.sim.N, np.float32)
    for beurt in range(1, env.build_steps + 1):
        # één inserter plaatsen en dan meteen klaar zeggen
        a = agent.act(obs) if beurt == 1 else np.full(env.sim.N, KLAAR)
        obs, r, _, info = env.step(a)
        beloning += r
    assert (info["klaar_beurt"] == 2).all()
    assert not (info["produced"] > 0).any(), "een halve keten hoort niets op te leveren"
    assert np.allclose(beloning, 0.0, atol=1e-6)


def test_doelkanaal_wijst_de_verzamelkist_aan():
    """Welke kist is de bestemming? Zonder dit gaat de agent zoeken: op C.002
    lukte een rechte lijn in 89% van de werelden en vier rijen verschil in
    13% (F41)."""
    from factosim.sim import CHEST
    env = FactoEnv(Config(n_envs=1, height=12, width=12, ore_patch=(2, 1, 2, 2)))
    env.reset()
    env.sim.place([0], [5], [7], [CHEST], [0])
    kanaal = env.observe()[0, env.k_doel]
    assert kanaal[5, 7] == 1.0
    assert kanaal.sum() == 1.0, "precies één cel"


def test_doelkanaal_negeert_een_bronkist():
    """Een bron-kist levert juist aan -- de coal-toevoer van B.004 -- en is
    het tegenovergestelde van een bestemming."""
    from factosim.sim import CHEST, COAL
    env = FactoEnv(Config(n_envs=1, height=12, width=12, ore_patch=(2, 1, 2, 2)))
    env.reset()
    env.sim.place([0], [5], [7], [CHEST], [0])     # doel
    env.sim.place([0], [8], [3], [CHEST], [0])     # bron
    env.sim.chest_bron[0, 8, 3] = COAL
    kanaal = env.observe()[0, env.k_doel]
    assert kanaal[5, 7] == 1.0
    assert kanaal[8, 3] == 0.0, "een bron-kist is geen doel"
