"""Checkpoints van vóór 2026-08-06 (formaat v1) omzetten naar v2.

Waarom dit bestaat: de nakijkronde veranderde zowel de actieruimte als de
observatie, en daarmee de vorm van twee lagen in `ActorCritic`. Zonder
migratie is de SC1-run weggegooid werk en verliezen we het vergelijkingspunt
waar fase 2 op moet leunen.

Wat er veranderde:

| | v1 | v2 |
|---|---|---|
| acties (12x12) | 3457 | 2162 |
| observatiekanalen | 17 | 18 |

**v1-actieformaat (bevroren, niet meer in de code):**

    a = 0                          -> niets doen
    a = 1 + (cel * 6 + t) * 4 + d  -> t is de index in PLACEABLE

**Hoe de omzetting gebeurt:**

- *Observatie.* Het beurtnummer is als LAATSTE kanaal toegevoegd, dus de
  eerste conv-laag krijgt er een invoerkanaal bij met gewicht nul. Het
  netwerk gedraagt zich daarna exact zoals daarvoor; pas als er getraind
  wordt gaat dat kanaal meedoen.
- *Gerichte types* (drill, belt, inserter) staan één-op-één: dezelfde cel,
  hetzelfde type, dezelfde richting.
- *Ongerichte types* (furnace, assembler, chest) hadden vier v1-acties die
  exact hetzelfde deden. Die worden er één. De gewichten worden gemiddeld en
  de bias krijgt `+log(4)` erbij, zodat de kans die v1 over vier acties
  verdeelde in v2 op die ene actie terechtkomt. Dat is exact zolang de vier
  logits gelijk zijn -- en dat is precies wat je verwacht bij vier acties die
  niet van elkaar te onderscheiden waren.
- *De klaar-actie* bestond niet. Die krijgt gewicht nul en een sterk
  negatieve bias, zodat de gemigreerde policy zich in het begin identiek
  gedraagt en de nieuwe actie zelf moet leren ontdekken.

**Niet getest op deze machine:** de laptop heeft geen torch. De
actie-afbeelding hieronder is pure numpy en wél volledig getest
(`tests/test_migrate.py`); de gewichtsoperatie is mechanisch gegeven die
afbeelding, maar draai `python -m factosim.train.migrate --check <ckpt>` op
de trainings-PC voordat je er conclusies aan hangt.
"""

import math

import numpy as np

from ..sim import ASSEMBLER, BELT, CHEST, DRILL, FURNACE, INSERTER, N_ENT

# --- het v1-formaat, bevroren -------------------------------------------
V1_PLACEABLE = (DRILL, BELT, INSERTER, FURNACE, ASSEMBLER, CHEST)
V1_N_PLACEABLE = len(V1_PLACEABLE)
V1_N_CHANNELS = 17

_V1_IDX = np.full(N_ENT, -1, np.int64)
for _i, _e in enumerate(V1_PLACEABLE):
    _V1_IDX[_e] = _i


def v1_n_actions(height, width):
    return 1 + height * width * V1_N_PLACEABLE * 4


# ------------------------------------------------------------------ map

def actie_bronnen(env):
    """Per v2-actie: welke v1-acties eroverheen worden gelegd.

    Geeft een `(n_actions_v2, 4)` array met v1-indices, opgevuld met -1.
    Een rij zonder enkele bron is een actie die in v1 niet bestond.
    """
    from ..env import EERSTE_PLAATSING, KLAAR, NOOP, ONGERICHT

    n2 = env.n_actions
    bron = np.full((n2, 4), -1, np.int64)
    bron[NOOP, 0] = 0
    # KLAAR blijft leeg -- die bestond niet in v1

    a2 = np.arange(EERSTE_PLAATSING, n2)
    _, y, x, ent, d = env.decode(a2)
    cel = y * env.cfg.width + x
    basis = 1 + (cel * V1_N_PLACEABLE + _V1_IDX[ent]) * 4

    ongericht = np.isin(ent, ONGERICHT)
    bron[a2, 0] = basis + d                       # d is 0 voor ongericht
    for k in range(1, 4):
        bron[a2, k] = np.where(ongericht, basis + k, -1)
    return bron


def controleer_map(env):
    """Elke v1-actie hoort precies één keer voor te komen. Zo niet, dan
    verliezen of dupliceren we gewichten en is de migratie stil kapot."""
    bron = actie_bronnen(env)
    gezien = bron[bron >= 0]
    verwacht = v1_n_actions(env.cfg.height, env.cfg.width)
    if len(gezien) != verwacht:
        raise ValueError(
            f"map dekt {len(gezien)} v1-acties, verwacht {verwacht}")
    if len(np.unique(gezien)) != verwacht:
        raise ValueError("map gebruikt een v1-actie meer dan één keer")
    return True


# ------------------------------------------------------- gewichten

def migreer_state_dict(state_dict, env, klaar_bias=-10.0):
    """v1-`state_dict` -> v2. Vereist torch."""
    import torch

    controleer_map(env)
    nieuw = dict(state_dict)

    # -- 1. eerste conv-laag: kanaal erbij, gewicht nul --------------------
    w = state_dict["body.0.weight"]
    if w.shape[1] == env.n_channels:
        raise ValueError("dit checkpoint is al v2")
    if w.shape[1] != V1_N_CHANNELS:
        raise ValueError(
            f"onverwacht aantal invoerkanalen: {w.shape[1]}, verwacht "
            f"{V1_N_CHANNELS}")
    extra = torch.zeros(w.shape[0], env.n_channels - V1_N_CHANNELS,
                        *w.shape[2:], dtype=w.dtype, device=w.device)
    nieuw["body.0.weight"] = torch.cat([w, extra], dim=1)

    # -- 2. action-head: rijen herschikken --------------------------------
    aw, ab = state_dict["actor.weight"], state_dict["actor.bias"]
    verwacht = v1_n_actions(env.cfg.height, env.cfg.width)
    if aw.shape[0] != verwacht:
        raise ValueError(
            f"action-head heeft {aw.shape[0]} rijen, verwacht {verwacht} "
            f"voor een {env.cfg.height}x{env.cfg.width}-bord in v1")

    bron = actie_bronnen(env)
    nw = torch.zeros(env.n_actions, aw.shape[1], dtype=aw.dtype, device=aw.device)
    nb = torch.zeros(env.n_actions, dtype=ab.dtype, device=ab.device)

    for a2 in range(env.n_actions):
        idx = bron[a2][bron[a2] >= 0]
        if len(idx) == 0:                    # de klaar-actie
            nb[a2] = klaar_bias
            continue
        rijen = torch.as_tensor(idx, device=aw.device)
        nw[a2] = aw[rijen].mean(0)
        # log(k) erbij zodat de kans die v1 over k gelijke acties verdeelde
        # hier op één actie samenkomt
        nb[a2] = ab[rijen].mean() + (math.log(len(idx)) if len(idx) > 1 else 0.0)

    nieuw["actor.weight"], nieuw["actor.bias"] = nw, nb
    # critic en de tweede conv-laag veranderen niet van vorm
    return nieuw


def migreer_checkpoint(pad_in, pad_uit, env, klaar_bias=-10.0):
    """Laad een checkpoint, migreer, schrijf weg. Geeft het nieuwe dict terug."""
    import torch

    ckpt = torch.load(pad_in, map_location="cpu", weights_only=False)
    ckpt["model"] = migreer_state_dict(ckpt["model"], env, klaar_bias)
    ckpt["formaat"] = "v2"
    ckpt["gemigreerd_van"] = str(pad_in)
    torch.save(ckpt, pad_uit)
    return ckpt


# ------------------------------------------------------------------ cli

def main():
    import argparse
    from ..sim import Config
    from ..tasks import ORE_PATCH, TASKS

    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("checkpoint")
    p.add_argument("--uit", default=None, help="default: <naam>-v2.pt")
    p.add_argument("--task", default="t1_gap", choices=sorted(TASKS))
    p.add_argument("--klaar-bias", type=float, default=-10.0)
    a = p.parse_args()

    env = TASKS[a.task](cfg=Config(n_envs=1, height=12, width=12,
                                   ore_patch=ORE_PATCH))
    uit = a.uit or a.checkpoint.replace(".pt", "-v2.pt")
    migreer_checkpoint(a.checkpoint, uit, env, a.klaar_bias)
    print(f"gemigreerd: {a.checkpoint} -> {uit}")
    print(f"  acties     {v1_n_actions(12, 12)} -> {env.n_actions}")
    print(f"  kanalen    {V1_N_CHANNELS} -> {env.n_channels}")


if __name__ == "__main__":
    main()
