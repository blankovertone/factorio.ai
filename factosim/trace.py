"""Eén episode vastleggen als leesbare momentopnames.

Dit is de *enige* bron voor elke weergave: de ASCII-dump en de HTML-viewer
lezen allebei uit dezelfde trace. Een viewer die zijn eigen kopie van de
simulatielogica heeft, ziet er goed uit en liegt -- dat is precies wat we
niet willen als het doel is samen te kunnen controleren of het klopt.

Vastgelegd wordt de toestand *na* elke bouwstap, plus de startpositie. De
laatste momentopname is de eindtoestand inclusief de `settle_ticks` die
`env.step()` op de laatste stap zelf al draait.
"""

import numpy as np

from .explain import (ITEM_NAAM, beschrijf_erts, beschrijf_regels,
                      describe_action)
from .sim import GROOTTE_H, GROOTTE_W


def _snapshot(env, n, stap, label, actie=None, reward=0.0, illegaal=False):
    s = env.sim
    return {
        "stap": stap,
        "label": label,
        "tick": int(s.tick),
        "actie": None if actie is None else int(actie),
        "actie_tekst": label,
        "illegaal": bool(illegaal),
        "reward": float(reward),
        "ent": s.ent[n].astype(int).tolist(),
        "dir": s.dirn[n].astype(int).tolist(),
        # de ankercel per tegel; nodig om een multi-tile entiteit als één
        # geheel te tekenen in plaats van als negen losse kopieën
        "anker": s.anker[n].astype(int).tolist(),
        "item": s.item[n].astype(int).tolist(),
        "buf_in": s.buf_in[n].astype(int).tolist(),
        "buf_out": s.buf_out[n].astype(int).tolist(),
        "kist": {ITEM_NAAM[i]: int(v)
                 for i, v in enumerate(s.chest[n]) if v},
        "geproduceerd": int(s.chest[n, env.target]),
    }


def episode_trace(env, agent, n=0, taak="?", agent_naam="?"):
    """Speel één episode en leg wereld `n` per bouwstap vast.

    `agent` moet een `act(obs)` hebben die (N,) acties teruggeeft -- dezelfde
    interface als RandomAgent en ScriptedAgent.
    """
    obs = env.reset()
    if hasattr(agent, "reset"):
        agent.reset()

    stappen = [_snapshot(env, n, stap=0, label="startpositie")]

    for i in range(env.build_steps):
        acties = np.asarray(agent.act(obs))
        a = int(acties[n])
        obs, reward, _, info = env.step(acties)
        illegaal = bool(info["illegal"][n])

        label = describe_action(env, a)
        if illegaal:
            label += " — GEWEIGERD"
        stappen.append(_snapshot(env, n, stap=i + 1, label=label, actie=a,
                                 reward=float(reward[n]), illegaal=illegaal))

    stappen[-1]["label"] += f"  (+ {env.settle_ticks} ticks nadraaien)"

    cfg = env.cfg
    return {
        "taak": taak,
        "agent": agent_naam,
        "hoogte": int(env.sim.H),
        "breedte": int(env.sim.W),
        "erts": env.sim.ore[n].astype(int).tolist(),
        "erts_tekst": beschrijf_erts(env.sim, n),
        "doel_item": ITEM_NAAM[env.target],
        "build_steps": int(env.build_steps),
        "ticks_per_step": int(env.ticks_per_step),
        "settle_ticks": int(env.settle_ticks),
        "n_acties": int(env.n_actions),
        "groottes": {int(e): [int(GROOTTE_H[e]), int(GROOTTE_W[e])]
                     for e in range(len(GROOTTE_H))},
        "first_item_bonus": float(env.first_item_bonus),
        "illegal_penalty": float(env.illegal_penalty),
        "regels": beschrijf_regels(cfg),
        "totaal_reward": float(sum(s["reward"] for s in stappen)),
        "stappen": stappen,
    }
