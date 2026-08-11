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
from .sim import (Config, BELT, CHEST, COAL, DRILL, FURNACE, GROOTTE_H,
                  GROOTTE_W, INSERTER, MAX_GROOTTE, ORE, PLATE)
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
        self.min_zetten = self._tel_ontbrekend()
        return self.observe()

    def _tel_ontbrekend(self):
        """Hoeveel cellen van het doelplan er per wereld nog niet staan.

        Voedt de klaar-bonus: die normaliseert op wat de task minimaal
        vraagt, zodat een task met twee juiste zetten dezelfde prikkel geeft
        als een met één. Zonder doelplan (B.001, B.002) is het er altijd één.
        """
        if not self.doelplan:
            return 1
        n = np.arange(self.sim.N)[:, None]
        staat = self.sim.ent[n, self.doel_y, self.doel_x]
        return ((staat != self.doel_ent) & self.doel_geldig).sum(axis=1)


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


def _coal_cel():
    """Waar de coal-bron van de plaatketen staat: onder de furnace.

    Apart van `plaatketen()` omdat een bron-kist géén entiteit is die je
    plaatst maar een eigenschap van de wereld: `sim.chest_bron` bepaalt of er
    iets uit komt. Wie de keten bouwt moet die dus zelf zetten -- vandaar
    `zet_coal_bron()` hieronder.
    """
    kol_furnace = KOL_BOCHT + 3 + 1
    return (RIJ_VAST + int(GROOTTE_H[FURNACE]) + 1, kol_furnace)


COAL_CEL = _coal_cel()


def zet_coal_bron(sim, env_ids=None):
    """Vul de coal-kist van de plaatketen. Zonder dit staat de furnace stil."""
    ids = np.arange(sim.N) if env_ids is None else np.asarray(env_ids)
    sim.chest_bron[ids, COAL_CEL[0], COAL_CEL[1]] = COAL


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
    # De furnace is een burner en staat sinds 2026-08-08 stil zonder coal.
    # De brandstof komt uit een bron-kist onder de furnace, met een inserter
    # ertussen -- kort en foutloos, zodat brandstof een gegeven is en geen
    # tweede mijnketen om te bouwen (DEC-23).
    rij_coal = COAL_CEL[0]
    return ([(RIJ_DRILL_ANKER, KOL_ERTS, DRILL, 1)]
            + [(RIJ_VAST, x, BELT, 1) for x in range(KOL_BOCHT, kol_ins1)]
            + [(RIJ_VAST, kol_ins1, INSERTER, 1),
               (RIJ_VAST, kol_furnace, FURNACE, 1),
               (RIJ_VAST, kol_ins2, INSERTER, 1),
               (RIJ_VAST, kol_kist, CHEST, 1),
               (rij_coal, kol_furnace, CHEST, 1),          # coal-bron
               (rij_coal - 1, kol_furnace, INSERTER, 0)])  # stookt naar noord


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

    # In STROOMVOLGORDE zetten, niet op rijnummer. `nonzero` geeft oplopende
    # rijen; ligt de kist bóven de drill, dan is dat precies andersom dan het
    # erts loopt. Wie de keten in arrayvolgorde bouwt -- ScriptedAgent doet
    # dat -- legt dan eerst de cel het verst van de bron, en dat is met de
    # instroomregel verboden. Het eindresultaat was altijd hetzelfde, dus dit
    # viel tot 2026-08-09 niet op.
    orde = np.lexsort((np.abs(y_v - rij_drill[e_v]), e_v))
    e_v, y_v = e_v[orde], y_v[orde]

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


# De vaste opzet als index, zodat `variabel=False` dezelfde weg loopt als de
# rest in plaats van een aparte tak te zijn.
VASTE_OPZET = np.array([[RIJ_VAST, KOL_ERTS, RIJ_VAST, KOL_KIST]], np.int64)

_OPZET_CACHE = {}


def opzetten_voor(hoogte, breedte, soort=True):
    """De opzettentabel voor een grid, één keer berekend en daarna gecachet.

    Per grid, want de tabel hangt van de afmetingen af: op een kleiner bord
    passen minder ketens. Stond tot 2026-08-08 vast op 12x12, en dan kon een
    task niet op een ander formaat draaien -- terwijl juist de vraag is of
    B.003 op een kleiner bord wél leerbaar is (F31).
    """
    sleutel = (hoogte, breedte, soort)
    if sleutel not in _OPZET_CACHE:
        rijen = range(1, max(2, hoogte - 2))
        alle = geldige_opzetten(hoogte, breedte, rijen)
        if soort == "erts":
            # alleen het ertsveld verspringt; de kist blijft waar hij was
            kist_kol = min(KOL_KIST, breedte - 1)
            kist_rij = min(RIJ_VAST, hoogte - 2)
            gefilterd = alle[(alle[:, 2] == kist_rij) & (alle[:, 3] == kist_kol)]
            alle = gefilterd if len(gefilterd) else alle
        _OPZET_CACHE[sleutel] = alle
    return _OPZET_CACHE[sleutel]


OPZETTEN = opzetten_voor(12, 12)
OPZETTEN_ERTS = opzetten_voor(12, 12, "erts")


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


def zet_doel_afstand(sim, rij_doel, kol_doel):
    """Manhattan-afstand van elke cel tot het doel, voor de transport-bonus.

    Manhattan en geen echte route-afstand: obstakels worden genegeerd. Dat is
    hier precies goed -- de bonus moet zeggen "dit item komt dichterbij", niet
    "dit is de kortste weg". Een omweg om een drill heen wordt dan niet
    afgestraft, terwijl een lus wél netto nul oplevert.
    """
    yy, xx = np.meshgrid(np.arange(sim.H), np.arange(sim.W), indexing="ij")
    sim.doel_afstand = (np.abs(yy[None] - np.asarray(rij_doel)[:, None, None])
                        + np.abs(xx[None] - np.asarray(kol_doel)[:, None, None])
                        ).astype(np.float32)
    sim.transport[:] = 0.0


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
        tabel = (opzetten_voor(H, W) if variabel is True
                 else opzetten_voor(H, W, "erts") if variabel == "erts"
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
        zet_doel_afstand(e.sim, rij_k, kol_k)

    return Task(prebuild, budget=budget, doelplan=True, target_item=ORE, **task_kw)


def _task_factory(**opties):
    def maak(cfg=None, **kw):
        return _task(cfg=cfg or Config(height=12, width=12,
                                        ore_patch=ORE_PATCH), **opties, **kw)
    return maak


b003 = _task_factory(weglaten={BELT}, variabel=True, budget=6)

# B.004 en verder worden één voor één uitgeschreven, op grond van wat de
# vorige trede opleverde (DEC-22). B.004 (belt of inserter) is op 2026-08-08
# weggehaald voordat hij getraind was: de furnace-task komt eerst.


# ------------------------------------------------- de plaatketen (B.004)
#
# Koens opzet (2026-08-08): drill -> belt -> [inserter] -> furnace ->
# [inserter] -> kist, met een coal-bron onder de furnace die via een vaste
# inserter stookt. De agent plaatst alléén de twee inserters; brandstof is
# een gegeven, geen puzzel.

def _plaatopzetten(hoogte=12, breedte=12):
    """Alle geldige (rij, kol_erts, kol_furnace, uitgang) voor B.004.

    `uitgang` is de zijde waar de platen de furnace verlaten: OOST of NOORD.
    Daardoor staat de tweede inserter niet altijd in dezelfde richting -- de
    agent moet de cel én de draaiing lezen, niet één gewoonte herhalen.

    Voorwaarden, allemaal geometrie:
      - drill 3x3 verankert op (rij-1, kol_erts) en past op het bord
      - de coal-kist staat 3 rijen onder de uitvoerrij, met de stook-inserter
        ertussen -- die twee moeten er ook op passen
      - tussen de uitvoertegel van de drill en de iron-inserter past minstens
        één belttegel
      - de platenkist past achter de gekozen uitgang
    """
    uit = []
    fh, fw = int(GROOTTE_H[FURNACE]), int(GROOTTE_W[FURNACE])
    for rij in range(1, hoogte - 3):
        for ke in range(0, breedte - 2):
            for kf in range(ke + DRILL_W + 2, breedte - fw):
                # oost: inserter op kf+fw, kist op kf+fw+1
                if kf + fw + 1 < breedte:
                    uit.append((rij, ke, kf, OOST))
                # noord: inserter boven de furnace, kist daarboven
                if rij - 2 >= 0:
                    uit.append((rij, ke, kf, NOORD))
    return np.array(uit, np.int64)


PLAATOPZETTEN = _plaatopzetten()


def b004(cfg=None, budget=6, **kw):
    """B.004 -- de plaatketen: waar horen de twee inserters?

    Alles staat er behalve de inserters die het erts in de furnace doen en de
    platen eruit halen. De agent krijgt **alleen inserters** in zijn palette,
    dus de vraag is niet wat maar waar en welke kant op.

    De coal-toevoer is voorgebouwd en de kist raakt niet leeg
    (`sim.chest_bron`): brandstof is een gegeven. Zonder die keuze zou de
    task drie zetten vragen en van de klif vallen die F13 beschrijft.

    De uitgang van de furnace ligt niet vast -- oost of noord -- dus de
    tweede inserter staat niet elke keer dezelfde kant op.
    """
    kw.setdefault("palette", {INSERTER})

    def prebuild(e):
        n, H, W = e.sim.N, e.cfg.height, e.cfg.width
        rng = e.sim.rng
        fh, fw = int(GROOTTE_H[FURNACE]), int(GROOTTE_W[FURNACE])

        keuze = PLAATOPZETTEN[rng.integers(0, len(PLAATOPZETTEN), size=n)]
        rij, ke, kf, uitgang = keuze[:, 0], keuze[:, 1], keuze[:, 2], keuze[:, 3]
        env = np.arange(n)

        _zet_erts(e.sim, rij, ke)

        # -- de vaste delen: drill, belts, furnace, coal-bron + stoker -------
        y, x, ent, d, ev = [], [], [], [], []

        def voeg(yy, xx, ee, dd):
            y.append(np.asarray(yy)); x.append(np.asarray(xx))
            ent.append(np.full(len(np.atleast_1d(yy)), ee, np.int8))
            d.append(np.asarray(dd) if np.ndim(dd) else np.full(n, dd))
            ev.append(env)

        voeg(rij - DRILL_H // 2, ke, DRILL, OOST)
        voeg(rij, kf, FURNACE, OOST)
        voeg(rij + fh + 1, kf, CHEST, OOST)          # coal-bron
        voeg(rij + fh, kf, INSERTER, NOORD)          # stookt omhoog

        # belts van de uitvoertegel tot vlak voor de iron-inserter
        kandidaat = np.arange(W)[None, :]
        lo = (ke + DRILL_W)[:, None]
        hi = (kf - 2)[:, None]
        e_b, x_b = np.nonzero((kandidaat >= lo) & (kandidaat <= hi))
        y.append(rij[e_b]); x.append(x_b)
        ent.append(np.full(len(x_b), BELT, np.int8))
        d.append(np.full(len(x_b), OOST)); ev.append(e_b)

        # de platenkist, achter de gekozen uitgang
        naar_oost = uitgang == OOST
        kist_y = np.where(naar_oost, rij, rij - 2)
        kist_x = np.where(naar_oost, kf + fw + 1, kf)
        voeg(kist_y, kist_x, CHEST, OOST)

        env_a = np.concatenate(ev)
        y_a, x_a = np.concatenate(y), np.concatenate(x)
        ent_a, d_a = np.concatenate(ent), np.concatenate(d)
        _plaats(e.sim, env_a, y_a, x_a, ent_a, d_a)
        e.sim.chest_bron[env, rij + fh + 1, kf] = COAL

        # -- wat de agent moet plaatsen: de twee inserters -------------------
        ins_y = np.concatenate([rij, np.where(naar_oost, rij, rij - 1)])
        ins_x = np.concatenate([kf - 1, np.where(naar_oost, kf + fw, kf)])
        ins_d = np.concatenate([np.full(n, OOST),
                                np.where(naar_oost, OOST, NOORD)])
        doel_env = np.concatenate([env, env])

        (e.doel_y, e.doel_x, e.doel_ent, e.doel_dir, e.doel_geldig) = _groepeer(
            n, np.concatenate([env_a, doel_env]),
            np.concatenate([y_a, ins_y]), np.concatenate([x_a, ins_x]),
            np.concatenate([ent_a, np.full(2 * n, INSERTER, np.int8)]),
            np.concatenate([d_a, ins_d]))
        e.rij_drill, e.kol_erts, e.kol_furnace, e.uitgang = rij, ke, kf, uitgang
        zet_doel_afstand(e.sim, kist_y, kist_x)

    return Task(prebuild, budget=budget, doelplan=True, target_item=PLATE,
                cfg=cfg or Config(height=12, width=12, ore_patch=ORE_PATCH),
                **kw)



def _ketenbouw(tabel):
    """Prebuild voor een task waar de agent de BELTS zelf legt.

    Alles staat er behalve de belts -- op de eerste na, die op de uitvoertegel
    van de drill ligt. Die uitzondering is geen detail: een item dat nergens
    heen kan beweegt niet, dus zonder die belt levert ook een verder correcte
    keten nog nul op.

    `tabel` is het enige verschil tussen B.005 en C.001: een vaste opzet of
    een die per wereld verspringt. Callable, zodat een tabel die van de
    bordgrootte afhangt pas bij de reset uitgerekend wordt.
    """
    def prebuild(e):
        n, H, W = e.sim.N, e.cfg.height, e.cfg.width
        t = tabel(H, W) if callable(tabel) else tabel
        keuze = t[e.sim.rng.integers(0, len(t), size=n)]
        rij_d, kol_e, rij_k, kol_k = (keuze[:, 0], keuze[:, 1],
                                      keuze[:, 2], keuze[:, 3])
        _zet_erts(e.sim, rij_d, kol_e)
        env, y, x, ent, d = _keten(rij_d, rij_k, H, kol_e, kol_k, W)

        eerste = (ent == BELT) & (y == rij_d[env]) & (x == (kol_e + DRILL_W)[env])
        weg = (ent == BELT) & ~eerste

        _plaats(e.sim, env[~weg], y[~weg], x[~weg], ent[~weg], d[~weg])
        (e.doel_y, e.doel_x, e.doel_ent, e.doel_dir,
         e.doel_geldig) = _groepeer(n, env, y, x, ent, d)
        e.rij_drill, e.rij_kist = rij_d, rij_k
        e.kol_erts, e.kol_kist = kol_e, kol_k
        zet_doel_afstand(e.sim, rij_k, kol_k)
    return prebuild


def b005(cfg=None, budget=16, **kw):
    """B.005 -- bouw de keten zelf: drill, eerste belt, inserter en kist staan.

    Koens opzet (2026-08-08), en fundamenteel anders dan B.001 t/m B.003. Daar
    ontbreekt **één** cel, en dat is per constructie alles-of-niets: één tegel
    ernaast is even waardeloos als de verste hoek (F34). Hier bouwt de agent
    de keten **stuk voor stuk**, en brengt elke correcte belt het erts een
    tegel verder -- er is dus iets om op te klimmen.

    De eerste belt staat er al, en dat is geen detail: een item dat nergens
    heen kan beweegt niet, dus zonder die belt levert de eerste zet van de
    agent nog steeds nul op.

    Bedoeld om te draaien **met `transport_bonus`**. Zonder dichte beloning is
    de vloer nul (meerdere juiste zetten, F13) en leert PPO per definitie
    niets; met alleen de bonus maar zonder opbouwtaak is er geen helling. De
    twee horen bij elkaar.
    """
    kw.setdefault("palette", {BELT})
    return Task(_ketenbouw(opzetten_voor), budget=budget, doelplan=True,
                target_item=ORE,
                cfg=cfg or Config(height=12, width=12, ore_patch=ORE_PATCH),
                **kw)


# ------------------------------------------------------------- de C-ladder
#
# De B-ladder is gemeten met een masker dat alleen op entiteitstype keek. Dat
# bleek de policy zijn eigen zetten te laten herhalen tot het budget op was
# (F37). De C-ladder begint opnieuw op het gerepareerde masker, dus C-getallen
# en B-getallen zijn niet onderling vergelijkbaar -- de random vloer verschilt
# al met een factor 5 op B.003.

def c001(cfg=None, budget=8, **kw):
    """C.001 -- de vaste keten, vier ontbrekende belts op een rij.

    Koens opzet (2026-08-09). B.001 met één verschil: niet één belttegel
    ontbreekt maar vier. Drill, de eerste belt op zijn uitvoertegel, inserter
    en kist staan er; de agent legt (7,5) tot en met (7,8).

    **Waarom dit een andere vraag stelt dan B.001.** Daar is één zet goed of
    fout en bestaat er niets tussenin -- één tegel ernaast scoort even veel
    als de verste hoek (F34). Hier brengt elke belt het erts een tegel verder,
    dus er is een helling. Maar alleen in één richting: een belt op (7,8)
    zonder (7,5) t/m (7,7) vervoert nog steeds niets, dus de agent moet van
    links naar rechts bouwen.

    De opzet ligt vast, dus er valt niets te generaliseren. Dat is opzet: de
    enige vraag is of hij een KETEN leert bouwen in plaats van één cel te
    raden. Verspringt de opzet ook nog, dan zijn dat twee vragen tegelijk.

    Budget 8 voor 4 zetten -- dubbel, net als B.001 zes geeft voor één.
    """
    kw.setdefault("palette", {BELT})
    return Task(_ketenbouw(VASTE_OPZET), budget=budget, doelplan=True,
                target_item=ORE,
                cfg=cfg or Config(height=12, width=12, ore_patch=ORE_PATCH),
                **kw)


# ------------------------------------------------------------- de G-ladder
#
# De C-ladder legt de kist ergens op het bord en zegt "bouw ernaartoe". Dat is
# een NIET-LOKALE taak: om te weten welke kant je op moet, moet je het hele
# bord zien. De Linear-kop kan dat en de conv-kop niet, en daar loopt de
# conv-kop op vast (F47: 2,04x, muur op afstand 2, ongeacht budget of bereik).
#
# Maar die niet-lokaliteit is een eigenschap van onze opzet, niet van het
# spel. In Factorio kies je zelf waar de kist komt; je bouwt lokaal omdat je
# het lokaal maakt. De G-ladder is daarop gebouwd: het doel ligt altijd op
# vaste, korte afstand, en de agent hoeft alleen zijn directe omgeving te
# lezen. Daarmee wordt de conv-kop bruikbaar -- en die is de enige die
# schaalt: 19,9M parameters op 12x12 wordt 5,1 miljard op 48x48, tegen 8.640
# voor de conv, ongeacht bordgrootte.

# Verschuiving per richting: noord, oost, zuid, west.
_DY = np.array([-1, 0, 1, 0], np.int64)
_DX = np.array([0, 1, 0, -1], np.int64)


def _drill_uitvoer(anker_y, anker_x, richting):
    """Waar een 3x3-drill zijn erts neerlegt: het midden van zijn voorzijde.

    Afgeleid, niet ingetypt: verandert de grootte van de drill, dan schuift
    dit mee. Gecontroleerd tegen `sim.uit` in
    `test_g001_uitvoer_klopt_met_de_simulator`.
    """
    mid = DRILL_H // 2
    y = anker_y + np.where(richting == 0, -1,
                           np.where(richting == 2, DRILL_H, mid))
    x = anker_x + np.where(richting == 3, -1,
                           np.where(richting == 1, DRILL_W, mid))
    return y, x


def g_opzetten(hoogte=12, breedte=12, afstand=3):
    """Alle (anker_y, anker_x, richting) waar de hele keten op past.

    De keten loopt vanaf de uitvoertegel `afstand + 2` cellen door: de belts
    die de agent legt, dan de inserter, dan de kist. Alles moet op het bord
    liggen, en het ertsveld komt onder het anker zodat de hoekvoorwaarde van
    `place()` altijd gehaald wordt.
    """
    uit = []
    for d in range(4):
        for ay in range(hoogte - DRILL_H + 1):
            for ax in range(breedte - DRILL_W + 1):
                uy, ux = _drill_uitvoer(np.int64(ay), np.int64(ax), np.int64(d))
                ey = uy + _DY[d] * (afstand + 2)
                ex = ux + _DX[d] * (afstand + 2)
                if (0 <= uy < hoogte and 0 <= ux < breedte
                        and 0 <= ey < hoogte and 0 <= ex < breedte):
                    uit.append((ay, ax, d))
    return np.array(uit, np.int64)


def g001(cfg=None, budget=6, afstand=3, **kw):
    """G.001 -- drie tegels rechtdoor, in alle vier de richtingen.

    Koens opzet (2026-08-09). Drill, de belt op zijn uitvoertegel, de inserter
    en de kist staan er; de agent legt de drie belts ertussen. De hele keten
    ligt op één lijn in de richting waar de drill naar wijst.

    **Alle vier de richtingen vanaf de eerste stap, gelijk verdeeld.** Dat is
    niet uitstelbaar: de C-reeks liet zien dat een policy "bouw naar rechts"
    leert zodra dat statistisch loont, en afleren is duur -- de overgang
    B.001 -> B.002 kostte 250k steps aan het afbreken van precies zo'n
    vuistregel.

    Een convolutie is translatie-equivariant maar **niet rotatie-equivariant**,
    dus vier richtingen zijn voor de conv-kop vier patronen om te leren. Dat is
    hier bewust niet weggenomen met augmentatie of canonicalisatie: eerst meten
    of het nodig is. Blijkt het dat wel, dan is dat een aparte wijziging met
    een eigen meting -- en het terugdraaien van een gecanonicaliseerde actie is
    precies waar een off-by-one stil faalt.

    `afstand` is de as om later aan te draaien (3 -> 4 -> 6), één tegelijk.
    """
    kw.setdefault("palette", {BELT})

    def prebuild(e):
        n, H, W = e.sim.N, e.cfg.height, e.cfg.width
        rng = e.sim.rng
        tabel = g_opzetten(H, W, afstand)

        # Richting eerst en uniform, dan pas een anker daarbinnen: uit de hele
        # tabel trekken zou de richtingen ongelijk verdelen zodra er van de ene
        # meer plekken passen dan van de andere.
        d = rng.integers(0, 4, size=n)
        keuze = np.empty((n, 3), np.int64)
        for r in range(4):
            groep = tabel[tabel[:, 2] == r]
            k = d == r
            if k.any():
                keuze[k] = groep[rng.integers(0, len(groep), size=int(k.sum()))]
        ay, ax, d = keuze[:, 0], keuze[:, 1], keuze[:, 2]

        _zet_erts(e.sim, ay, ax)
        uy, ux = _drill_uitvoer(ay, ax, d)
        env = np.arange(n)

        # -- wat er staat: drill, de eerste belt, inserter, kist -------------
        y = [ay, uy, uy + _DY[d] * (afstand + 1), uy + _DY[d] * (afstand + 2)]
        x = [ax, ux, ux + _DX[d] * (afstand + 1), ux + _DX[d] * (afstand + 2)]
        ent = [np.full(n, t, np.int8) for t in (DRILL, BELT, INSERTER, CHEST)]
        _plaats(e.sim, np.tile(env, 4), np.concatenate(y), np.concatenate(x),
                np.concatenate(ent), np.tile(d, 4))

        # -- het doelplan: alles, inclusief wat de agent nog moet leggen ------
        stap = np.arange(1, afstand + 1)
        by = uy[:, None] + _DY[d][:, None] * stap[None]
        bx = ux[:, None] + _DX[d][:, None] * stap[None]
        e.doel_y = np.concatenate([np.stack(y, 1), by], axis=1)
        e.doel_x = np.concatenate([np.stack(x, 1), bx], axis=1)
        e.doel_ent = np.concatenate(
            [np.stack([np.full(n, t, np.int8)
                       for t in (DRILL, BELT, INSERTER, CHEST)], 1),
             np.full((n, afstand), BELT, np.int8)], axis=1)
        e.doel_dir = np.repeat(d[:, None], 4 + afstand, axis=1)
        e.doel_geldig = np.ones_like(e.doel_ent, bool)

        e.rij_drill, e.kol_erts = ay, ax
        e.rij_kist = y[3]
        e.kol_kist = x[3]
        e.richting = d
        zet_doel_afstand(e.sim, y[3], x[3])

    return Task(prebuild, budget=budget, doelplan=True, target_item=ORE,
                cfg=cfg or Config(height=12, width=12, ore_patch=ORE_PATCH),
                **kw)


def g002(cfg=None, **kw):
    """G.002 -- als G.001, maar vier tegels in plaats van drie.

    Eén as opgerekt en verder niets. Elke as kost: C.001 met vaste opzet haalde
    0,9995, C.002 met verspringende opzet 0,7202. Twee assen tegelijk maakt het
    verschil niet toewijsbaar.
    """
    return g001(cfg=cfg, budget=8, afstand=4, **kw)


def g003(cfg=None, **kw):
    """G.003 -- zes tegels. Dezelfde as, verder opgerekt."""
    return g001(cfg=cfg, budget=12, afstand=6, **kw)


# ------------------------------------------------------------- de H-ladder
#
# De G-ladder legt de kist recht voor de drill; de agent hoeft alleen door te
# leggen. De H-ladder schuift hem opzij, zodat de keten moet AFBUIGEN. Zie
# docs/H-LADDER.md voor het ontwerp en de tekening waar deze geometrie uit
# volgt.
#
# Wat H.001 als eerste meet is niet de bocht maar WELKE regel de G-policy
# geleerd heeft. "Bouw naar de kist" en "bouw rechtdoor in de drillrichting"
# verklaren elke G-run even goed, want daar vielen ze altijd samen. Hier niet.


def h_opzetten(hoogte=12, breedte=12, afstand=3, offsets=(-1, 0, 1)):
    """Alle (anker_y, anker_x, richting, offset) waar de hele keten op past.

    De keten loopt `afstand` cellen vooruit, dan `|offset|` cellen opzij, dan
    de inserter en de kist -- allebei nog een cel verder vooruit. Alles moet
    binnen het bord vallen.
    """
    uit = []
    for d in range(4):
        for off in offsets:
            for ay in range(hoogte - DRILL_H + 1):
                for ax in range(breedte - DRILL_W + 1):
                    uy, ux = _drill_uitvoer(np.int64(ay), np.int64(ax),
                                            np.int64(d))
                    ky, kx = _h_kist(uy, ux, d, off, afstand)
                    # tussenliggende hoekpunten tellen ook mee
                    hy = uy + _DY[d] * afstand
                    hx = ux + _DX[d] * afstand
                    if all(0 <= v < hoogte for v in (uy, hy, ky)) and \
                       all(0 <= v < breedte for v in (ux, hx, kx)):
                        uit.append((ay, ax, d, off))
    return np.array(uit, np.int64)


def _h_kist(uy, ux, d, off, afstand):
    """Waar de kist ligt: `afstand` vooruit, `off` opzij, dan twee vooruit
    (inserter + kist). Werkt op scalars en op arrays."""
    p = (d + 1) % 4                       # 90 graden met de klok mee
    y = uy + _DY[d] * (afstand + 2) + _DY[p] * off
    x = ux + _DX[d] * (afstand + 2) + _DX[p] * off
    return y, x


def h001(cfg=None, budget=8, afstand=3, offsets=(-1, 0, 1), **kw):
    """H.001 -- de kist ligt één tegel naast de lijn (offset -1, 0 of +1).

    Koens opzet (2026-08-09), zie docs/H-LADDER.md §6.1. Vier windrichtingen
    maal drie offsets is twaalf patronen, gelijk verdeeld.

    **Offset 0 blijft in de mix**, en dat is geen detail: dan blijft rechtdoor
    lonend waar het klopt en hoeft de policy zijn beste regel niet te
    verwerpen maar uit te breiden. Alleen +-1 aanbieden zou hem dwingen af te
    leren, en dat is duur -- de overgang B.001 -> B.002 kostte 250k steps aan
    precies zo'n vuistregel.

    **De inserter volgt uit de LAATSTE BELT, niet uit de drillrichting.** Dat
    is de val uit H-LADDER.md §7.1 en hij is stil: `place()` accepteert een
    verkeerd gedraaide inserter zonder morren, de render ziet er goed uit, en
    de kist blijft leeg. Gemeten: laatste belt zuid met een inserter naar het
    oosten geeft 0 erts, met een inserter naar het zuiden 29.

    Er is **meer dan één goede route** -- laat afbuigen of meteen -- en beide
    kosten evenveel belts. Het doelplan legt er één vast als referentie voor
    `ScriptedAgent`; de reward hangt er niet van af (H-LADDER.md §3.2), zolang
    `nabij_bonus` op nul blijft.
    """
    kw.setdefault("palette", {BELT})

    def prebuild(e):
        n, H, W = e.sim.N, e.cfg.height, e.cfg.width
        rng = e.sim.rng
        tabel = h_opzetten(H, W, afstand, offsets)

        # Richting en offset eerst uniform, dan pas een anker daarbinnen: uit
        # de hele tabel trekken zou de combinaties scheef verdelen zodra er
        # van de ene meer plekken passen dan van de andere.
        d = rng.integers(0, 4, size=n)
        off = np.asarray(offsets)[rng.integers(0, len(offsets), size=n)]
        keuze = np.empty((n, 4), np.int64)
        for r in range(4):
            for o in offsets:
                groep = tabel[(tabel[:, 2] == r) & (tabel[:, 3] == o)]
                k = (d == r) & (off == o)
                if k.any():
                    keuze[k] = groep[rng.integers(0, len(groep),
                                                  size=int(k.sum()))]
        ay, ax, d, off = keuze[:, 0], keuze[:, 1], keuze[:, 2], keuze[:, 3]
        p = (d + 1) % 4

        _zet_erts(e.sim, ay, ax)
        uy, ux = _drill_uitvoer(ay, ax, d)
        env = np.arange(n)

        # -- de route: `afstand` vooruit, dan |off| opzij ---------------------
        stap = np.arange(1, afstand + 1)
        by = uy[:, None] + _DY[d][:, None] * stap[None]
        bx = ux[:, None] + _DX[d][:, None] * stap[None]
        # de laatste rechte belt buigt af zodra er een offset is
        bd = np.repeat(d[:, None], afstand, axis=1)
        buigt = off != 0
        # De bochtcel wijst naar de kant waar de kist ligt -- `p` bij een
        # positieve offset, de tegenovergestelde richting bij een negatieve.
        # Altijd `p` gebruiken laat de belt bij offset -1 van de keten AF
        # wijzen: `place()` accepteert dat, de render ziet er goed uit, en de
        # kist blijft leeg (H-LADDER.md §7.1).
        heen = np.where(off > 0, p, (p + 2) % 4)
        bd[buigt, -1] = heen[buigt]

        oy = by[:, -1:] + _DY[p][:, None] * np.sign(off)[:, None]
        ox = bx[:, -1:] + _DX[p][:, None] * np.sign(off)[:, None]
        # bij offset 0 valt die cel samen met de laatste rechte belt; hem toch
        # meenemen zou hem dubbel tellen in min_zetten
        heeft_bocht = off != 0
        ly = np.where(heeft_bocht, oy[:, 0], by[:, -1])
        lx = np.where(heeft_bocht, ox[:, 0], bx[:, -1])

        iy, ix = ly + _DY[d], lx + _DX[d]
        ky, kx = iy + _DY[d], ix + _DX[d]

        # -- wat er staat: drill, de eerste belt, inserter, kist -------------
        vast_y = [ay, uy, iy, ky]
        vast_x = [ax, ux, ix, kx]
        vast_e = [np.full(n, t, np.int8)
                  for t in (DRILL, BELT, INSERTER, CHEST)]
        # De inserter krijgt richting `d`: hij staat één cel vooruit van de
        # laatste belt en pakt dus van achteren. Zou hij de drillrichting
        # volgen op een afgebogen keten, dan pakt hij van een lege cel.
        vast_d = [d, d, d, d]
        _plaats(e.sim, np.tile(env, 4), np.concatenate(vast_y),
                np.concatenate(vast_x), np.concatenate(vast_e),
                np.concatenate(vast_d))

        # -- het doelplan: vaste delen + de belts die de agent moet leggen ----
        doel_y = [np.stack(vast_y, 1), by]
        doel_x = [np.stack(vast_x, 1), bx]
        doel_e = [np.stack(vast_e, 1), np.full((n, afstand), BELT, np.int8)]
        doel_d = [np.stack(vast_d, 1), bd]
        doel_g = [np.ones((n, 4), bool), np.ones((n, afstand), bool)]
        # de bochtcel bestaat alleen bij offset != 0
        doel_y.append(oy); doel_x.append(ox)
        doel_e.append(np.full((n, 1), BELT, np.int8))
        doel_d.append(d[:, None])
        doel_g.append(heeft_bocht[:, None])

        e.doel_y = np.concatenate(doel_y, axis=1)
        e.doel_x = np.concatenate(doel_x, axis=1)
        e.doel_ent = np.concatenate(doel_e, axis=1)
        e.doel_dir = np.concatenate(doel_d, axis=1)
        e.doel_geldig = np.concatenate(doel_g, axis=1)

        e.rij_drill, e.kol_erts = ay, ax
        e.rij_kist, e.kol_kist = ky, kx
        e.richting, e.offset = d, off
        zet_doel_afstand(e.sim, ky, kx)

        # Welk deelprobleem elke wereld is. PPO logt hierop uit, zodat tijdens
        # de training zichtbaar wordt of een patroon nooit gevonden is of
        # gevonden en weer verloren -- en dat onderscheid bepaalt of het een
        # exploratie- of een interferentieprobleem is.
        idx = np.searchsorted(np.asarray(offsets), off)
        e._patroon_id = d * len(offsets) + idx
        e._patroon_namen = [f"{r}{o:+d}" for r in ("N", "O", "Z", "W")
                            for o in offsets]

    return Task(prebuild, budget=budget, doelplan=True, target_item=ORE,
                cfg=cfg or Config(height=12, width=12, ore_patch=ORE_PATCH),
                **kw)


def c002(cfg=None, budget=16, **kw):
    """C.002 -- C.001 met een opzet die per wereld verspringt.

    **Dit is dezelfde task als B.005**, en dat is geen slordigheid maar de
    kern van het experiment: B.005 kwam op het oude masker niet boven 0,06 uit
    (F35), en de vraag is of dezelfde opgave mét het gerepareerde masker en
    een dichte beloning wél leerbaar is. Dezelfde task, andere omstandigheden
    -- zo is het verschil toewijsbaar.

    De aparte naam staat er omdat de ladders los meten: B-getallen komen van
    het oude masker, C-getallen van het nieuwe. Ze in één rij zetten zou
    suggereren dat ze vergelijkbaar zijn, en de random vloer alleen al
    verschilt met een factor twee.

    Waarom dit ná C.001 komt: daar ligt de wereld vast, dus een policy kan hem
    memoriseren -- en dat deed hij ook, gemeten 0,043 op een variabele opzet
    tegen een vloer van 0,082 (F39). Hier moet hij de observatie lezen.
    """
    return b005(cfg=cfg, budget=budget, **kw)


# ------------------------------------------------------------- de I-ladder
#
# Drill en kist staan VOLLEDIG VRIJ op het bord, in alle vier de richtingen.
# Dat is geen parameter van H.001 maar een andere taak: daar lag de kist op
# (afstand, offset) van de uitvoertegel, en die parametrisering is een
# vereenvoudiging van ons, geen eigenschap van het spel.
#
# C.002 deed iets vergelijkbaars en daar liep de conv-head op vast (F47:
# 2,04x, ongeacht budget of receptief veld). Twee verschillen: C.002 eist dat
# de kist rechts van het erts ligt, dus de keten loopt daar altijd dezelfde
# kant op -- geen richtingvariatie. En de observatie kent inmiddels de
# relatieve richting naar het doel, wat de taak lokaal maakt. Of dat genoeg
# is, is precies de vraag.

_I_CACHE = {}


def _i_bfs(start, doel, verboden, hoogte, breedte):
    """Kortste pad van `start` naar `doel` over vrije cellen, 4-verbonden.

    BFS en geen L-vorm: een L dekt 98,8 % van de opzetten, de rest vraagt een
    omweg om de drill. Met BFS is elke opzet bruikbaar, en het pad is het
    kortste, zodat `min_zetten` klopt. U-vormen en langere omwegen komen er
    vanzelf uit -- het pad is niet aan een vorm gebonden.
    """
    from collections import deque
    if start == doel:
        return [start]
    q, vorig = deque([start]), {start: None}
    while q:
        y, x = q.popleft()
        for dy, dx in zip((-1, 0, 1, 0), (0, 1, 0, -1)):
            n = (y + dy, x + dx)
            if not (0 <= n[0] < hoogte and 0 <= n[1] < breedte):
                continue
            if n in vorig or n in verboden:
                continue
            vorig[n] = (y, x)
            if n == doel:
                pad = [n]
                while vorig[pad[-1]] is not None:
                    pad.append(vorig[pad[-1]])
                return pad[::-1]
            q.append(n)
    return None


def _richting_naar(van, naar):
    """Windrichting van een cel naar de aangrenzende volgende."""
    return {(-1, 0): 0, (0, 1): 1, (1, 0): 2, (0, -1): 3}[
        (naar[0] - van[0], naar[1] - van[1])]


def i_opzetten(hoogte=12, breedte=12, min_manhattan=4):
    """Elke (drill, richting, kist) met zijn kortste route, als arrays.

    Eenmalig ~4 s voor een 12x12 bord, daarna gecachet. Dat mag: dit draait
    niet per reset maar één keer per bordgrootte.

    De uitvoertegel blijft van de rand af (`[1, hoogte-2] x [1, breedte-2]`),
    anders heeft de keten geen kant op. `min_manhattan` houdt triviale werelden
    eruit waar de kist naast de uitvoertegel ligt.
    """
    sleutel = (hoogte, breedte, min_manhattan)
    if sleutel in _I_CACHE:
        return _I_CACHE[sleutel]

    DY, DX = (-1, 0, 1, 0), (0, 1, 0, -1)
    rijen = []
    for ay in range(hoogte - DRILL_H + 1):
        for ax in range(breedte - DRILL_W + 1):
            drill = {(ay + dy, ax + dx)
                     for dy in range(DRILL_H) for dx in range(DRILL_W)}
            for d in range(4):
                uy, ux = _drill_uitvoer(np.int64(ay), np.int64(ax), np.int64(d))
                uy, ux = int(uy), int(ux)
                if not (1 <= uy <= hoogte - 2 and 1 <= ux <= breedte - 2):
                    continue
                for ky in range(hoogte):
                    for kx in range(breedte):
                        if (ky, kx) in drill or (ky, kx) == (uy, ux):
                            continue
                        if abs(ky - uy) + abs(kx - ux) < min_manhattan:
                            continue
                        beste = None
                        for di in range(4):
                            iy, ix = ky - DY[di], kx - DX[di]
                            if not (0 <= iy < hoogte and 0 <= ix < breedte):
                                continue
                            if (iy, ix) in drill:
                                continue
                            ly, lx = iy - DY[di], ix - DX[di]
                            if not (0 <= ly < hoogte and 0 <= lx < breedte):
                                continue
                            if (ly, lx) in drill or (ly, lx) == (ky, kx):
                                continue
                            pad = _i_bfs((uy, ux), (ly, lx),
                                         drill | {(ky, kx), (iy, ix)},
                                         hoogte, breedte)
                            if pad and (beste is None or len(pad) < len(beste[1])):
                                beste = (di, pad, (iy, ix))
                        if beste:
                            rijen.append((ay, ax, d, ky, kx, beste[0],
                                          beste[2], beste[1]))
    if not rijen:
        raise ValueError(f"geen opzetten voor {hoogte}x{breedte}, "
                         f"min_manhattan {min_manhattan}")

    maxlen = max(len(r[7]) for r in rijen)
    n = len(rijen)
    uit = {
        "anker_y": np.array([r[0] for r in rijen], np.int64),
        "anker_x": np.array([r[1] for r in rijen], np.int64),
        "richting": np.array([r[2] for r in rijen], np.int64),
        "kist_y": np.array([r[3] for r in rijen], np.int64),
        "kist_x": np.array([r[4] for r in rijen], np.int64),
        "ins_dir": np.array([r[5] for r in rijen], np.int64),
        "ins_y": np.array([r[6][0] for r in rijen], np.int64),
        "ins_x": np.array([r[6][1] for r in rijen], np.int64),
        "route_y": np.zeros((n, maxlen), np.int64),
        "route_x": np.zeros((n, maxlen), np.int64),
        "route_dir": np.zeros((n, maxlen), np.int64),
        "route_len": np.array([len(r[7]) for r in rijen], np.int64),
        "maxlen": maxlen,
    }
    for i, r in enumerate(rijen):
        pad, ins = r[7], r[6]
        for j, cel in enumerate(pad):
            uit["route_y"][i, j], uit["route_x"][i, j] = cel
            # elke belt wijst naar de volgende cel; de laatste naar de inserter
            volgend = pad[j + 1] if j + 1 < len(pad) else ins
            uit["route_dir"][i, j] = _richting_naar(cel, volgend)
        # padding herhaalt de laatste cel, zodat een index buiten de route
        # nooit naar (0,0) wijst en per ongeluk iets op het bord raakt
        for j in range(len(pad), maxlen):
            uit["route_y"][i, j], uit["route_x"][i, j] = pad[-1]
            uit["route_dir"][i, j] = uit["route_dir"][i, len(pad) - 1]
    _I_CACHE[sleutel] = uit
    return uit


def i001(cfg=None, budget=19, min_manhattan=4, **kw):
    """I.001 -- drill en kist volledig vrij, alle vier de richtingen.

    Koens opzet (2026-08-11). Drill met ertsveld ergens op het bord, de kist
    ergens anders, en de agent legt de keten ertussen.

    **De agent is vrij in de route.** Het doelplan legt de kortste vast als
    referentie voor `ScriptedAgent`, maar de reward hangt alleen af van wat er
    in de kist komt -- een U-vorm of een omweg scoort even goed zolang het erts
    aankomt. Zie H-LADDER.md §3.2: het doelplan bepaalt de LENGTE, voor de
    normalisatie van de klaar-bonus, niet de cellen.

    Budget 19 dekt de langste route in de tabel (18 belts). Dat kost
    gradient-stappen -- bij `n_envs 128` zijn het er 5 952 per 1M tegen 24 992
    bij budget 5 -- en dat is de prijs van volledige vrijheid.
    """
    kw.setdefault("palette", {BELT})

    def prebuild(e):
        n, H, W = e.sim.N, e.cfg.height, e.cfg.width
        t = i_opzetten(H, W, min_manhattan)
        idx = e.sim.rng.integers(0, len(t["anker_y"]), size=n)

        ay, ax = t["anker_y"][idx], t["anker_x"][idx]
        d = t["richting"][idx]
        ky, kx = t["kist_y"][idx], t["kist_x"][idx]
        iy, ix = t["ins_y"][idx], t["ins_x"][idx]
        idir = t["ins_dir"][idx]
        ry, rx = t["route_y"][idx], t["route_x"][idx]
        rdir, rlen = t["route_dir"][idx], t["route_len"][idx]

        _zet_erts(e.sim, ay, ax)
        env = np.arange(n)

        # -- wat er staat: drill, de belt op de uitvoertegel, inserter, kist --
        vast_y = [ay, ry[:, 0], iy, ky]
        vast_x = [ax, rx[:, 0], ix, kx]
        vast_e = [np.full(n, tp, np.int8)
                  for tp in (DRILL, BELT, INSERTER, CHEST)]
        # De inserter wijst naar de KIST, niet in de drillrichting: hij pakt
        # van de cel achter zich, en dat is de laatste belt (H-LADDER.md §7.1).
        vast_d = [d, rdir[:, 0], idir, idir]
        _plaats(e.sim, np.tile(env, 4), np.concatenate(vast_y),
                np.concatenate(vast_x), np.concatenate(vast_e),
                np.concatenate(vast_d))

        # -- het doelplan: de vaste delen plus de hele route ------------------
        geldig = np.arange(t["maxlen"])[None] < rlen[:, None]
        e.doel_y = np.concatenate([np.stack(vast_y, 1), ry], axis=1)
        e.doel_x = np.concatenate([np.stack(vast_x, 1), rx], axis=1)
        e.doel_ent = np.concatenate(
            [np.stack(vast_e, 1), np.full((n, t["maxlen"]), BELT, np.int8)],
            axis=1)
        e.doel_dir = np.concatenate([np.stack(vast_d, 1), rdir], axis=1)
        e.doel_geldig = np.concatenate([np.ones((n, 4), bool), geldig], axis=1)

        e.rij_drill, e.kol_erts = ay, ax
        e.rij_kist, e.kol_kist = ky, kx
        e.richting = d
        # Voor de per-patroon-logging: alleen de windrichting -- een offset
        # bestaat hier niet.
        e._patroon_id = d
        e._patroon_namen = ["N", "O", "Z", "W"]
        zet_doel_afstand(e.sim, ky, kx)

    return Task(prebuild, budget=budget, doelplan=True, target_item=ORE,
                cfg=cfg or Config(height=12, width=12, ore_patch=ORE_PATCH),
                **kw)


def i003(cfg=None, **kw):
    """I.003 -- I.001 zonder de pijlen. De ablatie van de richtingskanalen.

    Koens opzet (2026-08-11). Exact dezelfde wereld als I.001: zelfde
    opzettabel, zelfde budget, zelfde palette. Het enige verschil is dat
    `k_doel_dy` en `k_doel_dx` op nul staan in plaats van naar de kist te
    wijzen. Zelfde netwerkvorm dus, zelfde aantal kanalen -- een checkpoint
    van I.001 past er zonder migratie op, en de vergelijking meet puur wat
    die twee kanalen bijdragen.

    **`doelrichting` wordt hier HARD gezet, niet via `setdefault`.** Dat is
    een omkering van de normale voorrang: overal elders wint een CLI-vlag van
    een task-default. `scripts/train.py:build_env()` geeft `doelrichting`
    altijd expliciet mee, dus een `setdefault` zou stil overschreven worden en
    dan zou I.003 identiek aan I.001 draaien zonder dat iets dat meldt. Bij
    deze task zijn de pijlen geen instelling maar de definitie.
    """
    kw["doelrichting"] = False
    return i001(cfg=cfg, **kw)


FURNACE_H = int(GROOTTE_H[FURNACE])
FURNACE_W = int(GROOTTE_W[FURNACE])
_I2_CACHE = {}


def _buren_van(y, x, h, w, hoogte, breedte):
    """De cellen die aan een h x w-blok grenzen, met de kant waar ze liggen.

    Geeft (cel, richting-naar-het-blok): een inserter op die cel met die
    richting pakt van de cel áchter zich en zet in het blok.
    """
    uit = []
    for dx in range(w):
        uit.append(((y - 1, x + dx), 2))            # boven, wijst zuid
        uit.append(((y + h, x + dx), 0))            # onder, wijst noord
    for dy in range(h):
        uit.append(((y + dy, x - 1), 1))            # links, wijst oost
        uit.append(((y + dy, x + w), 3))            # rechts, wijst west
    return [(c, d) for c, d in uit
            if 0 <= c[0] < hoogte and 0 <= c[1] < breedte]


def _i2_opzet(rng, hoogte, breedte, min_route, max_route):
    """Eén I.002-opzet, of None als de trekking niet past.

    Sampling in plaats van enumeratie: drill x richting x furnace x kist zijn
    ruim zeven miljoen combinaties, en daar is de overgrote meerderheid van
    ongeldig. Trekken en valideren is goedkoper dan alles aflopen.
    """
    DY, DX = (-1, 0, 1, 0), (0, 1, 0, -1)
    ay = int(rng.integers(0, hoogte - DRILL_H + 1))
    ax = int(rng.integers(0, breedte - DRILL_W + 1))
    d = int(rng.integers(0, 4))
    uy, ux = _drill_uitvoer(np.int64(ay), np.int64(ax), np.int64(d))
    uy, ux = int(uy), int(ux)
    if not (1 <= uy <= hoogte - 2 and 1 <= ux <= breedte - 2):
        return None
    drill = {(ay + i, ax + j) for i in range(DRILL_H) for j in range(DRILL_W)}

    fy = int(rng.integers(0, hoogte - FURNACE_H + 1))
    fx = int(rng.integers(0, breedte - FURNACE_W + 1))
    oven = {(fy + i, fx + j) for i in range(FURNACE_H) for j in range(FURNACE_W)}
    if oven & drill or (uy, ux) in oven:
        return None

    ky = int(rng.integers(0, hoogte))
    kx = int(rng.integers(0, breedte))
    if (ky, kx) in drill or (ky, kx) in oven or (ky, kx) == (uy, ux):
        return None

    # drie inserters rond de furnace: erts erin, platen eruit, coal erin
    buren = _buren_van(fy, fx, FURNACE_H, FURNACE_W, hoogte, breedte)
    buren = [(c, r) for c, r in buren
             if c not in drill and c != (ky, kx) and c != (uy, ux)]
    if len(buren) < 3:
        return None
    keuze = rng.permutation(len(buren))[:3]
    (i1, r1), (i2, r2), (st, rst) = [buren[k] for k in keuze]

    # inserter2 haalt UIT de furnace, dus hij wijst van de furnace af
    r2_uit = (r2 + 2) % 4
    start2 = (i2[0] + DY[r2_uit], i2[1] + DX[r2_uit])
    # de coal-bron ligt achter de stoker
    bron = (st[0] - DY[rst], st[1] - DX[rst])
    # waar route 1 eindigt: de cel achter inserter1
    eind1 = (i1[0] - DY[r1], i1[1] - DX[r1])

    vast = {i1, i2, st, bron, start2, (uy, ux), (ky, kx)} | drill | oven

    # inserter bij de kist: pakt van de cel erachter, zet in de kist
    kbuur = [(c, r) for c, r in _buren_van(ky, kx, 1, 1, hoogte, breedte)
             if c not in vast]
    if not kbuur:
        return None
    i3, r3 = kbuur[int(rng.integers(0, len(kbuur)))]
    eind2 = (i3[0] - DY[r3], i3[1] - DX[r3])

    # Eén centrale controle in plaats van een check per cel. Die losse checks
    # misten er stil twee -- de coal-bron en de kist-inserter mochten op de
    # uitvoertegel van de drill landen, waar `_plaats` ze daarna overschreef
    # met de voorgebouwde belt. De scripted agent bleef dan de rest van de
    # beurten dezelfde onmogelijke cel proberen: 98,0 % in plaats van 100 %.
    #
    # `entiteit` is alles wat er vast staat, `route` is elk uiteinde dat vrij
    # moet blijven. Niets mag elkaar raken.
    entiteit = [i1, i2, st, bron, i3, (ky, kx)]
    route = [(uy, ux), eind1, start2, eind2]
    if len(set(entiteit + route)) < len(entiteit) + len(route):
        return None
    for c in entiteit + route:
        if not (0 <= c[0] < hoogte and 0 <= c[1] < breedte):
            return None
        if c in drill or c in oven:
            return None

    blok = drill | oven | set(entiteit)
    # Een bovengrens is geen luxe: zonder hem lopen de twee routes samen op
    # tot 51 belts, en dan vraagt het budget 52 -- bij n_envs 128 blijven er
    # dan 2 400 gradient-stappen per 1M over, tegen 24 992 op H.001. De taak
    # zou niet aan de architectuur bezwijken maar aan het aantal updates.
    #
    # `start2` staat expliciet in de weg van route 1: die cel is de eerste,
    # VOORGEBOUWDE belt van route 2 en heeft daar zijn eigen richting. Loopt
    # route 1 er doorheen, dan overschrijft de agent hem en valt route 2 stil
    # -- zonder dat er iets illegaals gebeurt.
    pad1 = _i_bfs((uy, ux), eind1, blok | {start2}, hoogte, breedte)
    if pad1 is None or not (min_route <= len(pad1) <= max_route):
        return None
    pad2 = _i_bfs(start2, eind2, blok | set(pad1), hoogte, breedte)
    if pad2 is None or not (min_route <= len(pad2) <= max_route):
        return None
    return dict(ay=ay, ax=ax, d=d, fy=fy, fx=fx, ky=ky, kx=kx,
                i1=i1, r1=r1, i2=i2, r2=r2_uit, st=st, rst=rst, bron=bron,
                i3=i3, r3=r3, pad1=pad1, pad2=pad2)


def i2_opzetten(hoogte=12, breedte=12, min_route=3, max_route=8,
                n_doel=8000, seed=0):
    """`n_doel` geldige I.002-opzetten, gecachet per bordgrootte.

    Beide routes zitten erin: drill-uitvoer -> inserter bij de furnace, en
    furnace-uitgang -> inserter bij de kist. De eerste cel van BEIDE routes is
    voorgebouwd, want `instroom` erkent alleen een belt of drill als bron --
    een inserter die op een lege cel zet geeft geen instroom, dus zonder die
    voorgebouwde belt kan de agent de tweede route niet beginnen.
    """
    sleutel = (hoogte, breedte, min_route, max_route, n_doel, seed)
    if sleutel in _I2_CACHE:
        return _I2_CACHE[sleutel]

    rng = np.random.default_rng(seed)
    rijen, pogingen = [], 0
    while len(rijen) < n_doel and pogingen < n_doel * 200:
        pogingen += 1
        o = _i2_opzet(rng, hoogte, breedte, min_route, max_route)
        if o:
            rijen.append(o)
    if len(rijen) < n_doel // 2:
        raise ValueError(f"te weinig opzetten: {len(rijen)} in {pogingen} pogingen")

    n = len(rijen)
    m1 = max(len(r["pad1"]) for r in rijen)
    m2 = max(len(r["pad2"]) for r in rijen)
    uit = {"n": n, "m1": m1, "m2": m2}
    for k in ("ay", "ax", "d", "fy", "fx", "ky", "kx", "r1", "r2", "rst", "r3"):
        uit[k] = np.array([r[k] for r in rijen], np.int64)
    for k in ("i1", "i2", "st", "bron", "i3"):
        uit[k + "_y"] = np.array([r[k][0] for r in rijen], np.int64)
        uit[k + "_x"] = np.array([r[k][1] for r in rijen], np.int64)
    for tag, m, eind_ins in (("p1", m1, "i1"), ("p2", m2, "i3")):
        uit[tag + "_y"] = np.zeros((n, m), np.int64)
        uit[tag + "_x"] = np.zeros((n, m), np.int64)
        uit[tag + "_d"] = np.zeros((n, m), np.int64)
        uit[tag + "_len"] = np.array([len(r["pad1" if tag == "p1" else "pad2"])
                                      for r in rijen], np.int64)
        for i, r in enumerate(rijen):
            pad = r["pad1" if tag == "p1" else "pad2"]
            naar = r[eind_ins]
            for j, cel in enumerate(pad):
                uit[tag + "_y"][i, j], uit[tag + "_x"][i, j] = cel
                volgend = pad[j + 1] if j + 1 < len(pad) else naar
                uit[tag + "_d"][i, j] = _richting_naar(cel, volgend)
            for j in range(len(pad), m):
                uit[tag + "_y"][i, j], uit[tag + "_x"][i, j] = pad[-1]
                uit[tag + "_d"][i, j] = uit[tag + "_d"][i, len(pad) - 1]
    _I2_CACHE[sleutel] = uit
    return uit


def i002(cfg=None, budget=15, min_route=3, max_route=8, n_opzetten=8000,
         seed=0, **kw):
    """I.002 -- I.001 met een furnace ertussen: erts -> plaat.

    Koens opzet (2026-08-11). Alles staat vrij: drill, furnace en kist elk
    ergens op het bord, de drill in elke richting. De agent legt TWEE ketens:
    drill -> furnace en furnace -> kist. De kist telt PLATEN, geen erts, dus
    een halve oplossing scoort exact nul: pas als BEIDE ketens af zijn komt er
    reward. Met `transport_bonus` op 0 -- zoals I.001 draaide -- is er
    onderweg dus geen enkel dicht signaal. De random vloer is niettemin niet
    nul (0,0017 tegen 0,036 op I.001), dus er is gradient, maar twintig keer
    dunner.

    **De richtingskanalen blijven ongewijzigd** -- dat is de kern van de test.
    `k_doel_dy`/`k_doel_dx` wijzen naar de kist, dus naar het EINDdoel. Voor
    de eerste keten wijzen ze langs de furnace heen, niet ernaartoe. Of de
    agent daar toch de weg vindt is precies wat we meten: helpt een
    richtingssignaal dat maar de helft van de opgave beschrijft, of stuurt
    het de eerste keten juist voorbij de furnace?

    Voorgebouwd staat alles wat geen belt is, plus de EERSTE belt van beide
    routes. Die tweede is geen cadeau maar een noodzaak: `_instroom()` erkent
    alleen een belt (`sim.front`) en een drill (`sim.uit`) als bron, en een
    inserter die op een lege cel zet geeft dus geen instroom. Zonder die belt
    is er onder `--instroom` geen enkele geldige actie om route 2 te beginnen.
    """
    kw.setdefault("palette", {BELT})

    def prebuild(e):
        n, H, W = e.sim.N, e.cfg.height, e.cfg.width
        t = i2_opzetten(H, W, min_route, max_route, n_opzetten, seed)
        idx = e.sim.rng.integers(0, t["n"], size=n)
        g = lambda k: t[k][idx]

        ay, ax, d = g("ay"), g("ax"), g("d")
        fy, fx = g("fy"), g("fx")
        ky, kx = g("ky"), g("kx")
        p1y, p1x, p1d, l1 = g("p1_y"), g("p1_x"), g("p1_d"), g("p1_len")
        p2y, p2x, p2d, l2 = g("p2_y"), g("p2_x"), g("p2_d"), g("p2_len")

        _zet_erts(e.sim, ay, ax)
        env = np.arange(n)

        # De negen vaste entiteiten. Volgorde: drill, furnace, kist,
        # bron-kist, de drie inserters rond de furnace, de inserter bij de
        # kist, en de eerste belt van elke route.
        vast = [
            (ay, ax, DRILL, d),
            (fy, fx, FURNACE, np.zeros(n, np.int64)),
            (ky, kx, CHEST, np.zeros(n, np.int64)),
            (g("bron_y"), g("bron_x"), CHEST, np.zeros(n, np.int64)),
            (g("i1_y"), g("i1_x"), INSERTER, g("r1")),
            (g("i2_y"), g("i2_x"), INSERTER, g("r2")),
            (g("st_y"), g("st_x"), INSERTER, g("rst")),
            (g("i3_y"), g("i3_x"), INSERTER, g("r3")),
            (p1y[:, 0], p1x[:, 0], BELT, p1d[:, 0]),
            (p2y[:, 0], p2x[:, 0], BELT, p2d[:, 0]),
        ]
        _plaats(e.sim, np.tile(env, len(vast)),
                np.concatenate([v[0] for v in vast]),
                np.concatenate([v[1] for v in vast]),
                np.concatenate([np.full(n, v[2], np.int8) for v in vast]),
                np.concatenate([v[3] for v in vast]))

        # De brandstoftoevoer: een kist die COAL levert en niet leegraakt.
        # Zonder dit staat de furnace stil en komt er geen enkele plaat --
        # stil, zonder foutmelding (DEC-23).
        e.sim.chest_bron[:] = 0
        e.sim.chest_bron[env, g("bron_y"), g("bron_x")] = COAL

        # -- het doelplan: de vaste delen plus beide routes -------------------
        vy = np.stack([v[0] for v in vast], 1)
        vx = np.stack([v[1] for v in vast], 1)
        ve = np.stack([np.full(n, v[2], np.int8) for v in vast], 1)
        vd = np.stack([v[3] for v in vast], 1)
        ok1 = np.arange(t["m1"])[None] < l1[:, None]
        ok2 = np.arange(t["m2"])[None] < l2[:, None]
        e.doel_y = np.concatenate([vy, p1y, p2y], axis=1)
        e.doel_x = np.concatenate([vx, p1x, p2x], axis=1)
        e.doel_ent = np.concatenate(
            [ve, np.full((n, t["m1"] + t["m2"]), BELT, np.int8)], axis=1)
        e.doel_dir = np.concatenate([vd, p1d, p2d], axis=1)
        e.doel_geldig = np.concatenate(
            [np.ones((n, len(vast)), bool), ok1, ok2], axis=1)

        e.rij_drill, e.kol_erts = ay, ax
        e.rij_kist, e.kol_kist = ky, kx
        e.richting = d
        e._patroon_id = d
        e._patroon_namen = ["N", "O", "Z", "W"]
        zet_doel_afstand(e.sim, ky, kx)

    return Task(prebuild, budget=budget, doelplan=True, target_item=PLATE,
                cfg=cfg or Config(height=12, width=12, ore_patch=ORE_PATCH),
                **kw)


# De basisladder (DEC-15). Namen zonder beschrijving: wat een task doet
# staat in docs/CURRICULUM.md en nergens anders, zodat er maar één plek is
# die bijgewerkt moet worden.
TASKS = {
    "B.001": b001, "B.002": b002, "B.003": b003, "B.004": b004,
    "B.005": b005,
    "C.001": c001, "C.002": c002,
    "G.001": g001, "G.002": g002, "G.003": g003,
    "H.001": h001,
    "I.001": i001, "I.002": i002, "I.003": i003,
}

# De volgorde waarin getraind wordt. Elke task voegt precies één ding toe
# ten opzichte van de vorige; loopt er een mis, dan is toewijsbaar welke.
#
CURRICULUM = ["B.001", "B.002", "B.003", "B.004", "B.005"]

# De C-ladder loopt apart: hij is op het gerepareerde masker gebouwd (F37) en
# zijn getallen staan dus naast die van de B-ladder, niet erachter.
CURRICULUM_C = ["C.001", "C.002"]

# De G-ladder: LOKAAL bouwen. Het doel ligt altijd op vaste, korte
# afstand, dus de agent hoeft alleen zijn directe omgeving te lezen --
# en daarmee wordt de conv-kop bruikbaar, die als enige met de
# bordgrootte meeschaalt.
CURRICULUM_G = ["G.001", "G.002", "G.003"]

# De H-ladder: de kist ligt niet meer op de lijn, dus de keten moet
# afbuigen. Zie docs/H-LADDER.md.
CURRICULUM_H = ["H.001"]

# De I-ladder: drill en kist volledig vrij op het bord. Geen parametrisering
# meer die wij bedacht hebben -- in het spel staat de kist ergens en zoek je
# de weg.
CURRICULUM_I = ["I.001", "I.002"]

# I.003 staat er bewust NIET in: het is geen trede maar een ablatie van
# I.001. Wie de ladder afloopt moet hem niet tegenkomen.


def make(name, cfg=None, **kw):
    """Bouw een task op naam. Handig voor configs en CLI-flags."""
    if name not in TASKS:
        raise KeyError(f"onbekende task {name!r}; keuze: {sorted(TASKS)}")
    return TASKS[name](cfg=cfg, **kw)
