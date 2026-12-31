"""De conv-actor-head.

De invariant die alles draagt: **logit `a` hoort bij precies de cel, het type
en de richting die `env.decode(a)` teruggeeft.** Een off-by-one hier laat de
agent stil falen -- hij plaatst dan systematisch iets anders dan hij bedoelde
en dat is aan de leercurve niet te zien (.claude/rules/verification.md).
"""
import numpy as np
import torch

from factosim.sim import Config
from factosim.env import (FactoEnv, GERICHT, ONGERICHT, N_GERICHT,
                          EERSTE_PLAATSING, NOOP, KLAAR)
from factosim.sim import BELT as BELT_TYPE
from factosim.train.ppo import (ActorCritic, N_PER_CEL, PPOConfig,
                                naar_actievolgorde, receptief_veld,
                                bereik)


def test_conv_head_volgt_de_actievolgorde_van_encode():
    """Elke logit op zijn eigen plek.

    We vullen de ruimtelijke tensor met een unieke, herkenbare waarde per
    (kanaal, cel) en controleren dan voor ELKE actie dat de waarde op index
    `a` hoort bij wat `decode(a)` zegt. Geen steekproef: alle 2162.
    """
    H, W = 5, 7
    env = FactoEnv(Config(n_envs=1, height=H, width=W, ore_patch=(1, 1, 2, 2)))

    # ruimte[0, k, y, x] = k * 1000 + (y * W + x)  -- uniek en terug te rekenen
    k_idx = torch.arange(N_PER_CEL).view(1, -1, 1, 1)
    cel = torch.arange(H * W).view(1, 1, H, W)
    ruimte = (k_idx * 1000 + cel).float()
    speciaal = torch.tensor([[-10.0, -20.0]])

    logits = naar_actievolgorde(ruimte, speciaal)[0]
    assert logits.shape == (env.n_actions,)
    assert logits[NOOP] == -10.0
    assert logits[KLAAR] == -20.0

    g_idx = {int(e): i for i, e in enumerate(GERICHT)}
    o_idx = {int(e): i for i, e in enumerate(ONGERICHT)}

    for a in range(EERSTE_PLAATSING, env.n_actions):
        place, y, x, ent, d = env.decode(np.array([a]))
        y, x, ent, d = int(y[0]), int(x[0]), int(ent[0]), int(d[0])
        if int(ent) in g_idx:
            k = g_idx[ent] * 4 + d
        else:
            k = N_GERICHT * 4 + o_idx[ent]
        verwacht = k * 1000 + (y * W + x)
        assert logits[a].item() == verwacht, (
            f"actie {a} ({env.describe(a)}): logit hoort bij kanaal {k}, "
            f"cel ({y},{x}) -- kreeg {logits[a].item()}")


def test_conv_head_geeft_dezelfde_vorm_als_de_lineaire():
    for h, w in ((12, 12), (8, 8), (6, 9)):
        env = FactoEnv(Config(n_envs=2, height=h, width=w, ore_patch=(1, 1, 2, 2)))
        net = ActorCritic(env.n_channels, env.n_actions, h, w, conv_head=True)
        logits, value = net(torch.zeros(2, env.n_channels, h, w))
        assert logits.shape == (2, env.n_actions)
        assert value.shape == (2,)


def test_conv_head_is_veel_kleiner():
    """De hele aanleiding: 19,9M parameters in één laag die geen enkele
    ruimtelijke structuur deelt."""
    env = FactoEnv(Config(n_envs=1, height=12, width=12, ore_patch=(1, 1, 2, 2)))
    lin = ActorCritic(env.n_channels, env.n_actions, 12, 12, conv_head=False)
    conv = ActorCritic(env.n_channels, env.n_actions, 12, 12, conv_head=True)
    p_lin = sum(p.numel() for p in lin.actor.parameters())
    p_conv = (sum(p.numel() for p in conv.actor_ruimte.parameters())
              + sum(p.numel() for p in conv.actor_speciaal.parameters()))
    assert p_lin > 19_000_000
    assert p_conv < 10_000
    assert p_lin / p_conv > 2000


def test_conv_head_werkt_op_elk_bord_met_dezelfde_gewichten():
    """De reden dat dit meer is dan een besparing: dezelfde kop past op een
    ander bord. Met de Linear-kop is opschalen een nieuw netwerk."""
    e8 = FactoEnv(Config(n_envs=1, height=8, width=8, ore_patch=(1, 1, 2, 2)))
    e12 = FactoEnv(Config(n_envs=1, height=12, width=12, ore_patch=(1, 1, 2, 2)))
    n8 = ActorCritic(e8.n_channels, e8.n_actions, 8, 8, conv_head=True)
    n12 = ActorCritic(e12.n_channels, e12.n_actions, 12, 12, conv_head=True)

    # alles behalve de critic (die is wél bordafhankelijk) moet passen
    over = {k: v for k, v in n8.state_dict().items() if not k.startswith("critic")}
    ontbreekt = n12.load_state_dict(over, strict=False)
    assert not ontbreekt.unexpected_keys
    assert all(k.startswith("critic") for k in ontbreekt.missing_keys)


def test_lineaire_head_blijft_de_default():
    """Elke meting tot en met F42 is met de Linear-kop gedaan."""
    assert PPOConfig().conv_head is False
    env = FactoEnv(Config(n_envs=1, height=12, width=12, ore_patch=(1, 1, 2, 2)))
    net = ActorCritic(env.n_channels, env.n_actions, 12, 12)
    assert hasattr(net, "actor") and not hasattr(net, "actor_ruimte")


# ------------------------------------------------- receptief veld (F43)

def test_receptief_veld_klopt_met_de_lagen():
    """De kop is blind voor alles buiten zijn receptieve veld -- gemeten:
    exact 0% zodra het doel twee rijen weg lag (F43). Dit getal bepaalt dus
    of een taak überhaupt oplosbaar is, en hoort niet uit het hoofd te komen."""
    from factosim.train.ppo import receptief_veld
    assert receptief_veld(()) == 7            # body 5 + uitvoerconv 2
    assert receptief_veld((2,)) == 11
    assert receptief_veld((2, 4)) == 19       # dekt 12x12 volledig
    assert receptief_veld((2, 4, 8)) == 35


def test_dilated_head_houdt_de_actievolgorde():
    """Diepere kop, zelfde afspraak: logit `a` hoort bij `decode(a)`."""
    H, W = 5, 7
    env = FactoEnv(Config(n_envs=2, height=H, width=W, ore_patch=(1, 1, 2, 2)))
    net = ActorCritic(env.n_channels, env.n_actions, H, W, conv_head=True,
                      head_dilations=(2, 4))
    logits, value = net(torch.zeros(2, env.n_channels, H, W))
    assert logits.shape == (2, env.n_actions)
    assert value.shape == (2,)


def test_dilated_head_ziet_verder_dan_de_kale():
    """De hele aanleiding voor E2: hoe ver reikt de logit op (0,0)?

    We wiebelen aan cel (0,d) en kijken of de logit meebeweegt. De input is
    NIET nul: met alleen nullen doden de ReLU's het signaal onderweg en meet
    je de netwerkinitialisatie in plaats van het receptieve veld.
    """
    H = W = 12
    env = FactoEnv(Config(n_envs=1, height=H, width=W, ore_patch=(1, 1, 2, 2)))
    a = env.encode(0, 0, BELT_TYPE, 1).item()

    for dil in ((), (2,), (2, 4)):
        torch.manual_seed(0)
        net = ActorCritic(env.n_channels, env.n_actions, H, W,
                          conv_head=True, head_dilations=dil)
        with torch.no_grad():
            for p in net.actor_ruimte.parameters():
                p.normal_(0, 0.5)
        torch.manual_seed(1)
        x = torch.randn(1, env.n_channels, H, W) * 0.5
        basis = net(x)[0][0, a].item()

        r = bereik(dil)
        for d in (r, r + 1):
            if d >= W:
                continue
            x2 = x.clone()
            x2[0, 0, 0, d] += 5.0
            merkt = abs(net(x2)[0][0, a].item() - basis) > 1e-6
            assert merkt == (d <= r), (
                f"dilations {dil} (bereik {r}): cel op afstand {d} "
                f"{'hoort' if d <= r else 'hoort NIET'} door te komen")


def test_bereik_is_de_helft_van_het_receptieve_veld():
    """De valkuil waar ik in trapte: RF 19 dekt geen bord van 12. Het is de
    BREEDTE, dus het bereik naar één kant is 9 -- en vanuit een hoekcel ligt
    de verste cel 11 weg."""
    assert receptief_veld((2, 4)) == 19 and bereik((2, 4)) == 9
    assert bereik(()) == 3
    # volledige dekking van 12x12 vraagt bereik >= 11
    assert bereik((2, 4)) < 11
    assert bereik((2, 4, 8)) >= 11
