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
NO_ITEM, ORE, PLATE, GEAR = range(4)
N_ITEM = 4
ITEM_CHAR = {NO_ITEM: " ", ORE: "o", PLATE: "p", GEAR: "g"}

# richtingen: 0=noord 1=oost 2=zuid 3=west
DY = np.array([-1, 0, 1, 0], dtype=np.int32)
DX = np.array([0, 1, 0, -1], dtype=np.int32)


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
    assembler_ticks: int = 15 # 2 platen -> 1 gear    (echt 60, 0,5s/speed 0,5)

    # --- buffergroottes -------------------------------------------------
    machine_out_cap: int = 8
    machine_in_cap: int = 8

    # --- recepten (input_item, input_count, output_item) -----------------
    furnace_recipe: tuple = (ORE, 1, PLATE)
    assembler_recipe: tuple = (PLATE, 2, GEAR)

    seed: int = 0
    ore_patch: tuple = field(default=(2, 2, 4, 4))  # y, x, h, w


class FactoSim:
    """Batched simulator. Alle publieke arrays hebben leading dim N."""

    def __init__(self, cfg: Config):
        self.cfg = cfg
        N, H, W = cfg.n_envs, cfg.height, cfg.width
        self.N, self.H, self.W = N, H, W
        self.HW = H * W
        self._env_idx = np.arange(N)[:, None]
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
        self.buf_out = np.zeros((N, H, W), np.int16)  # machine output
        self.timer = np.zeros((N, H, W), np.int16)
        self.chest = np.zeros((N, N_ITEM), np.int64)  # totaal afgeleverd

        self.ore = np.zeros((N, H, W), bool)
        y, x, h, w = self.cfg.ore_patch
        self.ore[:, y:y + h, x:x + w] = True
        self._refresh_targets()
        return self

    # -------------------------------------------------- doelcellen berekenen
    def _refresh_targets(self):
        """Voor elke cel: de vlakke index van de cel voor/achter zich."""
        H, W = self.H, self.W
        yy, xx = np.meshgrid(np.arange(H), np.arange(W), indexing="ij")
        d = self.dirn.astype(np.int32)
        fy, fx = yy + DY[d], xx + DX[d]          # front
        by, bx = yy - DY[d], xx - DX[d]          # back
        self.front_ok = (fy >= 0) & (fy < H) & (fx >= 0) & (fx < W)
        self.back_ok = (by >= 0) & (by < H) & (bx >= 0) & (bx < W)
        self.front = (np.clip(fy, 0, H - 1) * W + np.clip(fx, 0, W - 1)).reshape(self.N, -1)
        self.back = (np.clip(by, 0, H - 1) * W + np.clip(bx, 0, W - 1)).reshape(self.N, -1)

    # ------------------------------------------------------------- bouwen
    def place(self, env_ids, ys, xs, ent_type, dirs):
        """Plaats entiteiten. Alle argumenten zijn arrays van gelijke lengte."""
        env_ids = np.asarray(env_ids)
        ys, xs = np.asarray(ys), np.asarray(xs)
        ent_type, dirs = np.asarray(ent_type), np.asarray(dirs)

        legal = np.ones(len(env_ids), bool)
        # drill mag alleen op erts; de rest mag overal (ook op erts)
        on_ore = self.ore[env_ids, ys, xs]
        legal &= (ent_type != DRILL) | on_ore
        legal &= self.ent[env_ids, ys, xs] == EMPTY

        e, y, x = env_ids[legal], ys[legal], xs[legal]
        self.ent[e, y, x] = ent_type[legal]
        self.dirn[e, y, x] = dirs[legal]
        self.buf_in[e, y, x] = 0
        self.buf_out[e, y, x] = 0
        self.timer[e, y, x] = 0
        if legal.any():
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
        flat_item[moving] = 0                      # eerst bron leegmaken
        flat_item[moving[0], tgt[moving]] = vals   # dan doel vullen

    # ------------------------------------------------------------- machines
    def _step_machines(self):
        cfg = self.cfg
        ent, timer = self.ent, self.timer
        busy = timer > 0
        timer[busy] -= 1
        done = busy & (timer == 0)

        # -- drills: erts uit de grond -> eigen outputbuffer
        drill = ent == DRILL
        self.buf_out[done & drill] += 1
        start = drill & (timer == 0) & (self.buf_out < cfg.machine_out_cap)
        timer[start] = cfg.drill_ticks

        for kind, ticks, recipe in (
            (FURNACE, cfg.furnace_ticks, cfg.furnace_recipe),
            (ASSEMBLER, cfg.assembler_ticks, cfg.assembler_recipe),
        ):
            m = ent == kind
            self.buf_out[done & m] += 1
            _, need, _ = recipe
            can_start = (m & (timer == 0) & (self.buf_in >= need)
                         & (self.buf_out < cfg.machine_out_cap))
            self.buf_in[can_start] -= need
            timer[can_start] = ticks

        # -- drill duwt zelf op de belt ervoor (zoals in het spel)
        self._machine_to_belt(DRILL, ORE)

    def _machine_to_belt(self, kind, item_type):
        flat_item = self.item.reshape(self.N, -1)
        flat_ent = self.ent.reshape(self.N, -1)
        src = (self.ent == kind) & (self.buf_out > 0)
        src = src.reshape(self.N, -1) & self.front_ok.reshape(self.N, -1)
        tgt_free = (np.take_along_axis(flat_ent, self.front, 1) == BELT) & \
                   (np.take_along_axis(flat_item, self.front, 1) == NO_ITEM)
        go = src & tgt_free
        if not go.any():
            return
        # dubbele claims op dezelfde beltcel voorkomen (vectorized)
        src_idx = np.broadcast_to(np.arange(self.HW), (self.N, self.HW))
        winner = np.full((self.N, self.HW), self.HW, np.int32)
        rows = np.broadcast_to(self._env_idx, (self.N, self.HW))
        np.minimum.at(winner, (rows[go], self.front[go]), src_idx[go])
        go &= np.take_along_axis(winner, self.front, 1) == src_idx
        e, s = np.nonzero(go)
        flat_item[e, self.front[e, s]] = item_type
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
        src_out = np.take_along_axis(flat_out, src, 1)

        # Wat pakt hij op? Let op: NIET uit een drill. Die duwt alleen op zijn
        # eigen outputtegel; een inserter kan er in het spel niets uit halen
        # (SPELREGELS.md N9). Stond hier wel, en gaf een keten van 3 tegels
        # die in Factorio niet bestaat.
        from_belt = (src_ent == BELT) & (src_item > 0)
        machine_item = np.zeros_like(src_item)
        machine_item[src_ent == FURNACE] = cfg.furnace_recipe[2]
        machine_item[src_ent == ASSEMBLER] = cfg.assembler_recipe[2]
        from_machine = np.isin(src_ent, [FURNACE, ASSEMBLER]) & (src_out > 0)
        carried = np.where(from_belt, src_item, machine_item)
        can_grab = ins & (from_belt | from_machine)

        # waar zet hij het neer?
        tgt_item = np.take_along_axis(flat_item, tgt, 1)
        tgt_in = np.take_along_axis(flat_in, tgt, 1)
        to_belt = (tgt_ent == BELT) & (tgt_item == NO_ITEM)
        to_chest = tgt_ent == CHEST
        to_furnace = (tgt_ent == FURNACE) & (carried == cfg.furnace_recipe[0]) \
            & (tgt_in < cfg.machine_in_cap)
        to_asm = (tgt_ent == ASSEMBLER) & (carried == cfg.assembler_recipe[0]) \
            & (tgt_in < cfg.machine_in_cap)
        go = can_grab & (to_belt | to_chest | to_furnace | to_asm)
        if not go.any():
            return

        e, s = np.nonzero(go)
        si, ti = src[e, s], tgt[e, s]
        it = carried[e, s]

        take_belt = from_belt[e, s]
        flat_item[e[take_belt], si[take_belt]] = NO_ITEM
        take_mach = ~take_belt
        flat_out[e[take_mach], si[take_mach]] -= 1

        put_belt = to_belt[e, s]
        flat_item[e[put_belt], ti[put_belt]] = it[put_belt]
        put_mach = (to_furnace | to_asm)[e, s]
        flat_in[e[put_mach], ti[put_mach]] += 1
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
