"""De twee kanalen met de relatieve richting naar de doelkist.

Een actie-logit van de conv-head kijkt met `head_dilations=[]` drie tegels
ver. Gemeten met `ScriptedAgent` ligt de kist bij een keten van 3 tegels in
33 % van de zetten buiten dat bereik, bij 4 tegels 50 % en bij 6 tegels 67 %.
Dilations verhelpen dat tot 12x12, maar het bereik moet dan meegroeien met het
bord; deze kanalen niet -- één getal per cel, ongeacht bordgrootte.

De dragende eigenschap is **translatie-invariantie**: schuif de hele opstelling
op en de kanalen schuiven exact mee. Dat is precies het verschil met een
positiekanaal, en het is de eigenschap waarvoor de conv-kop boven Linear
gekozen is.
"""
import numpy as np
import torch

from factosim.env import FactoEnv
from factosim.sim import Config, CHEST, COAL, DRILL
from factosim.train.migrate import migreer_naar_nu, migreer_v5_naar_v6


def _env(n=1, h=12, w=12):
    env = FactoEnv(Config(n_envs=n, height=h, width=w, ore_patch=(2, 1, 2, 2)))
    env.reset()
    return env


def test_kanalen_staan_waar_de_index_zegt():
    env = _env()
    assert env.n_channels == 23
    assert (env.k_doel, env.k_doel_dy, env.k_doel_dx) == (20, 21, 22)
    assert env.k_doel_dx == env.n_channels - 1


def test_richting_wijst_naar_de_kist():
    env = _env()
    env.sim.place([0], [5], [7], [CHEST], [0])
    o = env.observe()[0]
    # vanaf (2,3): 3 omlaag, 4 naar rechts, gedeeld door 12
    assert o[env.k_doel_dy, 2, 3] == np.float32(3 / 12)
    assert o[env.k_doel_dx, 2, 3] == np.float32(4 / 12)
    # links/boven de kist wordt het negatief
    assert o[env.k_doel_dy, 9, 9] == np.float32(-4 / 12)
    assert o[env.k_doel_dx, 9, 9] == np.float32(-2 / 12)
    # op de kist zelf nul
    assert o[env.k_doel_dy, 5, 7] == 0.0 and o[env.k_doel_dx, 5, 7] == 0.0
    assert np.abs(o[env.k_doel_dy]).max() <= 1.0
    assert np.abs(o[env.k_doel_dx]).max() <= 1.0


def test_zonder_doelkist_zijn_beide_kanalen_nul():
    """Zonder deze uitzondering wijst `argmax` op een lege rij cel 0 aan, en
    dan suggereren de kanalen een richting die nergens heen gaat."""
    env = _env()
    o = env.observe()[0]
    assert not (env.sim.ent == CHEST).any()
    assert (o[env.k_doel_dy] == 0).all() and (o[env.k_doel_dx] == 0).all()


def test_bronkist_telt_niet_als_doel():
    """Dezelfde regel als bij `k_doel`: een bron-kist levert juist aan."""
    env = _env()
    env.sim.place([0], [8], [3], [CHEST], [0])
    env.sim.chest_bron[0, 8, 3] = COAL
    o = env.observe()[0]
    assert (o[env.k_doel] == 0).all()
    assert (o[env.k_doel_dy] == 0).all() and (o[env.k_doel_dx] == 0).all()


def test_richting_is_translatie_invariant():
    """DE eigenschap die dit onderscheidt van een positiekanaal.

    Schuif drill en kist samen één tegel op; de richtingkanalen horen exact
    mee te schuiven. Bij een absoluut positiekanaal zou de inhoud veranderen,
    en dan kan de conv-kop zijn gewichten niet meer over cellen delen.
    """
    a, b = _env(), _env()
    a.sim.place([0], [2], [2], [CHEST], [0])
    b.sim.place([0], [3], [3], [CHEST], [0])      # één omlaag, één naar rechts
    oa, ob = a.observe()[0], b.observe()[0]
    for k in (a.k_doel_dy, a.k_doel_dx):
        # het venster (0..10, 0..10) van a hoort gelijk te zijn aan
        # (1..11, 1..11) van b
        assert np.allclose(oa[k, :11, :11], ob[k, 1:, 1:]), f"kanaal {k}"


def test_werkt_per_wereld_apart():
    """Elke wereld heeft zijn eigen kist; de kanalen mogen niet lekken."""
    env = _env(n=3)
    for i, (y, x) in enumerate([(1, 1), (5, 5), (10, 9)]):
        env.sim.place([i], [y], [x], [CHEST], [0])
    o = env.observe()
    for i, (y, x) in enumerate([(1, 1), (5, 5), (10, 9)]):
        assert o[i, env.k_doel_dy, y, x] == 0.0
        assert o[i, env.k_doel_dx, y, x] == 0.0
        assert o[i, env.k_doel_dy, 0, 0] == np.float32(y / 12)


def test_schaal_hangt_van_de_bordmaat_af():
    """Gedeeld door H en W, dus [-1, 1] op elk bord."""
    for h, w in ((8, 8), (12, 12), (16, 10)):
        env = _env(h=h, w=w)
        env.sim.place([0], [h - 1], [w - 1], [CHEST], [0])
        o = env.observe()[0]
        assert o[env.k_doel_dy, 0, 0] == np.float32((h - 1) / h)
        assert o[env.k_doel_dx, 0, 0] == np.float32((w - 1) / w)


def test_migratie_v5_naar_v6_zet_de_kanalen_op_nul():
    w = torch.randn(32, 21, 3, 3)
    sd, _ = migreer_v5_naar_v6({"body.0.weight": w})
    nieuw = sd["body.0.weight"]
    assert nieuw.shape == (32, 23, 3, 3)
    assert torch.allclose(nieuw[:, 21:], torch.zeros(32, 2, 3, 3))
    assert torch.allclose(nieuw[:, :21], w), "bestaande kanalen ongemoeid"


def test_migratieketen_brengt_elk_oud_checkpoint_op_23():
    for n in (19, 20, 21):
        sd, _ = migreer_naar_nu({"body.0.weight": torch.randn(32, n, 3, 3)})
        assert sd["body.0.weight"].shape[1] == 23, f"vanaf {n} kanalen"
    # al bij: ongemoeid laten
    w = torch.randn(32, 23, 3, 3)
    sd, _ = migreer_naar_nu({"body.0.weight": w})
    assert torch.allclose(sd["body.0.weight"], w)


def test_migratie_neemt_de_optimizer_mee():
    """Zonder dit breekt `--resume` op een shape-mismatch."""
    opt = {"state": {0: {"exp_avg": torch.randn(32, 21, 3, 3),
                         "exp_avg_sq": torch.randn(32, 21, 3, 3)}}}
    _, nieuw = migreer_v5_naar_v6({"body.0.weight": torch.randn(32, 21, 3, 3)}, opt)
    for s in ("exp_avg", "exp_avg_sq"):
        assert nieuw["state"][0][s].shape == (32, 23, 3, 3)
