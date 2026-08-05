"""
Batched gym-achtige wrapper. Let op: geen gym.Env per environment, maar
één object dat N werelden tegelijk stapt. Dat is precies het punt --
je hebt geen SubprocVecEnv nodig, dus geen straggler-probleem op je
hybride P/E-cores.

Actie-encoding (v0, bewust dom):
    a = 0                       -> no-op
    a = 1 + ((cell * 6) + t) * 4 + d
Voor 16x16 zijn dat 6145 acties. Dat is groot. Zodra dit werkt wil je
naar een gefactoriseerde policy (aparte heads voor cel / type / richting),
maar begin niet daarmee -- eerst zien of het uberhaupt leert.
"""

import numpy as np
from .sim import (FactoSim, Config, PLACEABLE, N_ENT, N_ITEM, GEAR, PLATE,
                  EMPTY, BELT, INSERTER, DRILL, FURNACE, ASSEMBLER, CHEST)

N_PLACEABLE = len(PLACEABLE)
PLACE_LUT = np.array(PLACEABLE, np.int8)


class FactoEnv:
    def __init__(self, cfg: Config, build_steps=24, ticks_per_step=40,
                 settle_ticks=600, target_item=PLATE, first_item_bonus=5.0,
                 illegal_penalty=0.05):
        self.cfg = cfg
        self.sim = FactoSim(cfg)
        self.build_steps = build_steps
        self.ticks_per_step = ticks_per_step
        self.settle_ticks = settle_ticks
        self.target = target_item
        self.first_item_bonus = first_item_bonus
        self.illegal_penalty = illegal_penalty
        self.n_actions = 1 + cfg.height * cfg.width * N_PLACEABLE * 4
        self.n_channels = N_ENT + 4 + 1 + (N_ITEM - 1) + 2

    # ------------------------------------------------------------------
    def reset(self):
        self.sim.reset()
        self.t = 0
        self._prev = self.sim.chest[:, self.target].copy()
        self._scored = np.zeros(self.sim.N, bool)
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
        directional = np.isin(s.ent, [BELT, INSERTER, DRILL, FURNACE, ASSEMBLER])
        for d in range(4):
            obs[:, c] = directional & (s.dirn == d)
            c += 1
        obs[:, c] = s.ore; c += 1
        for it in range(1, N_ITEM):
            obs[:, c] = s.item == it
            c += 1
        obs[:, c] = s.buf_in / self.cfg.machine_in_cap; c += 1
        obs[:, c] = s.buf_out / self.cfg.machine_out_cap; c += 1
        return obs

    # ------------------------------------------------------------------
    def decode(self, actions):
        """actions: (N,) int -> (mask_place, y, x, ent, dir)"""
        a = np.asarray(actions)
        place = a > 0
        k = np.maximum(a - 1, 0)
        d = k % 4; k //= 4
        t = k % N_PLACEABLE; k //= N_PLACEABLE
        y, x = k // self.cfg.width, k % self.cfg.width
        return place, y, x, PLACE_LUT[t], d

    # ------------------------------------------------------------------
    def step(self, actions):
        s = self.sim
        place, y, x, ent, d = self.decode(actions)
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

        obs = self.observe()
        dones = np.full(s.N, done)
        return obs, reward, dones, {"illegal": illegal, "produced": cur.copy()}

    # ------------------------------------------------------------------
    def random_actions(self, rng, place_prob=0.9):
        """Uniform random -- je vloer-baseline."""
        a = rng.integers(1, self.n_actions, size=self.sim.N)
        a[rng.random(self.sim.N) > place_prob] = 0
        return a
