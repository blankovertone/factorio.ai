"""Invarianten van de v1 -> v2 checkpoint-migratie.

Torch staat niet op elke machine, dus dit bestand test alleen de
actie-afbeelding -- pure numpy. Dat is ook waar het mis kan gaan: de
gewichtsoperatie is mechanisch zodra de afbeelding klopt, maar een fout in
de afbeelding legt getrainde gewichten op de verkeerde actie en dat merk je
pas als een gemigreerde policy onzin doet.
"""

import numpy as np
import pytest

from factosim.env import (EERSTE_PLAATSING, GERICHT, KLAAR, NOOP, ONGERICHT,
                          FactoEnv)
from factosim.sim import BELT, CHEST, Config, DRILL, FURNACE
from factosim.train.migrate import (V1_N_PLACEABLE, actie_bronnen,
                                    controleer_map, v1_n_actions)


def make_env(h=12, w=12):
    return FactoEnv(Config(n_envs=1, height=h, width=w, ore_patch=(7, 1, 2, 2)))


def v1_actie(env, y, x, ent, d):
    """De bevroren v1-formule, hier expres met de hand uitgeschreven -- als
    migrate.py hem verkeerd afleidt, moet deze test dat zien."""
    from factosim.train.migrate import V1_PLACEABLE
    cel = y * env.cfg.width + x
    return 1 + (cel * V1_N_PLACEABLE + V1_PLACEABLE.index(ent)) * 4 + d


# ---------------------------------------------------------- dekking

def test_elke_v1_actie_komt_precies_een_keer_voor():
    """De sterkste invariant: geen gewicht gaat verloren en geen enkele
    v1-rij wordt dubbel gebruikt."""
    env = make_env()
    assert controleer_map(env) is True


@pytest.mark.parametrize("h,w", [(12, 12), (6, 7), (5, 5)])
def test_dekking_geldt_op_elk_bord(h, w):
    assert controleer_map(make_env(h, w)) is True


def test_aantallen_kloppen_met_de_twee_formaten():
    env = make_env()
    assert v1_n_actions(12, 12) == 3457
    assert env.n_actions == 2162


# ----------------------------------------------------------- inhoud

def test_noop_blijft_noop_en_klaar_heeft_geen_bron():
    env = make_env()
    bron = actie_bronnen(env)
    assert list(bron[NOOP]) == [0, -1, -1, -1]
    assert (bron[KLAAR] == -1).all(), "de klaar-actie bestond niet in v1"


def test_gerichte_actie_heeft_precies_een_bron_en_die_klopt():
    env = make_env()
    bron = actie_bronnen(env)
    for ent in GERICHT:
        for d in range(4):
            a2 = int(env.encode(7, 5, ent, d))
            idx = bron[a2][bron[a2] >= 0]
            assert len(idx) == 1
            assert int(idx[0]) == v1_actie(env, 7, 5, ent, d)


def test_ongerichte_actie_bundelt_precies_de_vier_richtingen():
    """Die vier deden in v1 exact hetzelfde (N14); ze horen samen op één
    v2-actie te landen."""
    env = make_env()
    bron = actie_bronnen(env)
    for ent in ONGERICHT:
        a2 = int(env.encode(3, 4, ent))
        idx = sorted(int(i) for i in bron[a2][bron[a2] >= 0])
        assert len(idx) == 4
        assert idx == sorted(v1_actie(env, 3, 4, ent, d) for d in range(4))


def test_bron_verwijst_altijd_binnen_de_v1_actieruimte():
    env = make_env()
    bron = actie_bronnen(env)
    geldig = bron[bron >= 0]
    assert geldig.min() >= 0
    assert geldig.max() < v1_n_actions(12, 12)


def test_verschillende_cellen_krijgen_verschillende_bronnen():
    """Een off-by-one in de celberekening zou hier zichtbaar worden."""
    env = make_env()
    bron = actie_bronnen(env)
    a1 = int(env.encode(7, 5, BELT, 1))
    a2 = int(env.encode(7, 6, BELT, 1))
    assert bron[a1, 0] != bron[a2, 0]
    assert bron[a2, 0] - bron[a1, 0] == V1_N_PLACEABLE * 4


# ------------------------------------------------------ v3 -> v4 (COAL erbij)

def test_v3_naar_v4_zet_het_nieuwe_kanaal_op_nul():
    """COAL maakte er een observatiekanaal bij (DEC-23). Het netwerk moet zich
    daarna **exact** gedragen zoals daarvoor -- anders is een warm start geen
    warm start maar een verstoring."""
    torch = pytest.importorskip("torch")
    from factosim.train.migrate import COAL_KANAAL, migreer_v3_naar_v4

    oud = {"body.0.weight": torch.randn(32, 19, 3, 3),
           "actor.bias": torch.randn(2162)}
    nieuw, _ = migreer_v3_naar_v4(oud)
    w, w0 = nieuw["body.0.weight"], oud["body.0.weight"]

    assert w.shape == (32, 20, 3, 3)
    assert (w[:, COAL_KANAAL] == 0).all(), "het nieuwe kanaal moet nul zijn"
    assert torch.equal(w[:, :COAL_KANAAL], w0[:, :COAL_KANAAL])
    assert torch.equal(w[:, COAL_KANAAL + 1:], w0[:, COAL_KANAAL:])
    assert torch.equal(nieuw["actor.bias"], oud["actor.bias"]), "rest ongemoeid"


def test_v3_naar_v4_migreert_ook_de_optimizer():
    """Adam houdt per parameter twee tensors bij met dezelfde vorm. Blijven
    die op 19 kanalen staan, dan breekt `--resume` -- of erger, hij laadt half
    en de momenten slaan nergens meer op."""
    torch = pytest.importorskip("torch")
    from factosim.train.migrate import migreer_v3_naar_v4

    opt = {"state": {0: {"exp_avg": torch.randn(32, 19, 3, 3),
                         "exp_avg_sq": torch.rand(32, 19, 3, 3),
                         "step": torch.tensor(100.0)}},
           "param_groups": [{"lr": 1e-4}]}
    _, nieuw = migreer_v3_naar_v4({"body.0.weight": torch.randn(32, 19, 3, 3)}, opt)

    for sleutel in ("exp_avg", "exp_avg_sq"):
        assert nieuw["state"][0][sleutel].shape == (32, 20, 3, 3)
    assert nieuw["state"][0]["step"] == 100.0, "de rest blijft staan"
    assert nieuw["param_groups"] == opt["param_groups"]


def test_v4_checkpoint_blijft_ongemoeid():
    """Twee keer migreren mag geen tweede kanaal toevoegen."""
    torch = pytest.importorskip("torch")
    from factosim.train.migrate import migreer_v3_naar_v4

    al_v4 = {"body.0.weight": torch.randn(32, 20, 3, 3)}
    nieuw, _ = migreer_v3_naar_v4(al_v4)
    assert nieuw["body.0.weight"].shape == (32, 20, 3, 3)


def test_v4_naar_v5_voegt_het_doelkanaal_op_nul_toe():
    """Het nieuwe kanaal komt met gewicht nul binnen, dus het netwerk doet
    direct na de migratie exact wat het daarvoor deed."""
    import torch
    from factosim.train.migrate import DOEL_KANAAL, migreer_v4_naar_v5

    w = torch.randn(32, 20, 3, 3)
    sd, _ = migreer_v4_naar_v5({"body.0.weight": w})
    nieuw = sd["body.0.weight"]
    assert nieuw.shape == (32, 21, 3, 3)
    assert torch.allclose(nieuw[:, DOEL_KANAAL], torch.zeros(32, 3, 3))
    assert torch.allclose(nieuw[:, :DOEL_KANAAL], w)


def test_v4_naar_v5_laat_een_nieuw_checkpoint_ongemoeid():
    import torch
    from factosim.train.migrate import migreer_v4_naar_v5
    w = torch.randn(32, 21, 3, 3)
    sd, _ = migreer_v4_naar_v5({"body.0.weight": w})
    assert torch.allclose(sd["body.0.weight"], w)


def test_migreer_naar_nu_doet_v3_in_een_keer():
    """Een v3-checkpoint (19 kanalen) moet in één aanroep op 23 uitkomen.

    De keten is v3 -> v4 (coal) -> v5 (doelkanaal) -> v6 (doelrichting); wie
    een oud checkpoint laadt hoeft niet te weten van welke generatie het is.
    """
    import torch
    from factosim.train.migrate import migreer_naar_nu
    sd, _ = migreer_naar_nu({"body.0.weight": torch.randn(32, 19, 3, 3)})
    assert sd["body.0.weight"].shape == (32, 23, 3, 3)
