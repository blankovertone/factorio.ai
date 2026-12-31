"""
Batched gym-achtige wrapper. Let op: geen gym.Env per environment, maar
één object dat N werelden tegelijk stapt. Dat is precies het punt --
je hebt geen SubprocVecEnv nodig, dus geen straggler-probleem op je
hybride P/E-cores.

Actie-encoding (v2, na de nakijkronde van 2026-08-06):

    a = 0                                          -> niets doen
    a = 1                                          -> klaar met bouwen
    a in [2, 2 + HW*12)                            -> gericht type
                 2 + (cel * 3 + t) * 4 + d              drill / belt / inserter
    a in [2 + HW*12, 2 + HW*15)                    -> ongericht type
                 2 + HW*12 + cel * 3 + t               furnace / assembler / chest

Voor 12x12 zijn dat 2162 acties, tegen 3457 in v1. De winst zit in de
ongerichte types: de richting van een furnace, assembler of chest doet
mechanisch niets -- in onze sim niet en in Factorio ook niet
(docs/SPELREGELS.md N14). Vier richtingen aanbieden voor iets met één
betekenis maakte 1296 van de 3456 bouwacties duplicaten.

Gebruik `encode()` en `decode()`, nooit de formule met de hand -- dat is
precies waar een off-by-one een agent stil laat falen.
"""

import numpy as np
from .sim import (FactoSim, Config, N_ENT, N_ITEM, GEAR, PLATE,
                  EMPTY, BELT, INSERTER, DRILL, FURNACE, ASSEMBLER, CHEST,
                  PLACEABLE, GROOTTE_H, GROOTTE_W)

# --- de twee families placeable types ------------------------------------
GERICHT = (DRILL, BELT, INSERTER)            # richting doet ertoe
ONGERICHT = (FURNACE, ASSEMBLER, CHEST)      # richting is betekenisloos

N_GERICHT, N_ONGERICHT = len(GERICHT), len(ONGERICHT)
GERICHT_LUT = np.array(GERICHT, np.int8)
ONGERICHT_LUT = np.array(ONGERICHT, np.int8)

# ent-type -> positie binnen zijn familie; -1 als hij er niet in zit
_G_IDX = np.full(N_ENT, -1, np.int64)
_O_IDX = np.full(N_ENT, -1, np.int64)
for _i, _e in enumerate(GERICHT):
    _G_IDX[_e] = _i
for _i, _e in enumerate(ONGERICHT):
    _O_IDX[_e] = _i

NOOP, KLAAR, EERSTE_PLAATSING = 0, 1, 2

# Behouden voor code die de oude naam gebruikt (tests, scripts).
PLACEABLE_V2 = GERICHT + ONGERICHT


def _snij(d, lengte):
    """Bron- en doelplak voor een verschuiving over `d`, zonder wrap-around."""
    if d >= 0:
        return slice(0, lengte - d), slice(d, lengte)
    return slice(-d, lengte), slice(0, lengte + d)


class FactoEnv:
    def __init__(self, cfg: Config, build_steps=24, ticks_per_step=40,
                 settle_ticks=600, target_item=PLATE, first_item_bonus=5.0,
                 illegal_penalty=0.05, palette=None, klaar_bonus=0.0,
                 transport_bonus=0.0, dode_belt_straf=0.0,
                 nabij_bonus=0.0, dyn_masker=False, frontier=False,
                 instroom=False, doelrichting=True):
        self.cfg = cfg
        self.sim = FactoSim(cfg)
        self.build_steps = build_steps
        self.ticks_per_step = ticks_per_step
        self.settle_ticks = settle_ticks
        self.target = target_item
        self.first_item_bonus = first_item_bonus
        self.illegal_penalty = illegal_penalty
        # 0 = uit, en dat is de default: elke run van vóór 2026-08-07 is
        # zonder deze bonus gemeten. Zie `_klaar_beloning`.
        self.klaar_bonus = klaar_bonus
        # Hoeveel juiste zetten de task minimaal vraagt. Een `Task` zet dit
        # per wereld in zijn prebuild; los gebruikt is één zet de aanname.
        self.min_zetten = 1
        # Twee termen die het signaal DICHTER maken. Beide default uit: alle
        # metingen tot en met F33 zijn zonder gedaan.
        #
        # `transport_bonus` beloont vooruitgang -- per tegel dat een item
        # dichter bij het doel komt. Zonder dit is een half werkende keten
        # exact even veel waard als een lege plek, en dat is waarom 95% van
        # de zetten geen enkel signaal geeft (F33).
        #
        # `dode_belt_straf` trekt af per geplaatste belt die nooit iets
        # gedragen heeft. Alleen ALS er geproduceerd is -- anders wordt niets
        # bouwen de veiligste zet en sterft de exploratie (dezelfde valkuil
        # als bij de klaar-bonus, F25).
        self.transport_bonus = transport_bonus
        self.dode_belt_straf = dode_belt_straf
        # Beloning naar NABIJHEID: 1,0 op de juiste cel, 0,5 in de ring
        # eromheen, 0,25 in de ring daarbuiten (Chebyshev). Dit is de enige
        # term die onderscheid maakt tussen "één tegel ernaast" en "de verste
        # hoek" -- en dat onderscheid ontbrak volledig (F34).
        #
        # **Per doelcel maximaal één keer.** Anders is vier belts náást het
        # doel (4 x 0,5) meer waard dan één belt erop (1,0), en leert hij
        # strooien in plaats van raken.
        self.nabij_bonus = nabij_bonus

        self.HW = cfg.height * cfg.width
        self._n_gericht = self.HW * N_GERICHT * 4
        self._n_ongericht = self.HW * N_ONGERICHT
        self.n_actions = EERSTE_PLAATSING + self._n_gericht + self._n_ongericht
        # Twee kanalen boven de basis:
        #  +1 beurtnummer -- anders is vroeg gedrag niet van laat te
        #     onderscheiden (SPELREGELS.md N16)
        #  +1 uitvoertegel -- waar een machine zijn product neerlegt. Dat
        #     volgt uit anker + richting + grootte + de zijde-middenformule,
        #     en die rekensom hoeft de agent niet zelf te ontdekken
        #    
        #  +1 doelkanaal -- welke kist de bestemming is (F41)
        #  +2 relatieve richting naar dat doel (dy, dx), zodat een actie-logit
        #     weet waar het heen moet ook als het buiten zijn receptieve veld
        #     ligt -- bij een keten van 6 tegels is dat 67 % van de zetten
        self.n_channels = N_ENT + 4 + 1 + (N_ITEM - 1) + 2 + 1 + 1 + 1 + 2
        # De laatste twee bij naam, niet als `n_channels - 1`. Toen het
        # doelkanaal erbij kwam wees die uitdrukking stilletjes naar het
        # verkeerde kanaal, en drie tests keken naar de verkeerde kaart.
        self.k_beurt = N_ENT + 4 + 1 + (N_ITEM - 1) + 2
        self.k_uitvoer = self.k_beurt + 1
        self.k_doel = self.k_uitvoer + 1
        self.k_doel_dy = self.k_doel + 1
        self.k_doel_dx = self.k_doel_dy + 1

        # Het palette: welke entiteitstypes deze task laat plaatsen. None =
        # alles. De actieruimte blijft er even groot van -- zie action_mask().
        self.palette = None if palette is None else frozenset(int(e) for e in palette)
        self._mask = None
        self._build_actions = None

        # Twee filters BOVENOP het palette, allebei default uit -- elke meting
        # tot en met F36 is zonder gedaan.
        #
        # `dyn_masker` haalt weg wat `sim.place()` toch zou weigeren: een
        # bezette cel, een footprint over de rand, een drill naast het erts.
        # Zonder dit blijft een cel die de agent zojuist vulde even
        # aantrekkelijk in de logits, en herhaalt een geconvergeerde policy
        # zijn eigen zet tot het budget op is (gemeten: 34 % van de zetten op
        # 8x8, illegal_rate 60 % tegen 28 % voor random).
        #
        # `frontier` snijdt daar bovenop alles weg dat NERGENS aan raakt. Dat
        # is geen spelregel -- in Factorio mag je overal bouwen -- maar een
        # nuttigheidsregel: een losse belt in de verre hoek kan per definitie
        # niets vervoeren. Geen enkele oplossing verdwijnt, want een werkende
        # keten is aaneengesloten; alleen de VOLGORDE ligt vast op
        # "bouw voort aan wat er staat".
        self.dyn_masker = dyn_masker
        self.frontier = frontier
        self.doelrichting = doelrichting
        # `instroom` is de strengste van de drie, en alleen voor BELTS: een
        # belt mag alleen waar er IETS naartoe duwt -- de kop van een keten.
        #
        # Koens vraag (2026-08-09): waarom mag hij op een willekeurige lege cel
        # bouwen? Bij `frontier` groeit de keuzeruimte mee met zijn eigen
        # rommel (gemeten 66 -> 101 acties binnen één episode), want elke
        # nutteloze belt maakt vier nieuwe cellen legaal. Met instroom zijn er
        # bij de eerste zet 0,97 cellen beschikbaar: praktisch precies één, en
        # de enige fout die overblijft is de RICHTING.
        #
        # Dat maakt een fout wel onherstelbaar. Wijst de belt de verkeerde
        # kant op, dan loopt de keten dood en is er geen geldige zet meer --
        # random legt daardoor 2,5 belts in plaats van 16.
        self.instroom = instroom
        # (n_actions,) ontleding, één keer -- de hot path indexeert ermee.
        (self._a_place, self._a_y, self._a_x, self._a_ent,
         self._a_dir) = self.decode(np.arange(self.n_actions))

    # ------------------------------------------------------------------
    def action_mask(self):
        """(n_actions,) bool -- welke acties deze task toestaat.

        Het palette beperkt WAT de agent mag neerleggen, niet hoeveel logits het
        netwerk heeft: wat er niet in zit gaat op de laagst mogelijke waarde
        vóór het sampelen. Zo houden alle tasks dezelfde netwerkvorm en blijft
        een warm start één `load_state_dict` -- een andere actieruimte per
        task zou van elke overgang een migratie maken.

        `niets doen` en `klaar` staan altijd aan: dat zijn geen bouwstukken.

        Afgeleid via `decode()` en niet met een eigen formule. Die formule
        bestaat al één keer, en twee kopieën lopen uiteen.
        """
        if self._mask is None:
            place, _, _, ent, _ = self.decode(np.arange(self.n_actions))
            toegestaan = (PLACEABLE_V2 if self.palette is None
                          else sorted(self.palette))
            self._mask = ~place | np.isin(ent, list(toegestaan))
        return self._mask

    # ------------------------------------------------------------------
    def geldige_acties(self):
        """(N, n_actions) bool -- wat deze wereld op dit moment toestaat.

        Het palette-masker zegt WAT er mag; dit zegt bovendien WAAR. Staat
        `dyn_masker` uit, dan is dit het palette-masker uitgesmeerd over N en
        verandert er niets aan het gedrag.

        `niets doen` en `klaar` blijven altijd aan. Zonder die twee zou een
        volgebouwd bord een lege verdeling opleveren, en dan trekt
        `Categorical` uit niets -- NaN, en de training stopt zonder dat er
        iets in de log staat.
        """
        basis = self.action_mask()
        if not self.dyn_masker:
            return np.broadcast_to(basis, (self.sim.N, self.n_actions))

        kan = self._plaatsbaar()                       # (N, N_ENT, H, W)
        uit = kan[:, self._a_ent, self._a_y, self._a_x]
        if self.cfg.fast_replace:
            # `_plaatsbaar()` werkt per TYPE en kent de richting niet, terwijl
            # fast replace daar juist van afhangt. Die check hoort dus hier,
            # waar elke actie zijn eigen richting heeft.
            uit |= self._vervangbaar()
        uit &= basis                                   # palette blijft leidend
        uit[:, NOOP] = True
        uit[:, KLAAR] = True
        return uit

    # ------------------------------------------------------------------
    def _plaatsbaar(self):
        """(N, N_ENT, H, W): mag hier een entiteit van dat type geankerd?

        Exact de drie voorwaarden uit `sim.place()` -- footprint op het bord,
        footprint leeg, en voor een drill minstens één hoek op erts. Loopt
        over de zes types en over de footprint (hooguit 3x3), nooit over N.

        Wijkt dit af van `place()`, dan zou het masker zetten doorlaten die
        alsnog afketsen, of zetten wegnemen die eigenlijk mogen. Daar is een
        test voor: `test_masker_komt_overeen_met_place`.
        """
        s = self.sim
        bezet = s.ent != EMPTY
        uit = np.zeros((s.N, N_ENT, s.H, s.W), bool)

        for e in PLACEABLE:
            h, w = int(GROOTTE_H[e]), int(GROOTTE_W[e])
            ok = np.ones((s.N, s.H, s.W), bool)
            # 1. past de footprint binnen het bord? Ankers te dicht bij de
            #    onder- of rechterrand vallen af.
            if h > 1:
                ok[:, s.H - h + 1:, :] = False
            if w > 1:
                ok[:, :, s.W - w + 1:] = False
            # 2. is elke tegel van de footprint leeg? `bezet` verschoven over
            #    (dy,dx) legt de footprint op het anker.
            for dy in range(h):
                for dx in range(w):
                    if dy == 0 and dx == 0:
                        ok &= ~bezet
                        continue
                    deel = np.zeros_like(ok)
                    deel[:, :s.H - dy, :s.W - dx] = bezet[:, dy:, dx:]
                    ok &= ~deel
            # 3. drill: minstens één van de vier hoektegels op erts
            if e == DRILL:
                hoek = np.zeros_like(ok)
                for dy in (0, h - 1):
                    for dx in (0, w - 1):
                        deel = np.zeros_like(ok)
                        deel[:, :s.H - dy, :s.W - dx] = s.ore[:, dy:, dx:]
                        hoek |= deel
                ok &= hoek
            uit[:, e] = ok

        if self.frontier:
            uit &= self._frontier()[:, None]
        if self.instroom:
            # Alleen op belts. Een inserter of chest heeft geen "instroom" in
            # deze zin, en die zou de regel dus onplaatsbaar maken.
            uit[:, BELT] &= self._instroom()
        return uit

    # ------------------------------------------------------------------
    def _frontier(self):
        """(N,H,W): lege cellen die aan iets grenzen (4-buurschap).

        Voor een 1x1-entiteit is dit exact "raakt aan wat er staat". Voor een
        multi-tile entiteit toetsen we alleen de ANKERCEL en niet de hele
        footprint -- een drill kan dus nog steeds met zijn rechterhelft in het
        niets hangen. Dat is bewust ruim: het masker mag nooit een zet
        wegnemen die de sim wel zou accepteren en die een oplossing kan zijn.
        """
        s = self.sim
        bezet = s.ent != EMPTY
        b = np.zeros_like(bezet)
        b[:, 1:, :] |= bezet[:, :-1, :]
        b[:, :-1, :] |= bezet[:, 1:, :]
        b[:, :, 1:] |= bezet[:, :, :-1]
        b[:, :, :-1] |= bezet[:, :, 1:]
        return b & ~bezet

    # ------------------------------------------------------------------
    def _vervangbaar(self):
        """(N, n_actions): welke acties een bestaande belt mogen omdraaien.

        Exact de regel uit `sim.place()`: belt op belt, en alleen als de
        richting verschilt. Gelijke richting is geen vervanging maar een
        verspilde beurt, en die hoort er niet legaal uit te zien.

        Met `instroom` erbij komt daar nog bij dat de cel instroom moet hebben
        -- anders zou omdraaien een uitweg zijn om overal te bouwen, en is de
        hele instroom-regel omzeild.
        """
        s = self.sim
        staat = s.ent[:, self._a_y, self._a_x]
        d_nu = s.dirn[:, self._a_y, self._a_x]
        uit = ((self._a_ent == BELT)[None] & (staat == BELT)
               & (d_nu != self._a_dir[None]))
        if self.instroom:
            uit &= self._instroom(alleen_leeg=False)[:, self._a_y, self._a_x]
        return uit

    # ------------------------------------------------------------------
    def _instroom(self, alleen_leeg=True):
        """(N,H,W): lege cellen waar iets naartoe duwt -- de kop van een keten.

        Een belt duwt naar `sim.front`, een drill legt neer op `sim.uit`.
        Alleen op die cellen kan een nieuwe belt iets ontvangen; overal elders
        is hij per constructie dood (`sim._step_belts` verplaatst uitsluitend
        naar `front`).

        Dit is géén spelregel -- in Factorio mag je overal een belt neerleggen.
        Het is de scherpste vorm van dezelfde nuttigheidsregel als `frontier`,
        en hij snijdt wél oplossingen weg: de keten kan niet meer van achteren
        of in losse stukken gebouwd worden, alleen van bron naar doel. Voor de
        ketens in dit curriculum is dat de volgorde die `ScriptedAgent` ook
        aanhoudt, dus het plafond blijft haalbaar.
        """
        s = self.sim
        heeft = np.zeros((s.N, s.HW), bool)
        flat_ent = s.ent.reshape(s.N, -1)

        e, cel = np.nonzero((flat_ent == BELT) & s.front_ok.reshape(s.N, -1))
        if len(e):
            heeft[e, s.front[e, cel]] = True

        duwt = ((flat_ent == DRILL) & s.is_anker().reshape(s.N, -1)
                & s.uit_ok.reshape(s.N, -1))
        e, cel = np.nonzero(duwt)
        if len(e):
            heeft[e, s.uit[e, cel]] = True

        heeft = heeft.reshape(s.N, s.H, s.W)
        # `alleen_leeg=False` voor de fast-replace-check: daar gaat het om
        # cellen die instroom hebben maar al bezet zijn.
        return heeft & (s.ent == EMPTY) if alleen_leeg else heeft

    # ------------------------------------------------------------------
    def build_actions(self):
        """De toegestane plaatsingen als index-array -- waar random uit trekt.

        Zonder palette is dit exact `arange(EERSTE_PLAATSING, n_actions)`, dus
        de vloer van vóór het palette blijft bit-identiek reproduceerbaar.
        """
        if self._build_actions is None:
            m = self.action_mask().copy()
            m[NOOP] = m[KLAAR] = False
            self._build_actions = np.nonzero(m)[0]
        return self._build_actions

    # ------------------------------------------------------------------
    def reset(self):
        self.sim.reset()
        self.t = 0
        self._prev = self.sim.chest[:, self.target].copy()
        self._scored = np.zeros(self.sim.N, bool)
        self._klaar = np.zeros(self.sim.N, bool)
        self._klaar_beurt = np.zeros(self.sim.N, np.int64)   # 0 = nooit gezegd
        self._vorig_transport = np.zeros(self.sim.N, np.float32)
        self._gedragen = np.zeros_like(self.sim.item, bool)
        self._eigen = np.zeros_like(self.sim.item, bool)   # wat de agent zette
        return self.observe()

    # ------------------------------------------------------------------
    def patronen(self):
        """(labels, namen) — welk deelprobleem elke wereld is, of None.

        Op een task met meerdere symmetrische varianten is `frac_nonzero` een
        TELLING en geen schaal: elk patroon is in de praktijk 0 % of 100 %, dus
        het gemiddelde zegt hoevéél hij er mist en niet wélke. Zonder deze
        uitsplitsing tijdens de training is achteraf ook niet te zien of een
        patroon nooit gevonden is of gevonden en weer verloren -- en dat
        onderscheid bepaalt of het een exploratie- of een interferentieprobleem
        is.

        Geeft None als de task geen varianten heeft; dan logt PPO alleen het
        totaal. Een task vult `_patroon_id` en `_patroon_namen` in zijn
        prebuild.
        """
        ids = getattr(self, "_patroon_id", None)
        if ids is None:
            return None
        return ids, getattr(self, "_patroon_namen", None)

    # ------------------------------------------------------------------
    def observe(self):
        s = self.sim
        N, H, W = s.N, s.H, s.W
        obs = np.zeros((N, self.n_channels, H, W), np.float32)
        c = 0
        for e in range(N_ENT):
            obs[:, c] = s.ent == e
            c += 1
        # Alleen de types waar de richting iets doet. Furnace en assembler
        # stonden hier ook in, maar hun richting heeft geen enkel gevolg --
        # dat was een verschil zonder betekenis om te leren (N14).
        directional = np.isin(s.ent, GERICHT)
        for d in range(4):
            obs[:, c] = directional & (s.dirn == d)
            c += 1
        obs[:, c] = s.ore; c += 1
        for it in range(1, N_ITEM):
            obs[:, c] = s.item == it
            c += 1
        obs[:, c] = s.buf_in / self.cfg.machine_in_cap; c += 1
        obs[:, c] = s.buf_out / self.cfg.machine_out_cap; c += 1
        obs[:, c] = self.t / self.build_steps; c += 1

        # Waar komt het product eruit? Alleen de drill duwt zelf (N9); een
        # furnace of assembler wordt leeggehaald door een inserter en heeft
        # dus geen enkele uitvoertegel.
        obs[:, c] = self._uitvoerkanaal(); c += 1

        # WAAR MOET HET NAARTOE. Zonder dit staat de kist wel in het
        # CHEST-kanaal, maar zegt niets dat hij het doel is -- en dan gaat de
        # agent zoeken. Gemeten op C.002 (F41): een rechte lijn lukt in 89 %
        # van de werelden, vier rijen verschil in 13 %, en de trace laat een
        # keten zien die het doel op vier tegels afstand passeert en doorloopt.
        #
        # Een BRON-kist telt niet mee: die levert juist aan (de coal-toevoer
        # van B.004) en is het tegenovergestelde van een bestemming.
        doelmasker = (s.ent == CHEST) & (s.chest_bron == 0)
        obs[:, c] = doelmasker; c += 1

        # RELATIEVE richting naar het doel, twee kanalen, geschaald op [-1, 1].
        #
        # Waarom relatief en niet absoluut: "het doel ligt 3 omhoog en 2 naar
        # rechts" betekent hetzelfde op elke plek van het bord, en dat is
        # precies wat een convolutie kan delen. Een positiekanaal ("jij bent
        # cel 5,7") zou de translatie-equivariantie breken -- de eigenschap
        # waarvoor de conv-kop boven Linear gekozen is.
        #
        # Waarom nodig: een actie-logit ziet met `head_dilations=[]` drie
        # tegels ver. Gemeten met ScriptedAgent ligt de kist bij een keten van
        # 3 tegels in 33 % van de zetten buiten dat bereik, bij 4 tegels 50 %
        # en bij 6 tegels 67 %. Dilations verhelpen dat tot 12x12, maar het
        # bereik moet dan meegroeien met het bord -- en op een echt
        # Factorio-veld kun je dat niet blijven stapelen. Deze twee kanalen
        # hebben dat probleem niet: één getal per cel, ongeacht bordgrootte.
        if self.doelrichting:
            dy, dx = self._doelrichting(doelmasker)
            obs[:, c] = dy
            obs[:, c + 1] = dx
        # Uit laten staat de kanalen op nul in plaats van ze weg te halen: dan
        # is de netwerkvorm identiek en meet een vergelijking puur de
        # INFORMATIE, niet het aantal parameters.
        c += 2
        return obs

    # ------------------------------------------------------------------
    def _doelrichting(self, doelmasker):
        """(N,H,W) x2: verschil tot de doelcel, gedeeld door H resp. W.

        Afgeleid uit het doelkanaal en niet uit een nieuw veld dat elke task
        moet invullen -- zo werkt het meteen voor B, C, G en H zonder dat er
        iets aan `tasks.py` verandert. `sim.doel_afstand` is hier niet
        bruikbaar: die bewaart alleen de afstand, niet de positie.

        Werelden zonder doelkist krijgen nul in beide kanalen. Zonder die
        uitzondering zou `argmax` op een lege rij cel 0 aanwijzen en een
        richting suggereren die nergens heen wijst.
        """
        s = self.sim
        plat = doelmasker.reshape(s.N, -1)
        heeft = plat.any(axis=1)
        idx = plat.argmax(axis=1)
        yy, xx = np.meshgrid(np.arange(s.H), np.arange(s.W), indexing="ij")
        dy = (idx // s.W)[:, None, None] - yy[None]
        dx = (idx % s.W)[:, None, None] - xx[None]
        aan = heeft[:, None, None]
        return (np.where(aan, dy / s.H, 0.0).astype(np.float32),
                np.where(aan, dx / s.W, 0.0).astype(np.float32))

    # ------------------------------------------------------------------
    def _uitvoerkanaal(self):
        """(N,H,W): 1 op de tegel waar een drill zijn erts neerlegt.

        Zonder dit moet de agent anker + richting + grootte + de
        zijde-middenformule zelf afleiden om te weten waar hij zijn belt moet
        neerleggen. Dat is precies de rekensom die we hem niet willen laten
        ontdekken.
        """
        s = self.sim
        vlak = np.zeros((s.N, s.HW), np.float32)
        duwt = ((s.ent == DRILL) & s.is_anker()).reshape(s.N, -1)
        duwt &= s.uit_ok.reshape(s.N, -1)
        e, cel = np.nonzero(duwt)
        if len(e):
            vlak[e, s.uit[e, cel]] = 1.0
        return vlak.reshape(s.N, s.H, s.W)

    # ------------------------------------------------------------------
    def encode(self, y, x, ent, d=0):
        """(cel, type, richting) -> actie. Werkt op scalars en op arrays."""
        y, x = np.asarray(y), np.asarray(x)
        ent, d = np.asarray(ent), np.asarray(d)
        cell = y * self.cfg.width + x

        a_gericht = (EERSTE_PLAATSING
                     + (cell * N_GERICHT + _G_IDX[ent]) * 4 + d)
        a_ongericht = (EERSTE_PLAATSING + self._n_gericht
                       + cell * N_ONGERICHT + _O_IDX[ent])
        return np.where(_G_IDX[ent] >= 0, a_gericht, a_ongericht)

    # ------------------------------------------------------------------
    def decode(self, actions):
        """actions: (N,) int -> (mask_place, y, x, ent, dir)

        `klaar` en `niets doen` geven allebei mask_place = False; gebruik
        `is_klaar()` om ze uit elkaar te houden.
        """
        a = np.asarray(actions)
        place = a >= EERSTE_PLAATSING
        k = np.maximum(a - EERSTE_PLAATSING, 0)

        gericht = place & (k < self._n_gericht)

        kg = np.where(gericht, k, 0)
        d = kg % 4
        t_g = (kg // 4) % N_GERICHT
        cel_g = kg // (4 * N_GERICHT)

        ko = np.where(gericht, 0, np.maximum(k - self._n_gericht, 0))
        t_o = ko % N_ONGERICHT
        cel_o = ko // N_ONGERICHT

        cel = np.where(gericht, cel_g, cel_o)
        ent = np.where(gericht, GERICHT_LUT[t_g], ONGERICHT_LUT[t_o])
        d = np.where(gericht, d, 0)

        y, x = cel // self.cfg.width, cel % self.cfg.width
        return place, y, x, ent, d

    # ------------------------------------------------------------------
    def is_klaar(self, actions):
        """Welke werelden zeggen deze beurt dat ze klaar zijn met bouwen."""
        return np.asarray(actions) == KLAAR

    # ------------------------------------------------------------------
    def describe(self, a):
        """Eén actie in mensentaal, bv. "belt op (7,5) richting oost".

        Import staat lokaal: `explain` is leesgereedschap en hoort niet in
        de hot path van een training.
        """
        from .explain import describe_action
        return describe_action(self, a)

    # ------------------------------------------------------------------
    def step(self, actions):
        s = self.sim
        actions = np.asarray(actions)
        place, y, x, ent, d = self.decode(actions)

        # "Klaar" beëindigt alleen de BOUWFASE; de wereld loopt de resterende
        # ticks gewoon uit. Zou klaar zeggen de episode inkorten, dan levert
        # het minder productie op en gebruikt geen enkele agent het (N16).
        zegt_klaar = self.is_klaar(actions)
        eerste_keer = zegt_klaar & ~self._klaar
        self._klaar_beurt[eerste_keer] = self.t + 1      # 1-based, voor de bonus
        self._klaar |= zegt_klaar
        place &= ~self._klaar

        mocht = ~self._klaar          # noemer voor illegal_rate, zie info
        ids = np.nonzero(place)[0]
        illegal = np.zeros(s.N, bool)
        if len(ids):
            ok = s.place(ids, y[ids], x[ids], ent[ids], d[ids])
            illegal[ids[~ok]] = True
            # Alleen wat de AGENT plaatste telt mee voor de straf; de
            # voorgebouwde keten is niet zijn verantwoordelijkheid.
            gelukt = ids[ok]
            if len(gelukt):
                self._eigen[gelukt, y[gelukt], x[gelukt]] = True

        s.step(self.ticks_per_step)
        self._gedragen |= s.item > 0
        self.t += 1
        done = self.t >= self.build_steps
        if done:
            s.step(self.settle_ticks)

        cur = s.chest[:, self.target]
        reward = (cur - self._prev).astype(np.float32)
        self._prev = cur.copy()
        first = (~self._scored) & (cur > 0)
        reward[first] += self.first_item_bonus
        self._scored |= first
        reward -= illegal * self.illegal_penalty
        if self.transport_bonus:
            # Verschil sinds de vorige stap, zodat het per beurt uitbetaalt en
            # niet als één klap aan het eind.
            winst = s.transport - self._vorig_transport
            self._vorig_transport = s.transport.copy()
            reward += (self.transport_bonus * winst).astype(np.float32)
        if done:
            s.step(0)
            self._gedragen |= s.item > 0
            reward += self._klaar_beloning(cur)
            reward -= self._dode_belt_boete(cur)
            reward += self._nabijheid_beloning()

        obs = self.observe()
        dones = np.full(s.N, done)
        return obs, reward, dones, {"illegal": illegal, "produced": cur.copy(),
                                    "klaar": self._klaar.copy(),
                                    "klaar_beurt": self._klaar_beurt.copy(),
                                    # Wie klaar zei plaatst niet meer en kan
                                    # dus ook niets meer fout doen. Zonder deze
                                    # noemer zakt `illegal_rate` puur doordat
                                    # de policy stopt, niet doordat hij beter
                                    # plaatst -- dan meet je klaar_rate twee keer.
                                    "mocht_plaatsen": mocht.copy()}

    # ------------------------------------------------------------------
    def _klaar_beloning(self, geproduceerd):
        """Bonus voor wie zegt dat hij klaar is -- eerder is meer waard.

        Zonder dit is `klaar` een **gedomineerde actie**: hij levert nul op,
        net als een nutteloze plaatsing, maar sluit alle latere zetten uit.
        Geen enkele rationele policy kiest hem dan, en gemeten deed er ook
        geen enkele dat: de B.002-policy strooide zes beurten lang belts door
        het veld (F24).

        `[er is geproduceerd]` is de voorwaarde die dit ongevaarlijk maakt en
        niet zomaar een detail. Op een task met een vloer van 1 % levert
        gokken ~0,3 punt op; een onvoorwaardelijke bonus van 2,4 zou dan
        aantrekkelijker zijn dan proberen, en de agent leert in de eerste
        iteraties "meteen klaar zeggen" als veilige uitweg. Met de voorwaarde
        is stoppen zonder resultaat exact nul waard, precies zoals nu.

        Lineair aflopend, zodat klaar zeggen ná de laatste nodige zet ook op
        een meerzet-task nog loont.
        """
        if not self.klaar_bonus:
            return 0.0
        # Genormaliseerd op wat de task MINIMAAL vraagt, niet op beurt 1.
        # Anders krijgt een task met twee juiste zetten structureel minder
        # bonus dan een met één -- op B.004 was het maximum 1,8 tegen 2,4 op
        # B.001 -- en bij vijf zetten is er niets meer te verdienen. De
        # prikkel hoort te zijn "stop zodra je klaar bent", niet "stop vroeg
        # in absolute zin".
        vroegst = self.min_zetten + 1          # één beurt ná de laatste zet
        speling = self.build_steps - vroegst
        over = self.build_steps - self._klaar_beurt
        factor = np.where(speling > 0, over / np.maximum(speling, 1), 1.0)
        # Boven 1 kan alleen door TE VROEG te stoppen, en dat is fout: dan is
        # de keten niet af. `[geproduceerd]` vangt dat al af -- deze clip is
        # de tweede grendel, zodat een halve keten die toevallig produceert
        # er ook niet extra voor beloond wordt.
        factor = np.clip(factor, 0.0, 1.0)
        zei_het = self._klaar_beurt > 0
        return (self.klaar_bonus * np.where(zei_het, factor, 0.0)
                * (geproduceerd > 0)).astype(np.float32)

    # ------------------------------------------------------------------
    def _nabijheid_beloning(self):
        """Hoe dicht zat hij bij de cellen die hij had moeten vullen?

        Per **ontbrekende doelcel** de beste match onder alles wat de agent
        geplaatst heeft: 1,0 als er iets op staat, 0,5 in de ring eromheen,
        0,25 in de ring daarbuiten. Per doelcel maar één keer, dus strooien
        rond het doel levert niets extra op.

        Dit verklapt een deel van het antwoord, en dat is bewust: zonder deze
        term is elke fout even fout, en dan valt er niets te leren (F34).
        Evalueer een policy die hiermee getraind is **zonder** deze term --
        anders meet je of hij de hint volgt, niet of hij de taak kan.
        """
        if not self.nabij_bonus or not getattr(self, "doelplan", False):
            return 0.0
        s = self.sim
        n = np.arange(s.N)[:, None]
        staat = s.ent[n, self.doel_y, self.doel_x]
        ontbreekt = (staat != self.doel_ent) & self.doel_geldig

        # De ringen als maskers, via verschuiving in plaats van een loop over
        # N: `ring1` is alles binnen Chebyshev-afstand 1 van iets dat de agent
        # plaatste, `ring2` binnen 2. Vijfentwintig array-operaties over alle
        # werelden tegelijk -- geen enkele Python-loop over de N-dimensie.
        eigen = self._eigen
        ring1 = np.zeros_like(eigen)
        ring2 = np.zeros_like(eigen)
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                g = np.zeros_like(eigen)
                ys, yd = _snij(dy, s.H)
                xs, xd = _snij(dx, s.W)
                g[:, yd, xd] = eigen[:, ys, xs]
                ring2 |= g
                if abs(dy) <= 1 and abs(dx) <= 1:
                    ring1 |= g

        vlak = np.where(eigen, 1.0, np.where(ring1, 0.5,
                                             np.where(ring2, 0.25, 0.0)))
        score = vlak[n, self.doel_y, self.doel_x]
        return (self.nabij_bonus * (score * ontbreekt).sum(axis=1)).astype(np.float32)

    # ------------------------------------------------------------------
    def _dode_belt_boete(self, geproduceerd):
        """Straf per zelf geplaatste belt die nooit een item gedragen heeft.

        **Alleen als er geproduceerd is.** Zonder die voorwaarde is niets
        bouwen de veiligste zet: op B.003 kost gokken dan ~0,7 terwijl het
        gemiddeld ~0,43 oplevert, en dan leert de agent stil te zitten. Dat is
        exact de valkuil die de klaar-bonus bijna om zeep hielp (F25).

        Een belt die de verkeerde kant op wijst valt hier vanzelf onder: die
        krijgt nooit iets te dragen.
        """
        if not self.dode_belt_straf:
            return 0.0
        dood = self._eigen & (self.sim.ent == BELT) & ~self._gedragen
        return (self.dode_belt_straf * dood.sum(axis=(1, 2))
                * (geproduceerd > 0)).astype(np.float32)

    # ------------------------------------------------------------------
    def random_actions(self, rng, place_prob=0.9):
        """Uniform random over het palette -- je vloer-baseline.

        Trekt bewust nooit `klaar`: de baseline moet "willekeurig bouwen"
        blijven betekenen, anders is hij niet meer vergelijkbaar met F3.

        Trekt wél alleen uit wat de task toestaat. Deed hij dat niet, dan
        vergelijk je een gemaskeerde policy met een vloer die over een
        grotere ruimte gokt -- twee getallen die niets met elkaar te maken
        hebben.
        """
        if self.dyn_masker:
            # Door hetzelfde filter als de policy. Deed hij dat niet, dan zou
            # elke winst van het masker als "de agent leert" gelezen worden
            # terwijl de vloer even hard meestijgt.
            geldig = self.geldige_acties().copy()
            geldig[:, NOOP] = geldig[:, KLAAR] = False
            # Gewogen trekking zonder Python-loop over N: één uniform getal
            # per wereld, en dan de k-de geldige actie daarvan opzoeken.
            n_geldig = geldig.sum(axis=1)
            veilig = np.maximum(n_geldig, 1)
            k = (rng.random(self.sim.N) * veilig).astype(np.int64)
            a = (geldig.cumsum(axis=1) > k[:, None]).argmax(axis=1)
            a[n_geldig == 0] = NOOP        # niets meer te bouwen
            a[rng.random(self.sim.N) > place_prob] = NOOP
            return a
        keuze = self.build_actions()
        a = keuze[rng.integers(0, len(keuze), size=self.sim.N)]
        a[rng.random(self.sim.N) > place_prob] = NOOP
        return a
