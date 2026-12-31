"""Invarianten uit het review van 2026-08-10.

Elk van deze is een claim die het review verifieerde en die zonder test
stilletjes kan breken. De bochttests stonden tot nu toe alleen in een
scratchpad-scriptje; een wijziging aan `sim.py` had ze ongemerkt kapot kunnen
maken terwijl de hele H-ladder erop leunt.
"""
import numpy as np

from factosim.agents import ScriptedAgent
from factosim.sim import (Config, FactoSim, BELT, CHEST, COAL, DRILL,
                          INSERTER, ORE)
from factosim.env import FactoEnv, NOOP, KLAAR
from factosim.tasks import ORE_PATCH, TASKS
from factosim.train.ppo import bereik, receptief_veld

NOORD, OOST, ZUID, WEST = 0, 1, 2, 3


# ------------------------------------------------- receptief veld (§2.1)

def test_bereik_per_dilatie():
    """Het getal dat bepaalt of een actie-logit het doel kán zien.

    Alle G- en H-runs draaiden met `head_dilations=[]`, dus bereik 3 op een
    bord van 12. Dat is geen bug maar het moet wel meetbaar blijven.
    """
    assert (receptief_veld(()), bereik(())) == (7, 3)
    assert (receptief_veld((2, 4)), bereik((2, 4))) == (19, 9)
    assert (receptief_veld((2, 4, 8)), bereik((2, 4, 8))) == (35, 17)


# ------------------------------------------------- observatie (§2.1)

def test_obs_bevat_start_en_doel():
    """Start én doel zitten al in de observatie -- het is geen
    observatieprobleem, dus voeg hier geen kanalen toe."""
    env = FactoEnv(Config(n_envs=1, height=12, width=12, ore_patch=(2, 1, 2, 2)))
    env.reset()
    env.sim.place([0], [1], [1], [DRILL], [OOST])     # uitvoer op (2,4)
    env.sim.place([0], [5], [7], [CHEST], [0])        # het doel
    obs = env.observe()
    assert obs[0, env.k_uitvoer, 2, 4] == 1.0, "waar de drill neerlegt"
    assert obs[0, env.k_uitvoer].sum() == 1.0
    assert obs[0, env.k_doel, 5, 7] == 1.0, "waar het heen moet"
    assert obs[0, env.k_doel].sum() == 1.0


def test_bronkist_telt_niet_als_doel():
    """Een bron-kist levert juist aan (de coal-toevoer van B.004) en is het
    tegenovergestelde van een bestemming."""
    env = FactoEnv(Config(n_envs=1, height=12, width=12, ore_patch=(2, 1, 2, 2)))
    env.reset()
    env.sim.place([0], [5], [7], [CHEST], [0])
    env.sim.place([0], [8], [3], [CHEST], [0])
    env.sim.chest_bron[0, 8, 3] = COAL
    kanaal = env.observe()[0, env.k_doel]
    assert kanaal[5, 7] == 1.0 and kanaal[8, 3] == 0.0


# ------------------------------------------------- beslisboom (§1.2)

def test_masker_laat_vier_of_nul_bouwacties_over():
    """De verdeling is STRIKT binair: 4 bouwacties of 0, nooit iets ertussen.

    Dat is waarom `frac_nonzero` en de entropie op deze ladder tellingen zijn
    en geen schalen -- de gemiddelden in het review (4,00 / 3,10 / 2,38) zijn
    puur de mengverhouding van levende en dode werelden.
    """
    env = TASKS["H.001"](Config(n_envs=256, height=12, width=12,
                                ore_patch=ORE_PATCH, seed=0),
                         dyn_masker=True, frontier=True, instroom=True)
    obs = env.reset()
    rng = np.random.default_rng(0)
    gezien = set()
    for _ in range(env.build_steps):
        n_bouw = env.geldige_acties().sum(axis=1) - 2      # noop/klaar eraf
        gezien.update(int(v) for v in np.unique(n_bouw))
        obs, _, _, _ = env.step(env.random_actions(rng))
    assert gezien <= {0, 4}, f"verwacht 0 of 4 bouwacties, zag {sorted(gezien)}"


def test_noop_en_klaar_altijd_geldig():
    """Anders trekt `Categorical` uit een lege verdeling en krijg je NaN."""
    env = TASKS["H.001"](Config(n_envs=64, height=12, width=12,
                                ore_patch=ORE_PATCH, seed=0),
                         dyn_masker=True, frontier=True, instroom=True)
    env.reset()
    env.sim.ent[:] = BELT                       # alles vol: nul bouwacties
    env.sim._refresh_targets()
    geldig = env.geldige_acties()
    assert geldig[:, NOOP].all() and geldig[:, KLAAR].all()
    assert geldig.sum(axis=1).min() == 2


# ------------------------------------------------- bochten (H-LADDER §3.1)

def _keten(plan, ticks=900, ore=(4, 1, 2, 2)):
    sim = FactoSim(Config(n_envs=1, height=12, width=12, ore_patch=ore))
    sim.reset()
    for (y, x, e, d) in plan:
        assert sim.place([0], [y], [x], [e], [d])[0], f"plaatsing ({y},{x}) geweigerd"
    sim.step(ticks)
    return int(sim.chest[0, ORE])


def test_belt_draagt_door_een_bocht_van_90_graden():
    """Een bocht is gewoon 'een belt met een andere richting op de volgende
    cel' -- er is geen apart bochtmechanisme. De hele H-ladder leunt hierop."""
    assert _keten([(4, 1, DRILL, OOST), (5, 4, BELT, OOST), (5, 5, BELT, ZUID),
                   (6, 5, BELT, ZUID), (7, 5, BELT, OOST), (7, 6, BELT, OOST),
                   (7, 7, INSERTER, OOST), (7, 8, CHEST, OOST)]) > 0


def test_belt_draagt_door_een_u_bocht_van_180_graden():
    """Het zwaarste geval uit H-LADDER.md §4: om de drill heen."""
    assert _keten([(4, 1, DRILL, OOST), (5, 4, BELT, OOST), (5, 5, BELT, NOORD),
                   (4, 5, BELT, NOORD), (3, 5, BELT, WEST), (3, 4, BELT, WEST),
                   (3, 3, BELT, WEST), (3, 2, INSERTER, WEST),
                   (3, 1, CHEST, WEST)]) > 0


def test_inserter_moet_meedraaien_met_de_laatste_belt():
    """Dé stille fout van de H-ladder: `place()` accepteert een verkeerd
    gedraaide inserter, de render ziet er goed uit, en de kist blijft leeg."""
    romp = [(4, 1, DRILL, OOST), (5, 4, BELT, OOST), (5, 5, BELT, ZUID),
            (6, 5, BELT, ZUID), (7, 5, BELT, ZUID)]
    fout = _keten(romp + [(8, 5, INSERTER, OOST), (8, 6, CHEST, OOST)])
    goed = _keten(romp + [(8, 5, INSERTER, ZUID), (9, 5, CHEST, ZUID)])
    assert fout == 0, "inserter in de drillrichting hoort niets op te leveren"
    assert goed > 0, "inserter in de richting van de laatste belt hoort te werken"


# ------------------------------------------------- plafond (§1.1)

def test_scripted_haalt_alle_twaalf_patronen_ook_met_maskers():
    """Het openstaande todo-punt 'is de noordbocht wel bereikbaar?' -- ja."""
    for kw in ({}, dict(dyn_masker=True, frontier=True, instroom=True)):
        env = TASKS["H.001"](Config(n_envs=512, height=12, width=12,
                                    ore_patch=ORE_PATCH, seed=42), **kw)
        obs, agent = env.reset(), ScriptedAgent(env)
        for _ in range(env.build_steps):
            obs, _, _, info = env.step(agent.act(obs))
        for r in range(4):
            for o in (-1, 0, 1):
                k = (env.richting == r) & (env.offset == o)
                assert (info["produced"][k] > 0).all(), \
                    f"richting {r}, offset {o:+d} faalt met {kw}"


# ------------------------------------------------- lr-anneal (§2.7)

def test_resume_laat_de_lr_niet_terugspringen():
    """Bij een vervolg dooft de lr uit over het schema van de EERSTE run.

    Zonder dit herrekent `--resume` het schema over het nieuwe totaal: run 1
    eindigt op ~0 en run 2 begint weer op 1,88e-4. Dan is "1M + 3M" iets
    anders dan "4M in één keer", en vergelijk je twee takken met verschillende
    lr-curves — precies wat de koud/warm-vergelijking van 2026-08-09 onzuiver
    maakte.
    """
    from factosim.train.ppo import PPOConfig, train

    lrs = []
    def vang(m):
        lrs.append(m["lr"])

    env = TASKS["G.001"](Config(n_envs=32, height=12, width=12,
                                ore_patch=ORE_PATCH, seed=0),
                         dyn_masker=True, frontier=True, instroom=True)
    cfg = PPOConfig(total_steps=32 * 6 * 4, conv_head=True, policy_seed=0)
    _, _, eind = train(env, cfg, device="cpu", on_iteration=vang)
    assert eind["anneal_over"] == cfg.total_steps
    eerste_eind = lrs[-1]

    # vervolg naar een hoger totaal, met het schema van de eerste run
    lrs.clear()
    cfg2 = PPOConfig(total_steps=cfg.total_steps * 3, conv_head=True,
                     policy_seed=0)
    train(env, cfg2, device="cpu", on_iteration=vang,
          opt_state=eind["optimizer"], start_step=eind["steps_done"],
          anneal_over=eind["anneal_over"])
    assert lrs[0] <= eerste_eind + 1e-9, (
        f"lr sprong van {eerste_eind:.2e} naar {lrs[0]:.2e} bij het vervolg")
    # ZONDER deze twee bevestigt de test een dode run als geslaagd: als het
    # oude schema al op 0 stond is `0 <= 0` waar, en dan traint het vervolg
    # miljoenen steps met lr 0 zonder dat iets het meldt. Precies zo werd de
    # koud/warm-vergelijking van 2026-08-09 onzuiver.
    assert lrs[0] > 0, "vervolg traint met lr 0 -- dat is geen training"
    assert lrs[-1] > 0, "lr klemde onderweg op 0"


def test_genormaliseerde_entropie_wordt_gelogd():
    """`entropy` alleen vergelijkt appels met peren: een beurt heeft óf 6 óf 2
    geldige acties, en die mengverhouding hangt af van hoe snel de policy
    klaar of dood is (§2.2)."""
    import numpy as np
    from factosim.train.ppo import PPOConfig, train

    rijen = []
    env = TASKS["H.001"](Config(n_envs=32, height=12, width=12,
                                ore_patch=ORE_PATCH, seed=0),
                         dyn_masker=True, frontier=True, instroom=True)
    cfg = PPOConfig(total_steps=32 * 8 * 3, conv_head=True, policy_seed=0)
    train(env, cfg, device="cpu", on_iteration=rijen.append)
    for m in rijen:
        assert "entropy_norm" in m and "n_geldig" in m
        assert 2.0 <= m["n_geldig"] <= 6.0, m["n_geldig"]
        assert 0.0 <= m["entropy_norm"] <= 1.05, m["entropy_norm"]


def test_anneal_over_maakt_verlengen_exact_gelijk():
    """Met `--anneal-over` op het EINDtotaal is 1M+3M identiek aan 4M.

    Dit is de schone route: de eis staat expliciet in plaats van afgeleid uit
    wat er toevallig in het eerste checkpoint stond.
    """
    from factosim.train.ppo import PPOConfig, train

    def draai(total, start=0, opt=None, over=None):
        lrs = []
        env = TASKS["G.001"](Config(n_envs=32, height=12, width=12,
                                    ore_patch=ORE_PATCH, seed=0),
                             dyn_masker=True, frontier=True, instroom=True)
        cfg = PPOConfig(total_steps=total, conv_head=True, policy_seed=0)
        _, _, eind = train(env, cfg, device="cpu",
                           on_iteration=lambda m: lrs.append(m["lr"]),
                           opt_state=opt, start_step=start, anneal_over=over)
        return lrs, eind

    stap = 32 * 6
    heel, _ = draai(stap * 8, over=stap * 8)
    deel1, eind1 = draai(stap * 4, over=stap * 8)
    deel2, _ = draai(stap * 8, start=eind1["steps_done"],
                     opt=eind1["optimizer"], over=stap * 8)

    samen = deel1 + deel2
    assert len(samen) == len(heel)
    assert np.allclose(samen, heel, atol=1e-12), \
        "1M+3M levert een andere lr-curve dan 4M in één keer"
    assert deel1[-1] > 0, "run 1 hoort niet op lr 0 te eindigen"


def test_verlengen_voorbij_het_schema_traint_nog():
    """Vangnet: wie tóch verder verlengt dan gepland krijgt een constante lr,
    geen nul. Zonder dit faalt een resume stil — hij draait, maar leert niets."""
    from factosim.train.ppo import PPOConfig, train

    env = TASKS["G.001"](Config(n_envs=32, height=12, width=12,
                                ore_patch=ORE_PATCH, seed=0),
                         dyn_masker=True, frontier=True, instroom=True)
    stap = 32 * 6
    cfg1 = PPOConfig(total_steps=stap * 3, conv_head=True, policy_seed=0)
    _, _, eind = train(env, cfg1, device="cpu", on_iteration=lambda m: None)

    lrs = []
    cfg2 = PPOConfig(total_steps=stap * 9, conv_head=True, policy_seed=0)
    train(env, cfg2, device="cpu", on_iteration=lambda m: lrs.append(m["lr"]),
          opt_state=eind["optimizer"], start_step=eind["steps_done"],
          anneal_over=eind["anneal_over"])
    assert min(lrs) > 0, f"lr klemde op {min(lrs)} bij verlengen voorbij het schema"
    assert max(lrs) <= cfg2.lr * 0.05 + 1e-12, "de terugval hoort de ondergrens te zijn"
