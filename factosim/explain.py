"""Vertaling van simulator-toestand en acties naar mensentaal.

Alles hier is bedoeld om te *lezen*, niet om snel te zijn -- houd het
buiten de trainingsloop. De cel-codes hieronder zijn dezelfde als die in
de HTML-viewer (`viewer.py`), zodat een ASCII-dump in een terminal en een
schermbeeld in de browser exact dezelfde taal spreken.

Het punt van dit bestand: een actie is in de env een getal tussen 0 en
3456. Zonder vertaling is een log onleesbaar en is een testfout niet te
duiden.
"""

import numpy as np

from .sim import (ASSEMBLER, BELT, CHEST, DRILL, EMPTY, FURNACE, GEAR,
                  INSERTER, NO_ITEM, ORE, PLATE)

# ------------------------------------------------------------------ namen

ENT_NAAM = {EMPTY: "leeg", DRILL: "drill", BELT: "belt", INSERTER: "inserter",
            FURNACE: "furnace", ASSEMBLER: "assembler", CHEST: "chest"}

ITEM_NAAM = {NO_ITEM: "niets", ORE: "erts", PLATE: "plaat", GEAR: "tandwiel"}

DIR_NAAM = ["noord", "oost", "zuid", "west"]

# ------------------------------------------------------------------ codes
# Eén cel is drie tekens: [entiteit][richting][inhoud].

ENT_CODE = {EMPTY: ".", DRILL: "D", BELT: "b", INSERTER: "i",
            FURNACE: "F", ASSEMBLER: "A", CHEST: "C"}

ITEM_CODE = {NO_ITEM: ".", ORE: "o", PLATE: "p", GEAR: "g"}

DIR_CODE = ["^", ">", "v", "<"]

# Entiteiten waarvan de richting in de observatie zit (env.py:55). Let op:
# voor FURNACE en ASSEMBLER doet die richting mechanisch *niets* -- zie
# docs/SPELREGELS.md §Opgevallen. Hij wordt hier wel getoond, want de agent
# ziet hem ook.
DIRECTIONEEL = (DRILL, BELT, INSERTER, FURNACE, ASSEMBLER)

# Machines met een eigen productiebuffer.
MACHINES = (DRILL, FURNACE, ASSEMBLER)

LEGENDA = (
    "Cel = [entiteit][richting][inhoud], 3 tekens.\n"
    "  entiteit  . leeg   : leeg met erts eronder   D drill   b belt\n"
    "            i inserter   F furnace   A assembler   C chest\n"
    "  richting  ^ noord   > oost   v zuid   < west\n"
    "  inhoud    belt: o erts / p plaat / g tandwiel / . leeg\n"
    "            machine: cijfer = items in de uitvoerbuffer\n"
)


# ------------------------------------------------------------------ acties

def describe_action(env, a):
    """Eén actie als zin. `a` is één int, niet een array."""
    from .env import KLAAR, NOOP, ONGERICHT

    a = int(a)
    if not (0 <= a < env.n_actions):
        raise ValueError(
            f"actie {a} valt buiten de actieruimte 0..{env.n_actions - 1}")
    if a == NOOP:
        return "niets doen"
    if a == KLAAR:
        return "klaar met bouwen"

    place, y, x, ent, d = env.decode(np.array([a]))
    ent, y, x, d = int(ent[0]), int(y[0]), int(x[0]), int(d[0])
    naam = ENT_NAAM[ent]

    # Furnace, assembler en chest hebben geen werkzame richting -- die noemen
    # zou betekenis suggereren die er niet is.
    if ent in ONGERICHT:
        return f"{naam} op ({y},{x})"
    return f"{naam} op ({y},{x}) richting {DIR_NAAM[d]}"


def describe_actions(env, acties):
    """Lijst acties -> lijst zinnen. Handig om een rollout af te drukken."""
    return [describe_action(env, a) for a in np.asarray(acties).ravel()]


def describe_step(env, a, illegaal=False, reward=None):
    """De zin plus wat er daadwerkelijk mee gebeurde."""
    zin = describe_action(env, a)
    if illegaal:
        zin += "  -> GEWEIGERD (cel bezet, of drill niet op erts)"
    if reward is not None:
        zin += f"  [reward {reward:+.2f}]"
    return zin


# ------------------------------------------------------------------ grid

def cell_code(sim, n, y, x):
    """De 3-tekencode van één cel in wereld `n`."""
    e = int(sim.ent[n, y, x])
    if e == EMPTY:
        return " : " if sim.ore[n, y, x] else " . "

    richting = DIR_CODE[int(sim.dirn[n, y, x])] if e in DIRECTIONEEL else " "

    if e == BELT:
        inhoud = ITEM_CODE[int(sim.item[n, y, x])]
    elif e in MACHINES:
        uit = int(sim.buf_out[n, y, x])
        inhoud = str(uit) if 0 < uit <= 9 else ("+" if uit > 9 else ".")
    else:
        inhoud = "."
    return ENT_CODE[e] + richting + inhoud


def grid_rows(sim, n=0):
    """Het hele bord als lijst van lijsten met celcodes. Bron voor zowel de
    ASCII-weergave als de HTML-viewer."""
    return [[cell_code(sim, n, y, x) for x in range(sim.W)]
            for y in range(sim.H)]


def render_grid(sim, n=0, kop=None):
    """Schaakbord-weergave met rij- en kolomnummers.

    Bewust niet in `render.py` gestopt: die geeft een compacte debug-dump
    zonder coordinaten, deze is om samen naar te kijken.
    """
    regels = []
    if kop:
        regels.append(kop)
    regels.append("     " + " ".join(f"{x:>3d}" for x in range(sim.W)))
    for y, rij in enumerate(grid_rows(sim, n)):
        regels.append(f"{y:>3d}  " + " ".join(rij))

    regels.append("")
    regels.append(f"tick {int(sim.tick)}   kist: {beschrijf_kist(sim, n)}")
    buffers = beschrijf_buffers(sim, n)
    if buffers:
        regels.append("buffers: " + buffers)
    return "\n".join(regels)


def beschrijf_kist(sim, n=0):
    """Wat er is afgeleverd, in woorden. De kist is een globale teller."""
    gevuld = [f"{ITEM_NAAM[i]}={int(v)}"
              for i, v in enumerate(sim.chest[n]) if v]
    return ", ".join(gevuld) if gevuld else "leeg"


def beschrijf_buffers(sim, n=0):
    """Machines met iets in hun in- of uitvoerbuffer."""
    delen = []
    for y in range(sim.H):
        for x in range(sim.W):
            e = int(sim.ent[n, y, x])
            if e not in MACHINES:
                continue
            bi, bo = int(sim.buf_in[n, y, x]), int(sim.buf_out[n, y, x])
            if bi or bo:
                delen.append(f"{ENT_NAAM[e]}({y},{x}) in={bi} uit={bo}")
    return "  ".join(delen)


def beschrijf_erts(sim, n=0):
    """Waar het erts ligt, als tekst. Erts is niet zichtbaar onder een
    entiteit in de ASCII-weergave, dus dit staat erbij."""
    ys, xs = np.nonzero(sim.ore[n])
    if len(ys) == 0:
        return "geen erts op dit bord"
    return (f"erts: rijen {ys.min()}-{ys.max()}, "
            f"kolommen {xs.min()}-{xs.max()} ({len(ys)} tegels)")


def beschrijf_regels(cfg):
    """De klok van de simulator, in woorden. 60 ticks = 1 seconde."""
    return [
        f"belt schuift 1 tegel op per {cfg.belt_period} ticks",
        f"drill levert 1 erts per {cfg.drill_ticks} ticks",
        f"furnace: {cfg.furnace_recipe[1]}x {ITEM_NAAM[cfg.furnace_recipe[0]]}"
        f" -> 1 {ITEM_NAAM[cfg.furnace_recipe[2]]} per {cfg.furnace_ticks} ticks",
        f"assembler: {cfg.assembler_recipe[1]}x "
        f"{ITEM_NAAM[cfg.assembler_recipe[0]]} -> 1 "
        f"{ITEM_NAAM[cfg.assembler_recipe[2]]} per {cfg.assembler_ticks} ticks",
        f"inserter verplaatst 1 item per {cfg.inserter_ticks} ticks",
        f"buffers: {cfg.machine_in_cap} in, {cfg.machine_out_cap} uit",
        "een belt-tegel draagt maximaal 1 item",
    ]
