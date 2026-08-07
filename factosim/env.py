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
                  EMPTY, BELT, INSERTER, DRILL, FURNACE, ASSEMBLER, CHEST)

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


class FactoEnv:
    def __init__(self, cfg: Config, build_steps=24, ticks_per_step=40,
                 settle_ticks=600, target_item=PLATE, first_item_bonus=5.0,
                 illegal_penalty=0.05, palette=None, klaar_bonus=0.0):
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
        self.n_channels = N_ENT + 4 + 1 + (N_ITEM - 1) + 2 + 1 + 1

        # Het palette: welke entiteitstypes deze task laat plaatsen. None =
        # alles. De actieruimte blijft er even groot van -- zie action_mask().
        self.palette = None if palette is None else frozenset(int(e) for e in palette)
        self._mask = None
        self._build_actions = None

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
        return self.observe()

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
        return obs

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

        s.step(self.ticks_per_step)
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
        if done:
            reward += self._klaar_beloning(cur)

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
        zei_het = self._klaar_beurt > 0
        over = (self.build_steps - self._klaar_beurt)
        factor = np.where(zei_het, over / max(1, self.build_steps - 1), 0.0)
        return (self.klaar_bonus * factor * (geproduceerd > 0)).astype(np.float32)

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
        keuze = self.build_actions()
        a = keuze[rng.integers(0, len(keuze), size=self.sim.N)]
        a[rng.random(self.sim.N) > place_prob] = NOOP
        return a
