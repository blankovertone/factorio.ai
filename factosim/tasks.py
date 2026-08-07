"""
De basisladder. Dit is het belangrijkste bestand van de repo.

Uit de random baseline blijkt: op een leeg grid bouwt willekeurig plaatsen
NOOIT een werkende keten. Reward is dan altijd 0, dus PPO krijgt geen enkel
gradientsignaal en leert per definitie niets. Je hebt taken nodig waar
random af en toe per ongeluk scoort -- dat is je startpunt.

Elke task bouwt een deel voor en laat de agent de rest afmaken, en voegt
precies één ding toe ten opzichte van de vorige.

**Wat een task doet staat in `docs/CURRICULUM.md`, niet hier.** Dit bestand
is de code-bron; de bedoeling, de assen en de stand staan daar. Namen zijn
daarom `B.001`, `B.002`, ... zonder beschrijving erin (DEC-15).
"""

import numpy as np
from .sim import (Config, BELT, CHEST, DRILL, FURNACE, GROOTTE_H, GROOTTE_W,
                  INSERTER, MAX_GROOTTE, ORE)
from .env import FactoEnv

ORE_PATCH = (7, 1, 2, 2)


def _line(env, cells):
    for (y, x, ent, d) in cells:
        env.sim.place(np.arange(env.sim.N), np.full(env.sim.N, y),
                      np.full(env.sim.N, x), np.full(env.sim.N, ent),
                      np.full(env.sim.N, d))


class Task(FactoEnv):
    """Een env met een `prebuild` die na elke reset draait.

    `doelplan` zegt of deze task na elke reset een doellayout **per wereld**
    achterlaat (`doel_y`, `doel_x`, `doel_ent`, `doel_dir`, `doel_geldig`).
    Dat is een vlag op de klasse en geen `hasattr`-check, want die arrays
    bestaan pas ná de eerste reset -- en een agent die vóór de reset wordt
    aangemaakt zou dan stilletjes op een ander plan terugvallen.
    """

    def __init__(self, prebuild, budget, doelplan=False, **kw):
        self._prebuild = prebuild
        self.doelplan = doelplan
        super().__init__(build_steps=budget, **kw)

    def reset(self):
        obs = super().reset()
        self._prebuild(self)
        return self.observe()


NOORD, OOST, ZUID = 0, 1, 2

# De vaste opzet: ertsveld op rij 7, keten over rij 7.
RIJ_VAST = 7
KOL_ERTS = 1                  # linkerkolom van het 2x2-ertsveld
RIJEN_VARIABEL = range(1, 10)  # marge houden t.o.v. de rand; erts is 2 hoog

# --- geometrie die volgt uit de groottes --------------
#
# De drill is 3x3 en zijn uitvoertegel is het midden van één zijde. Naar het
# oosten is dat `(anker_y + 1, anker_x + 3)`. Wil je die tegel op RIJ_VAST
# hebben -- zodat de keten een rechte lijn blijft -- dan moet het anker één
# rij hoger liggen. Alles hieronder is afgeleid, niet los ingetypt: verandert
# de grootte van de drill, dan schuift de keten vanzelf mee.
DRILL_H = int(GROOTTE_H[DRILL])
DRILL_W = int(GROOTTE_W[DRILL])

RIJ_DRILL_ANKER = RIJ_VAST - DRILL_H // 2   # 6 bij een 3x3
KOL_BOCHT = KOL_ERTS + DRILL_W              # 4: hier komt het erts op de belt
KOL_KIST = 10
KOL_INS = KOL_KIST - 1
BELT_X = range(KOL_BOCHT, KOL_INS)          # 4 t/m 8
B001_GAT = 5                  # de vaste gatpositie van B.001


def ertsketen(gap=None):
    """De vaste ertsketen: drill -> belt -> inserter -> kist.

    Dit is de **enige** definitie van die layout. `ScriptedAgent` haalt hem
    hier op; er hoort nergens een tweede kopie te staan. Tot 2026-08-07 stond
    die er wel, en toen de drill 3x3 werd bleef hij achter.

    De drill is 3x3 en verankert op `(RIJ_VAST - 1, KOL_ERTS)`: dan ligt zijn
    uitvoertegel -- het midden van de oostzijde -- precies op `RIJ_VAST`, en
    blijft de keten een rechte lijn. Zie docs/ARCHITECTURE.md §2.

    Met `gap` laat je één belttegel weg; dat is B.001.
    """
    cells = [(RIJ_DRILL_ANKER, KOL_ERTS, DRILL, 1)]
    cells += [(RIJ_VAST, x, BELT, 1) for x in BELT_X if x != gap]
    cells += [(RIJ_VAST, KOL_INS, INSERTER, 1), (RIJ_VAST, KOL_KIST, CHEST, 1)]
    return cells


def plaatketen():
    """Erts -> plaat: de ertsketen met een furnace ertussen.

    De furnace is 2x2 en verankert op `RIJ_VAST` (dus rijen 7-8). Een
    inserter mag hem vanaf elke zijde bedienen, dus de keten blijft op
    één rij liggen.

    Past **precies** op 12 kolommen, en dus met minder belts dan de
    ertsketen -- die heeft er vijf, deze drie:

        drill 1-3 · belt 4-6 · inserter 7 · furnace 8-9 · inserter 10 · kist 11

    De kolommen worden hier afgeleid uit de groottes, niet ingetypt. Verandert
    de furnace ooit van formaat, dan schuift de rest mee in plaats van stil
    van het bord te vallen.

    Nog geen task gebruikt dit; het is de bovengrens-referentie voor
    `demo.py` en de opstap naar de plaat-tasks.
    """
    n_belts = 3
    kol_ins1 = KOL_BOCHT + n_belts
    kol_furnace = kol_ins1 + 1
    kol_ins2 = kol_furnace + int(GROOTTE_W[FURNACE])
    kol_kist = kol_ins2 + 1
    return ([(RIJ_DRILL_ANKER, KOL_ERTS, DRILL, 1)]
            + [(RIJ_VAST, x, BELT, 1) for x in range(KOL_BOCHT, kol_ins1)]
            + [(RIJ_VAST, kol_ins1, INSERTER, 1),
               (RIJ_VAST, kol_furnace, FURNACE, 1),
               (RIJ_VAST, kol_ins2, INSERTER, 1),
               (RIJ_VAST, kol_kist, CHEST, 1)])


# Oude naam, nog gebruikt door b001/b002.
_base_line = ertsketen


# ---------------------------------------------------------------- de keten
#
# Alles hieronder is per env verschillend maar volledig vectorieel: geen
# enkele loop over N. De truc is dat het verticale stuk van de keten met een
# masker over alle rijen wordt uitgedrukt in plaats van met een loop.

def _keten(rij_drill, rij_kist, hoogte, kol_erts=KOL_ERTS, kol_kist=KOL_KIST,
           breedte=None):
    """De volledige keten per wereld, als platte arrays.

    De vorm ligt vast: drill op het ertsveld, meteen omhoog of omlaag naar de
    rij van de kist, dan horizontaal naar de inserter. Liggen drill en kist
    op dezelfde rij, dan valt het verticale stuk vanzelf weg en houd je een
    rechte lijn over -- dat is precies de vaste opzet van B.001.

    **Alle vier de coordinaten mogen per wereld verschillen** -- ook de
    kolommen (DEC-20). Daardoor is noch het aantal belts noch de lengte van
    het horizontale stuk constant, en gaan beide stukken via een masker in
    plaats van via `np.tile`. Scalars mogen ook: die broadcasten gewoon.

    `rij_drill` is de rij waar de drill zijn erts **aflevert**, niet waar zijn
    anker staat. Bij een 3x3-drill ligt dat anker een rij hoger en drie
    kolommen naar links van de uitvoertegel; die omrekening gebeurt
    hier, zodat de rest van het bestand over de keten kan praten in termen van
    "waar komt het erts op de belt".

    Geeft (env, y, x, ent, dir), allemaal 1-D en even lang.
    """
    n = len(rij_drill)
    env = np.arange(n)
    kol_erts = np.broadcast_to(np.asarray(kol_erts), (n,))
    kol_kist = np.broadcast_to(np.asarray(kol_kist), (n,))
    breedte = breedte if breedte is not None else int(kol_kist.max()) + 1
    kol_bocht = kol_erts + DRILL_W    # de drill duwt hierheen
    kol_ins = kol_kist - 1
    y_anker = rij_drill - DRILL_H // 2

    # -- het verticale stuk: alle rijen tussen de uitvoertegel en de kist, op
    #    kol_bocht. Masker in plaats van loop, want de lengte verschilt per
    #    wereld.
    kandidaat = np.arange(hoogte)[None, :]
    lo = np.minimum(rij_drill, rij_kist)[:, None]
    hi = np.maximum(rij_drill, rij_kist)[:, None]
    e_v, y_v = np.nonzero((kandidaat >= lo) & (kandidaat <= hi))

    # omlaag of omhoog; de hoekcel op de kistrij wijst naar rechts
    omlaag = rij_kist >= rij_drill
    d_v = np.where(omlaag[e_v], ZUID, NOORD)
    d_v = np.where(y_v == rij_kist[e_v], OOST, d_v)

    # -- het horizontale stuk op de kistrij: van de bocht tot de inserter.
    #    Zelfde masker-truc als hierboven, want met variabele kolommen is dit
    #    stuk niet in elke wereld even lang.
    kandidaat_x = np.arange(breedte)[None, :]
    e_h, x_h = np.nonzero((kandidaat_x > kol_bocht[:, None])
                          & (kandidaat_x < kol_ins[:, None]))
    y_h = rij_kist[e_h]

    return (
        np.concatenate([env,        e_v,                    e_h,
                        env,        env]),
        np.concatenate([y_anker,    y_v,                    y_h,
                        rij_kist,   rij_kist]),
        np.concatenate([kol_erts,   kol_bocht[e_v],         x_h,
                        kol_ins,    kol_kist]),
        np.concatenate([np.full(n, DRILL, np.int8),
                        np.full(len(y_v), BELT, np.int8),
                        np.full(len(x_h), BELT, np.int8),
                        np.full(n, INSERTER, np.int8),
                        np.full(n, CHEST, np.int8)]),
        np.concatenate([np.full(n, OOST), d_v, np.full(len(x_h), OOST),
                        np.full(n, OOST), np.full(n, OOST)]),
    )


def geldige_opzetten(hoogte=12, breedte=12, rijen=RIJEN_VARIABEL):
    """Alle `(rij_drill, kol_erts, rij_kist, kol_kist)` die geometrisch passen.

    Eén keer opgebouwd en daarna alleen nog uit getrokken. Dat is bewust:
    uniform trekken uit een lijst van geldige opzetten is eenvoudiger te
    begrijpen én te testen dan vier afhankelijke trekkingen achter elkaar,
    waarbij de tweede moet weten wat de eerste opleverde.

    De voorwaarden zijn de geometrie en niets anders:

    - de 3x3-drill verankert op `(rij_drill - 1, kol_erts)` en moet volledig
      op het bord passen
    - het 2x2-ertsveld ligt op `(rij_drill .. +1, kol_erts .. +1)`
    - de uitvoertegel van de drill is `kol_erts + 3`
    - inserter op `kol_kist - 1`, kist op `kol_kist`
    - er moet **minstens één belttegel** tussen de uitvoertegel en de inserter
      passen -- anders raakt de drill de inserter direct en test de task iets
      anders dan hij zegt

    Met de kolommen los levert dit er 2 268 op tegen 81 toen alleen de rijen
    varieerden (F20, DEC-20).
    """
    uit = []
    for rd in rijen:
        if rd - 1 < 0 or rd + 1 >= hoogte:          # drill 3x3 + erts 2x2
            continue
        for ke in range(0, breedte - 2):            # drill 3 kolommen breed
            for rk in rijen:
                if not (0 <= rk < hoogte):
                    continue
                for kk in range(ke + 5, breedte):   # >=1 belt tussen uit en ins
                    uit.append((rd, ke, rk, kk))
    return np.array(uit, np.int64)


OPZETTEN = geldige_opzetten()

# De vaste opzet als index, zodat `variabel=False` dezelfde weg loopt als de
# rest in plaats van een aparte tak te zijn.
VASTE_OPZET = np.array([[RIJ_VAST, KOL_ERTS, RIJ_VAST, KOL_KIST]], np.int64)

# Alleen het ertsveld verspringt: de kist blijft waar hij was.
OPZETTEN_ERTS = OPZETTEN[(OPZETTEN[:, 2] == RIJ_VAST)
                         & (OPZETTEN[:, 3] == KOL_KIST)]


def _plaats(sim, env, y, x, ent, dirs):
    """Prebuild-plaatsing: direct in de arrays, één refresh aan het eind.

    Bewust niet via `sim.place()`. Die controleert legaliteit en herberekent
    de doelcellen bij élke aanroep -- O(N·H·W) per cel, en een keten van 10
    cellen doet dat dan tien keer per reset. De task bouwt per definitie een
    geldige wereld, dus die controle heeft hier geen werk te doen.

    Wel moet de **footprint** hier uitgeschreven worden, net als in `place()`:
    `(y, x)` is het ankerpunt, en een drill beslaat negen cellen. Vergeet je
    `anker` te zetten, dan is de machine nergens zijn eigen anker en
    produceert hij nooit -- stil, zonder foutmelding.
    """
    ent = np.asarray(ent)
    env, y, x = np.asarray(env), np.asarray(y), np.asarray(x)
    h, w = GROOTTE_H[ent], GROOTTE_W[ent]
    anker_idx = (y * sim.W + x).astype(np.int32)

    for dy in range(MAX_GROOTTE):
        for dx in range(MAX_GROOTTE):
            j = np.nonzero((dy < h) & (dx < w))[0]
            if not len(j):
                continue
            sim.ent[env[j], y[j] + dy, x[j] + dx] = ent[j]
            sim.dirn[env[j], y[j] + dy, x[j] + dx] = dirs[j]
            sim.anker[env[j], y[j] + dy, x[j] + dx] = anker_idx[j]
    sim._refresh_targets()


def _zet_erts(sim, rij, kol=KOL_ERTS, h=2, w=2):
    """Het ertsveld per wereld ergens anders leggen.

    `sim.reset()` legt het op één vaste plek voor alle werelden (uit
    `cfg.ore_patch`); hier zetten we dat om naar een plek per wereld. Loop
    over de 2x2 van het veld, niet over N.
    """
    env = np.arange(sim.N)
    sim.ore[:] = False
    for dy in range(h):
        for dx in range(w):
            sim.ore[env, rij + dy, kol + dx] = True


def b001(cfg=None, gap=B001_GAT, **kw):
    """B.001 -- één ontbrekende belttegel op een vaste plek.

    De enige task waar willekeurig bouwen af en toe per ongeluk scoort. Dat
    is de bestaansreden: zonder variatie in de beloning is er geen gradient.

    `gap` staat default op 5 -- dat is de wereld waarop getraind is en die
    default mag niet wijzigen, anders vergelijk je met iets anders. Hij is
    instelbaar voor F11: een policy die alleen (7,5) heeft gememoriseerd zakt
    op elke andere waarde in. Zie scripts/q9_gap.py.
    """
    cells = _base_line(gap=gap)
    kw.setdefault("palette", {BELT})
    return Task(lambda e: _line(e, cells), budget=6,
                cfg=cfg or Config(height=12, width=12, ore_patch=ORE_PATCH),
                target_item=ORE, **kw)


def b002(cfg=None, **kw):
    """B.002 -- zelfde keten als B.001, maar het gat verspringt per episode.

    Elke wereld krijgt bij elke reset een eigen, willekeurig getrokken
    ontbrekende belttegel uit (7,2)-(7,7). Daarmee is er geen vaste zet meer
    te onthouden: de agent moet de observatie lezen om te zien waar het gat
    zit.

    Dit is de directe tegenproef op F11. Wat er verandert ten opzichte van
    B.001 is precies één ding -- waar het gat zit -- zodat een mislukking
    ondubbelzinnig toe te wijzen is.

    Wat er NIET verandert: de rest van de keten, het ertsveld, de kist, het
    beurtenbudget en het aantal juiste zetten (nog steeds één).
    """
    def prebuild(e):
        n = e.sim.N
        # sim.rng loopt door over resets, dus elke episode een nieuwe trekking
        gat = e.sim.rng.integers(BELT_X.start, BELT_X.stop, size=n)

        _line(e, [(RIJ_DRILL_ANKER, KOL_ERTS, DRILL, OOST),
                  (RIJ_VAST, KOL_INS, INSERTER, OOST),
                  (RIJ_VAST, KOL_KIST, CHEST, OOST)])

        # Loop over de vaste beltposities, niet over de N werelden: per
        # positie plaatsen we in één keer in alle envs waar die tegel niet
        # het gat is.
        for x in BELT_X:
            ids = np.nonzero(gat != x)[0]
            e.sim.place(ids, np.full(len(ids), RIJ_VAST), np.full(len(ids), x),
                        np.full(len(ids), BELT), np.full(len(ids), OOST))

        # Bewaren zodat tests en de viewer kunnen nagaan waar het gat lag --
        # uit de observatie is dat af te leiden, maar niet zonder rekenwerk.
        e.gat_x = gat

    kw.setdefault("palette", {BELT})
    return Task(prebuild, budget=6,
                cfg=cfg or Config(height=12, width=12, ore_patch=ORE_PATCH),
                target_item=ORE, **kw)


def _groepeer(n, env, *kolommen):
    """Platte (env, ...)-arrays -> (N, K) per wereld, met een geldig-masker.

    Nodig omdat de keten niet in elke wereld even lang is: K is de langste,
    en `geldig` zegt welke plekken echt bij die wereld horen. Vectorieel,
    geen loop over N.
    """
    orde = np.argsort(env, kind="stable")
    env_s = env[orde]
    start = np.searchsorted(env_s, np.arange(n))
    k = np.arange(len(env_s)) - start[env_s]
    K = int(np.bincount(env_s, minlength=n).max())

    uit = []
    for kol in kolommen:
        kol = np.asarray(kol)
        vlak = np.zeros((n, K), dtype=kol.dtype)
        vlak[env_s, k] = kol[orde]
        uit.append(vlak)
    geldig = np.zeros((n, K), bool)
    geldig[env_s, k] = True
    return (*uit, geldig)


def _task(weglaten, aantal="een", variabel=False, extra=(), budget=6, **task_kw):
    """Bouw een task: de volledige keten, min wat de agent moet aanvullen.

    - `weglaten`  welke entiteitstypes de agent zelf moet plaatsen
    - `aantal`    "een" (één willekeurige daarvan) of "alle"
    - `variabel`  False = alles op zijn vaste plek · "erts" = alleen het
                  ertsveld verspringt · True = ertsveld én kist verspringen,
                  **in rij én kolom** (DEC-20)
    - `extra`     types die er bovenop áltijd volledig ontbreken (voor de mix)

    **Het palette volgt hieruit**, het wordt niet apart ingesteld: wat de task
    weglaat, mag de agent plaatsen en meer niet. Zo kan een task niet
    onoplosbaar worden doordat iemand het palette vergeet mee te verbreden --
    en verbreden wordt een expliciete keuze in `weglaten`, dus een echte as
    van moeilijkheid.

    De task bewaart het volledige doelplan op de env (`doel_*`). Zo haalt
    `ScriptedAgent` het plafond zonder dat er een tweede, handgeschreven kopie
    van de layout bestaat die stilletjes kan gaan afwijken van deze.
    """
    task_kw.setdefault("palette", frozenset(weglaten) | frozenset(extra))
    def prebuild(e):
        n, H, W = e.sim.N, e.cfg.height, e.cfg.width
        rng = e.sim.rng

        # Trek een hele opzet in één keer uit de tabel met geldige combinaties.
        # Per as apart trekken zou opzetten kunnen opleveren waar de keten niet
        # in past -- de kist links van de drill, bijvoorbeeld.
        tabel = (OPZETTEN if variabel is True
                 else OPZETTEN_ERTS if variabel == "erts"
                 else VASTE_OPZET)
        keuze = tabel[rng.integers(0, len(tabel), size=n)]
        rij_d, kol_e, rij_k, kol_k = (keuze[:, 0], keuze[:, 1],
                                      keuze[:, 2], keuze[:, 3])

        _zet_erts(e.sim, rij_d, kol_e)
        env, y, x, ent, d = _keten(rij_d, rij_k, H, kol_e, kol_k, W)

        # -- wat laten we weg? --------------------------------------------
        kandidaat = np.isin(ent, list(weglaten))
        if aantal == "alle":
            weg = kandidaat.copy()
        else:
            # per wereld één willekeurige kandidaat: geef elke kandidaat een
            # willekeurige sleutel en houd per wereld de kleinste over
            sleutel = np.where(kandidaat, rng.random(len(ent)), np.inf)
            best = np.full(n, np.inf)
            np.minimum.at(best, env, sleutel)
            weg = kandidaat & (sleutel == best[env])
        if extra:
            weg |= np.isin(ent, list(extra))

        _plaats(e.sim, env[~weg], y[~weg], x[~weg], ent[~weg], d[~weg])

        # -- het doelplan, voor de scripted referentie ----------------------
        (e.doel_y, e.doel_x, e.doel_ent, e.doel_dir,
         e.doel_geldig) = _groepeer(n, env, y, x, ent, d)
        e.rij_drill, e.rij_kist = rij_d, rij_k
        e.kol_erts, e.kol_kist = kol_e, kol_k

    return Task(prebuild, budget=budget, doelplan=True, target_item=ORE, **task_kw)


def _task_factory(**opties):
    def maak(cfg=None, **kw):
        return _task(cfg=cfg or Config(height=12, width=12,
                                        ore_patch=ORE_PATCH), **opties, **kw)
    return maak


# --------------------------------------------------- belt of inserter (B.014)

# De drie soorten gaten, met wat er werkt. Gemeten 2026-08-07, en de task is
# zinloos zodra dit niet meer klopt -- er staat een test op.
GAT_RECHT, GAT_BOCHT, GAT_KIST = 0, 1, 2
GAT_NAAM = {GAT_RECHT: "recht stuk", GAT_BOCHT: "de bocht",
            GAT_KIST: "naast de kist"}

# Alleen opzetten met een echte bocht: ligt de kist op de rij van de drill,
# dan is er geen hoek en bestaat de categorie GAT_BOCHT niet.
OPZETTEN_BOCHT = OPZETTEN[OPZETTEN[:, 0] != OPZETTEN[:, 2]]


def b014(cfg=None, budget=6, **kw):
    """B.014 -- belt of inserter? De bocht en de kist verraden het.

    De agent krijgt **beide** stukken in zijn palette en één ontbrekend stuk.
    Wat daar werkt hangt af van wáár het gat ligt (gemeten, zie de test):

    | gat            | belt | inserter |
    |----------------|------|----------|
    | recht stuk     | ja   | ja       |
    | de bocht       | ja   | **nee**  |
    | naast de kist  | **nee** | ja    |

    Een inserter verplaatst 180 graden -- oost<>west of noord<>zuid -- van
    belt naar belt of van belt naar kist. Hij kan dus geen hoek om, en een
    belt kan geen kist vullen.

    De drie soorten komen even vaak voor, en `e.gat_soort` bewaart per wereld
    welke het is. **De uitkomst van deze task is drie getallen, geen één:**
    scoort hij hoog op recht + bocht maar nul naast de kist, dan legt hij
    overal een belt; andersom overal een inserter. Alleen alle drie hoog
    betekent dat hij de cel leest.
    """
    kw.setdefault("palette", {BELT, INSERTER})

    def prebuild(e):
        n, H, W = e.sim.N, e.cfg.height, e.cfg.width
        rng = e.sim.rng

        keuze = OPZETTEN_BOCHT[rng.integers(0, len(OPZETTEN_BOCHT), size=n)]
        rij_d, kol_e, rij_k, kol_k = (keuze[:, 0], keuze[:, 1],
                                      keuze[:, 2], keuze[:, 3])
        _zet_erts(e.sim, rij_d, kol_e)
        env, y, x, ent, d = _keten(rij_d, rij_k, H, kol_e, kol_k, W)

        # -- de drie soorten posities in de keten --------------------------
        kol_bocht = kol_e + DRILL_W
        is_bocht = ((ent == BELT) & (y == rij_k[env]) & (x == kol_bocht[env]))
        is_kist = ent == INSERTER            # de cel die de kist bedient
        is_recht = (ent == BELT) & ~is_bocht

        # -- per wereld een soort, en daarbinnen een cel -------------------
        soort = rng.integers(0, 3, size=n)
        kandidaat = (((soort[env] == GAT_RECHT) & is_recht)
                     | ((soort[env] == GAT_BOCHT) & is_bocht)
                     | ((soort[env] == GAT_KIST) & is_kist))
        sleutel = np.where(kandidaat, rng.random(len(ent)), np.inf)
        best = np.full(n, np.inf)
        np.minimum.at(best, env, sleutel)
        weg = kandidaat & (sleutel == best[env])

        _plaats(e.sim, env[~weg], y[~weg], x[~weg], ent[~weg], d[~weg])

        (e.doel_y, e.doel_x, e.doel_ent, e.doel_dir,
         e.doel_geldig) = _groepeer(n, env, y, x, ent, d)
        e.rij_drill, e.rij_kist = rij_d, rij_k
        e.kol_erts, e.kol_kist = kol_e, kol_k
        e.gat_soort = soort

    return Task(prebuild, budget=budget, doelplan=True, target_item=ORE,
                cfg=cfg or Config(height=12, width=12, ore_patch=ORE_PATCH),
                **kw)


# Wat elke task vraagt en waarom: docs/CURRICULUM.md.
b003 = _task_factory(weglaten={BELT}, variabel=True, budget=6)
b004 = _task_factory(weglaten={BELT}, aantal="alle", budget=12)
b005 = _task_factory(weglaten={BELT}, aantal="alle", variabel=True, budget=24)
b006 = _task_factory(weglaten={INSERTER}, budget=6)
b007 = _task_factory(weglaten={INSERTER}, variabel=True, budget=6)
b008 = _task_factory(weglaten={DRILL}, variabel="erts", budget=6)
b009 = _task_factory(weglaten={DRILL}, variabel=True, budget=6)
b010 = _task_factory(weglaten={CHEST}, budget=6)
b011 = _task_factory(weglaten={CHEST}, variabel=True, budget=6)
b012 = _task_factory(weglaten={BELT}, extra={INSERTER}, budget=8)
b013 = _task_factory(weglaten={BELT}, extra={INSERTER}, variabel=True, budget=8)


# De basisladder (DEC-15). Namen zonder beschrijving: wat een task doet
# staat in docs/CURRICULUM.md en nergens anders, zodat er maar één plek is
# die bijgewerkt moet worden.
TASKS = {
    "B.001": b001, "B.002": b002, "B.003": b003, "B.004": b004,
    "B.005": b005, "B.006": b006, "B.007": b007, "B.008": b008,
    "B.009": b009, "B.010": b010, "B.011": b011, "B.012": b012,
    "B.013": b013, "B.014": b014,
}

# De volgorde waarin getraind wordt. Elke task voegt precies één ding toe
# ten opzichte van de vorige; loopt er een mis, dan is toewijsbaar welke.
#
# B.004, B.006 en B.010 staan er NIET in (DEC-19): die hebben elk exact één
# wereld (F20), dus drie seeds meten daar alleen de netwerkinitialisatie en
# een policy kan er niets anders leren dan een coördinaat. Hun component
# wordt gedekt door de variabele tegenhanger -- B.005, B.007 en B.011.
# Ze blijven wel in TASKS staan: er hangen metingen aan (F13, F15, F18) en
# die moeten reproduceerbaar blijven.
CURRICULUM = ["B.001", "B.002", "B.003", "B.005", "B.007",
              "B.008", "B.009", "B.011", "B.012", "B.013", "B.014"]

# Buiten de ladder gehouden, met de reden in DEC-19.
VAST_EN_VERVALLEN = ["B.004", "B.006", "B.010"]


def make(name, cfg=None, **kw):
    """Bouw een task op naam. Handig voor configs en CLI-flags."""
    if name not in TASKS:
        raise KeyError(f"onbekende task {name!r}; keuze: {sorted(TASKS)}")
    return TASKS[name](cfg=cfg, **kw)
