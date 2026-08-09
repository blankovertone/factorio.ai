"""
factosim.sim -- gevectoriseerde mini-Factorio simulator.

Kernidee: N environments worden NIET als N processen gedraaid, maar als
extra dimensie op elke array. Alle logica hieronder werkt op arrays van
vorm (N, H, W). Een tick voor 4096 werelden is dus evenveel numpy-calls
als een tick voor 1 wereld.

Alle tuning-constanten staan in Config. De "echte" waardes komen uit
data.raw (zie README); de defaults hier zijn bewust versimpeld.
"""

from dataclasses import dataclass, field
import numpy as np

# ---------------------------------------------------------------- entiteiten
EMPTY, DRILL, BELT, INSERTER, FURNACE, ASSEMBLER, CHEST = range(7)
N_ENT = 7
PLACEABLE = [DRILL, BELT, INSERTER, FURNACE, ASSEMBLER, CHEST]

ENT_CHAR = {EMPTY: ".", DRILL: "D", BELT: "b", INSERTER: "i",
            FURNACE: "F", ASSEMBLER: "A", CHEST: "C"}
BELT_CHAR = ["^", ">", "v", "<"]          # per richting
INSERTER_CHAR = ["\u2191", "\u2192", "\u2193", "\u2190"]

# ---------------------------------------------------------------- items
# COAL staat ACHTERAAN en niet op alfabetische of logische plek: zo houden
# ORE, PLATE en GEAR hun index, en blijft een ouder checkpoint migreerbaar
# door het nieuwe kanaal op nul te zetten (train/migrate.py).
NO_ITEM, ORE, PLATE, GEAR, COAL = range(5)
N_ITEM = 5
ITEM_CHAR = {NO_ITEM: " ", ORE: "o", PLATE: "p", GEAR: "g", COAL: "c"}

# richtingen: 0=noord 1=oost 2=zuid 3=west
DY = np.array([-1, 0, 1, 0], dtype=np.int32)
DX = np.array([0, 1, 0, -1], dtype=np.int32)

# ---------------------------------------------------------------- groottes
# Geverifieerd op de wiki, zie docs/FACTORIO-DATA.md §Groottes. Belt,
# inserter en chest zijn in het echte spel ook 1x1; alleen deze drie niet.
#
# Een entiteit die meer dan één cel beslaat heeft een ANKER: de
# linkerbovenhoek. `ent` en `dirn` staan op alle tegels van de footprint,
# maar `timer`, `buf_in` en `buf_out` alleen op het anker -- anders zou een
# 3x3-drill negen keer produceren. Zie docs/ARCHITECTURE.md §2.
GROOTTE = {
    EMPTY: (1, 1),
    DRILL: (3, 3),
    BELT: (1, 1),
    INSERTER: (1, 1),
    FURNACE: (2, 2),
    ASSEMBLER: (3, 3),
    CHEST: (1, 1),
}
GROOTTE_H = np.array([GROOTTE[e][0] for e in range(N_ENT)], np.int32)
GROOTTE_W = np.array([GROOTTE[e][1] for e in range(N_ENT)], np.int32)
MAX_GROOTTE = int(max(GROOTTE_H.max(), GROOTTE_W.max()))


@dataclass
class Config:
    n_envs: int = 64
    height: int = 16
    width: int = 16

    # --- timings in ticks (60 ticks = 1 seconde in Factorio) -------------
    # factosim draait 4x sneller dan het spel; dat is een keuze van tickrate,
    # geen fout. Wat telt is de onderlinge verhouding. Geijkt tegen 1.1 in
    # docs/FACTORIO-DATA.md -- wijzig deze niet zonder die tabel mee.
    belt_period: int = 8      # 1 tegel per 8 ticks   (echt 32, yellow belt)
    inserter_ticks: int = 18  # 1 item per swing      (echt 71,5 bij 302 gr/s)
    drill_ticks: int = 30     # 1 erts                (echt 120, 0,5/s)
    furnace_ticks: int = 48   # 1 erts -> 1 plaat     (echt 192, 0,3125/s)
    coal_ticks: int = 667     # 1 coal = 4 MJ / 90 kW  (echt 2667 = 44,4 s)
    assembler_ticks: int = 15 # 2 platen -> 1 gear    (echt 60, 0,5s/speed 0,5)

    # --- buffergroottes -------------------------------------------------
    machine_out_cap: int = 8
    machine_in_cap: int = 8

    # --- recepten (input_item, input_count, output_item) -----------------
    furnace_recipe: tuple = (ORE, 1, PLATE)
    assembler_recipe: tuple = (PLATE, 2, GEAR)

    seed: int = 0
    ore_patch: tuple = field(default=(2, 2, 4, 4))  # y, x, h, w

    # Mag een belt een belt met een ANDERE richting vervangen? In Factorio wel
    # -- dat heet fast replace, en je hoeft er niets voor op te pakken. Onze
    # regel "de footprint moet leeg zijn" is dus strenger dan het spel, en dat
    # is een versimpeling die het resultaat beïnvloedt (ARCHITECTURE.md §6).
    #
    # Het raakt precies wat deze taak mist ten opzichte van bijvoorbeeld
    # racing-RL: herstelbaarheid. Zonder dit is één verkeerde bocht definitief,
    # en met `instroom` erbij meteen fataal -- de keten loopt dood en er is
    # geen geldige zet meer.
    #
    # Default uit: elke meting tot en met F44 is zonder gedaan.
    fast_replace: bool = False


class FactoSim:
    """Batched simulator. Alle publieke arrays hebben leading dim N."""

    def __init__(self, cfg: Config):
        self.cfg = cfg
        N, H, W = cfg.n_envs, cfg.height, cfg.width
        self.N, self.H, self.W = N, H, W
        self.HW = H * W
        self._env_idx = np.arange(N)[:, None]
        # platte index van elke cel; hiermee is "ben ik mijn eigen anker" één
        # vergelijking in plaats van een loop
        self._cel_idx = np.arange(self.HW, dtype=np.int32).reshape(H, W)
        self.rng = np.random.default_rng(cfg.seed)
        self.reset()

    # ------------------------------------------------------------------ init
    def reset(self):
        N, H, W = self.N, self.H, self.W
        self.tick = 0
        self.ent = np.zeros((N, H, W), np.int8)

        self.dirn = np.zeros((N, H, W), np.int8)
        self.item = np.zeros((N, H, W), np.int8)      # item op belt-tegel
        self.buf_in = np.zeros((N, H, W), np.int16)   # machine input
        # Brandstof in TICKS, op het anker van de machine. Een stone furnace
        # verbrandt 90 kW; een coal van 4 MJ is daarmee 667 ticks werk (F32).
        self.fuel = np.zeros((N, H, W), np.int32)
        # Een kist met `chest_bron > 0` LEVERT dat item in plaats van het te
        # verzamelen, en raakt niet leeg. Zo hoeft een brandstoftoevoer geen
        # tweede mijnketen te zijn -- de task zet hem, de sim vult hem nooit.
        self.chest_bron = np.zeros((N, H, W), np.int8)
        # Afstand van elke cel tot het doel (de kist), in tegels. Nul = uit:
        # dan telt `transport` niets. Een task vult hem, net als chest_bron --
        # de simulator weet zelf niet wat "het doel" is.
        self.doel_afstand = np.zeros((N, H, W), np.float32)
        # Hoeveel tegels dichter bij het doel er in totaal getransporteerd is.
        # Dit is de grondstof voor een DICHT beloningssignaal: zonder dit is
        # een half werkende keten net zo veel waard als een lege plek (F33).
        self.transport = np.zeros(N, np.float32)
        self.buf_out = np.zeros((N, H, W), np.int16)  # machine output
        self.timer = np.zeros((N, H, W), np.int16)
        # per cel de platte index van de ankercel van de entiteit die er
        # staat; -1 als de cel leeg is
        self.anker = np.full((N, H, W), -1, np.int32)
        self.chest = np.zeros((N, N_ITEM), np.int64)  # totaal afgeleverd

        self.ore = np.zeros((N, H, W), bool)
        y, x, h, w = self.cfg.ore_patch
        self.ore[:, y:y + h, x:x + w] = True
        self._refresh_targets()
        return self

    # -------------------------------------------------- doelcellen berekenen
    def _refresh_targets(self):
        """Voor elke cel: de vlakke index van de cel voor/achter zich, en de
        uitvoertegel als die cel een ankerpunt zou zijn."""
        H, W = self.H, self.W
        yy, xx = np.meshgrid(np.arange(H), np.arange(W), indexing="ij")
        d = self.dirn.astype(np.int32)
        fy, fx = yy + DY[d], xx + DX[d]          # front
        by, bx = yy - DY[d], xx - DX[d]          # back
        self.front_ok = (fy >= 0) & (fy < H) & (fx >= 0) & (fx < W)
        self.back_ok = (by >= 0) & (by < H) & (bx >= 0) & (bx < W)
        self.front = (np.clip(fy, 0, H - 1) * W + np.clip(fx, 0, W - 1)).reshape(self.N, -1)
        self.back = (np.clip(by, 0, H - 1) * W + np.clip(bx, 0, W - 1)).reshape(self.N, -1)

        # De uitvoertegel: het MIDDEN VAN ÉÉN ZIJDE van de footprint, welke
        # zijde bepaalt de richting. Voor een 1x1
        # valt dit exact samen met `front` -- dat is het criterium waaraan de
        # formule moet voldoen, niet een toevalligheid.
        e = self.ent.astype(np.int32)
        h, w = GROOTTE_H[e], GROOTTE_W[e]
        uy = np.select([d == 0, d == 1, d == 2, d == 3],
                       [yy - 1, yy + h // 2, yy + h, yy + h // 2])
        ux = np.select([d == 0, d == 1, d == 2, d == 3],
                       [xx + w // 2, xx + w, xx + w // 2, xx - 1])
        self.uit_ok = (uy >= 0) & (uy < H) & (ux >= 0) & (ux < W)
        self.uit = (np.clip(uy, 0, H - 1) * W
                    + np.clip(ux, 0, W - 1)).reshape(self.N, -1)

    # ---------------------------------------------------------------- anker
    def is_anker(self):
        """(N,H,W) bool: staat hier het ankerpunt van een entiteit?

        Een lege cel heeft `anker == -1` en is dus nooit een anker.
        """
        return self.anker == self._cel_idx

    # ------------------------------------------------------------- bouwen
    def place(self, env_ids, ys, xs, ent_type, dirs):
        """Plaats entiteiten. Alle argumenten zijn arrays van gelijke lengte.

        `(ys, xs)` is het **ankerpunt** = de linkerbovenhoek van de
        footprint. Een plaatsing is geldig als de hele footprint binnen het
        bord valt en leeg is, en voor een drill bovendien als minstens één
        HOEKTEGEL op erts ligt.

        De loops hieronder gaan over de footprint (hooguit 3x3), niet over N.
        Dat is toegestaan: ze werken op alle werelden tegelijk.

        Let op: twee plaatsingen in dezelfde aanroep die elkaar overlappen
        worden niet tegen elkaar gecontroleerd. `env.step()` doet er hooguit
        één per wereld, dus dat komt niet voor.
        """
        env_ids = np.asarray(env_ids)
        ys, xs = np.asarray(ys), np.asarray(xs)
        ent_type, dirs = np.asarray(ent_type), np.asarray(dirs)

        h = GROOTTE_H[ent_type]
        w = GROOTTE_W[ent_type]

        # -- 1. past de footprint op het bord?
        legal = ((ys >= 0) & (xs >= 0)
                 & (ys + h <= self.H) & (xs + w <= self.W))

        # -- 2. is elke tegel van de footprint leeg?
        for dy in range(MAX_GROOTTE):
            for dx in range(MAX_GROOTTE):
                doet_mee = legal & (dy < h) & (dx < w)
                k = np.nonzero(doet_mee)[0]
                if not len(k):
                    continue
                staat = self.ent[env_ids[k], ys[k] + dy, xs[k] + dx]
                bezet = staat != EMPTY
                if self.cfg.fast_replace:
                    # Fast replace, en alleen belt-op-belt: een 1x1 vervangen
                    # door een 1x1 laat geen half bedekte footprint achter. Bij
                    # een gelijke richting is er niets te vervangen -- dat zou
                    # een verspilde beurt zijn die eruitziet als een geldige.
                    d_nu = self.dirn[env_ids[k], ys[k] + dy, xs[k] + dx]
                    vervangt = ((staat == BELT) & (ent_type[k] == BELT)
                                & (d_nu != dirs[k]))
                    bezet &= ~vervangt
                legal[k[bezet]] = False

        # -- 3. drill: minstens één hoek op erts
        k = np.nonzero(legal & (ent_type == DRILL))[0]
        if len(k):
            e_, y_, x_ = env_ids[k], ys[k], xs[k]
            hh, ww = h[k] - 1, w[k] - 1
            hoek = (self.ore[e_, y_, x_]
                    | self.ore[e_, y_, x_ + ww]
                    | self.ore[e_, y_ + hh, x_]
                    | self.ore[e_, y_ + hh, x_ + ww])
            legal[k[~hoek]] = False

        # -- 4. schrijven: type en richting op de hele footprint, buffers
        #       alleen op het anker
        k = np.nonzero(legal)[0]
        if len(k):
            e_, y_, x_ = env_ids[k], ys[k], xs[k]
            t_, d_ = ent_type[k], dirs[k]
            anker_idx = (y_ * self.W + x_).astype(np.int32)
            hh, ww = h[k], w[k]
            for dy in range(MAX_GROOTTE):
                for dx in range(MAX_GROOTTE):
                    j = np.nonzero((dy < hh) & (dx < ww))[0]
                    if not len(j):
                        continue
                    yy, xx = y_[j] + dy, x_[j] + dx
                    self.ent[e_[j], yy, xx] = t_[j]
                    self.dirn[e_[j], yy, xx] = d_[j]
                    self.anker[e_[j], yy, xx] = anker_idx[j]
            self.buf_in[e_, y_, x_] = 0
            self.buf_out[e_, y_, x_] = 0
            self.timer[e_, y_, x_] = 0
            self._refresh_targets()
        return legal

    # --------------------------------------------------------------- helpers
    def _gather(self, arr, idx):
        return arr.reshape(self.N, -1)[self._env_idx, idx]

    # ------------------------------------------------------------ belt-stap
    def _step_belts(self):
        """Fixed-point: een item schuift op als de tegel ervoor vrijkomt."""
        flat_item = self.item.reshape(self.N, -1)
        flat_ent = self.ent.reshape(self.N, -1)
        is_belt = flat_ent == BELT
        occupied = is_belt & (flat_item > 0)

        tgt = self.front
        tgt_is_belt = np.take_along_axis(is_belt, tgt, 1) & self.front_ok.reshape(self.N, -1)
        wants = occupied & tgt_is_belt
        tgt_occ = np.take_along_axis(occupied, tgt, 1)

        if not wants.any():
            return
        can = wants & ~tgt_occ
        # keten oplossen: max grid-diagonaal iteraties is ruim voldoende
        for _ in range(self.H + self.W):
            nxt = wants & (~tgt_occ | np.take_along_axis(can, tgt, 1))
            if np.array_equal(nxt, can):
                break
            can = nxt

        # Samenvloeiende belts: maar één bron mag winnen per doelcel. De
        # DOORLOPENDE belt gaat voor -- die met dezelfde richting als de
        # doeltegel -- en de invoeger vult alleen de gaten. Zo werkt het in
        # het spel (SPELREGELS.md N11). Pas daarna beslist de index, zodat
        # het deterministisch blijft.
        flat_dirn = self.dirn.reshape(self.N, -1)
        zijdelings = flat_dirn != np.take_along_axis(flat_dirn, tgt, 1)
        src_idx = np.broadcast_to(np.arange(self.HW), (self.N, self.HW))
        sleutel = zijdelings.astype(np.int32) * self.HW + src_idx
        winner = np.full((self.N, self.HW), 2 * self.HW, np.int32)
        np.minimum.at(winner, (np.repeat(self._env_idx, self.HW, 1)[can], tgt[can]),
                      sleutel[can])
        can &= np.take_along_axis(winner, tgt, 1) == sleutel

        if not can.any():
            return
        moving = np.nonzero(can)
        vals = flat_item[moving]
        # Vooruitgang tellen VOOR de verplaatsing: hoeveel dichter komt dit
        # item bij het doel? Een lus levert netto nul op (heen is terug), een
        # belt die van het doel af wijst is negatief. Beweging belonen zonder
        # richting zou een kringetje gratis geld maken -- gemeten: 39
        # bewegingen voor nul opbrengst (F34).
        vlak_afstand = self.doel_afstand.reshape(self.N, -1)
        winst = (vlak_afstand[moving]
                 - vlak_afstand[moving[0], tgt[moving]])
        np.add.at(self.transport, moving[0], winst)

        flat_item[moving] = 0                      # eerst bron leegmaken
        flat_item[moving[0], tgt[moving]] = vals   # dan doel vullen

    # ------------------------------------------------------------- machines
    def _step_machines(self):
        cfg = self.cfg
        ent, timer = self.ent, self.timer

        # Alleen het ANKER produceert. Zonder dit masker zou een 3x3-drill
        # negen keer per `drill_ticks` erts opleveren.
        anker = self.is_anker()

        busy = timer > 0
        timer[busy] -= 1
        done = busy & (timer == 0)

        # -- drills: erts uit de grond -> eigen outputbuffer
        drill = (ent == DRILL) & anker
        self.buf_out[done & drill] += 1
        start = drill & (timer == 0) & (self.buf_out < cfg.machine_out_cap)
        timer[start] = cfg.drill_ticks

        for kind, ticks, recipe, brandt in (
            (FURNACE, cfg.furnace_ticks, cfg.furnace_recipe, True),
            (ASSEMBLER, cfg.assembler_ticks, cfg.assembler_recipe, False),
        ):
            m = (ent == kind) & anker
            self.buf_out[done & m] += 1
            _, need, _ = recipe
            can_start = (m & (timer == 0) & (self.buf_in >= need)
                         & (self.buf_out < cfg.machine_out_cap))
            if brandt:
                # Een stone furnace is een BURNER: zonder brandstof staat hij
                # stil, hoeveel erts er ook in zit. De hele cyclus wordt hier
                # vooraf afgeschreven in plaats van tick voor tick -- het
                # verbruik per plaat is identiek en het scheelt een teller die
                # elke tick over alle N werelden moet lopen. Bewuste
                # versimpeling, zie ARCHITECTURE.md §6.
                can_start &= self.fuel >= ticks
                self.fuel[can_start] -= ticks
            self.buf_in[can_start] -= need
            timer[can_start] = ticks

        # -- drill duwt zelf op zijn uitvoertegel (zoals in het spel)
        self._machine_to_belt(DRILL, ORE, anker)

    def _machine_to_belt(self, kind, item_type, anker=None):
        """Een machine legt zelf een item op zijn uitvoertegel.

        Die tegel is het midden van één zijde van de footprint, niet de
        cel voor het anker -- voor een 1x1 is dat hetzelfde, voor een 3x3 niet.
        """
        if anker is None:
            anker = self.is_anker()
        flat_item = self.item.reshape(self.N, -1)
        flat_ent = self.ent.reshape(self.N, -1)
        tgt = self.uit

        src = (self.ent == kind) & (self.buf_out > 0) & anker
        src = src.reshape(self.N, -1) & self.uit_ok.reshape(self.N, -1)
        tgt_free = (np.take_along_axis(flat_ent, tgt, 1) == BELT) & \
                   (np.take_along_axis(flat_item, tgt, 1) == NO_ITEM)
        go = src & tgt_free
        if not go.any():
            return
        # dubbele claims op dezelfde beltcel voorkomen (vectorized)
        src_idx = np.broadcast_to(np.arange(self.HW), (self.N, self.HW))
        winner = np.full((self.N, self.HW), self.HW, np.int32)
        rows = np.broadcast_to(self._env_idx, (self.N, self.HW))
        np.minimum.at(winner, (rows[go], tgt[go]), src_idx[go])
        go &= np.take_along_axis(winner, tgt, 1) == src_idx
        e, s = np.nonzero(go)
        flat_item[e, tgt[e, s]] = item_type
        self.buf_out.reshape(self.N, -1)[e, s] -= 1

    # ------------------------------------------------------------ inserters
    def _step_inserters(self):
        cfg = self.cfg
        flat_ent = self.ent.reshape(self.N, -1)
        flat_item = self.item.reshape(self.N, -1)
        flat_in = self.buf_in.reshape(self.N, -1)
        flat_out = self.buf_out.reshape(self.N, -1)
        flat_timer = self.timer.reshape(self.N, -1)

        ins = (flat_ent == INSERTER) & (flat_timer == 0) & \
              self.front_ok.reshape(self.N, -1) & self.back_ok.reshape(self.N, -1)
        if not ins.any():
            return

        src, tgt = self.back, self.front
        src_ent = np.take_along_axis(flat_ent, src, 1)
        tgt_ent = np.take_along_axis(flat_ent, tgt, 1)
        src_item = np.take_along_axis(flat_item, src, 1)

        # Buffers van een multi-tile machine staan op zijn ANKER, niet op de
        # tegel waar de inserter tegenaan staat. Doorverwijzen dus -- daardoor
        # kan een inserter een 2x2-furnace vanaf elke zijde bedienen.
        flat_anker = self.anker.reshape(self.N, -1)
        src_buf = np.take_along_axis(flat_anker, src, 1)
        tgt_buf = np.take_along_axis(flat_anker, tgt, 1)
        src_buf = np.where(src_buf >= 0, src_buf, src)
        tgt_buf = np.where(tgt_buf >= 0, tgt_buf, tgt)

        src_out = np.take_along_axis(flat_out, src_buf, 1)

        # Wat pakt hij op? Let op: NIET uit een drill. Die duwt alleen op zijn
        # eigen outputtegel; een inserter kan er in het spel niets uit halen
        # (SPELREGELS.md N9). Stond hier wel, en gaf een keten van 3 tegels
        # die in Factorio niet bestaat.
        from_belt = (src_ent == BELT) & (src_item > 0)
        machine_item = np.zeros_like(src_item)
        machine_item[src_ent == FURNACE] = cfg.furnace_recipe[2]
        machine_item[src_ent == ASSEMBLER] = cfg.assembler_recipe[2]
        from_machine = np.isin(src_ent, [FURNACE, ASSEMBLER]) & (src_out > 0)

        # Een kist met `chest_bron` is een BRON en raakt niet leeg: zo is een
        # brandstoftoevoer een gegeven in plaats van een tweede mijnketen om
        # te bouwen. Een gewone kist blijft een eindpunt -- daar pakt niemand
        # iets uit.
        flat_bron = self.chest_bron.reshape(self.N, -1)
        src_bron = np.take_along_axis(flat_bron, src, 1)
        from_bron = (src_ent == CHEST) & (src_bron > 0)

        carried = np.where(from_belt, src_item,
                           np.where(from_bron, src_bron, machine_item))
        can_grab = ins & (from_belt | from_machine | from_bron)

        # waar zet hij het neer?
        tgt_item = np.take_along_axis(flat_item, tgt, 1)
        tgt_in = np.take_along_axis(flat_in, tgt_buf, 1)
        to_belt = (tgt_ent == BELT) & (tgt_item == NO_ITEM)
        to_chest = tgt_ent == CHEST
        to_furnace = (tgt_ent == FURNACE) & (carried == cfg.furnace_recipe[0]) \
            & (tgt_in < cfg.machine_in_cap)
        to_asm = (tgt_ent == ASSEMBLER) & (carried == cfg.assembler_recipe[0]) \
            & (tgt_in < cfg.machine_in_cap)
        # Coal gaat niet in de grondstofbuffer maar in de brandstoftank. Een
        # furnace die al ruim vol zit hoeft er geen bij.
        tgt_fuel = np.take_along_axis(self.fuel.reshape(self.N, -1), tgt_buf, 1)
        to_fuel = ((tgt_ent == FURNACE) & (carried == COAL)
                   & (tgt_fuel <= cfg.coal_ticks))
        go = can_grab & (to_belt | to_chest | to_furnace | to_asm | to_fuel)
        if not go.any():
            return

        e, s = np.nonzero(go)
        si, ti = src[e, s], tgt[e, s]
        si_buf, ti_buf = src_buf[e, s], tgt_buf[e, s]
        it = carried[e, s]

        take_belt = from_belt[e, s]
        flat_item[e[take_belt], si[take_belt]] = NO_ITEM
        # Alleen uit een MACHINE gaat er iets van de voorraad af. Een
        # bron-kist raakt niet leeg -- dat is de hele bedoeling -- dus die
        # staat hier bewust niet tussen.
        take_mach = from_machine[e, s]
        flat_out[e[take_mach], si_buf[take_mach]] -= 1

        put_belt = to_belt[e, s]
        flat_item[e[put_belt], ti[put_belt]] = it[put_belt]
        put_mach = (to_furnace | to_asm)[e, s]
        flat_in[e[put_mach], ti_buf[put_mach]] += 1
        put_fuel = to_fuel[e, s]
        self.fuel.reshape(self.N, -1)[e[put_fuel], ti_buf[put_fuel]] += cfg.coal_ticks
        put_chest = to_chest[e, s]
        np.add.at(self.chest, (e[put_chest], it[put_chest]), 1)

        flat_timer[e, s] = cfg.inserter_ticks

    # ----------------------------------------------------------------- tick
    def step(self, n_ticks=1):
        for _ in range(n_ticks):
            self._step_machines()
            self._step_inserters()
            if self.tick % self.cfg.belt_period == 0:
                self._step_belts()
            self.tick += 1
        return self
