"""Leaves the graphics card some room (Koen, 2026-12-31: about 60% on average).

After every step it waits in proportion to how long the card was busy. The
pieces are short, so the load is level and not minutes at full power and then a
pause. Waiting changes nothing in what is computed.
"""

from __future__ import annotations

import time
from collections.abc import Callable

import torch

GPU_SHARE = 0.6
GROUP = 1  # steps, of about 0.06 s each. With 4 the load still jumped between 0 and 98%


class Pace:
    """Call step() after every piece of work on the card."""

    def __init__(self, share: float = GPU_SHARE, group: int = GROUP, *,
                 clock: Callable[[], float] = time.perf_counter, sleep: Callable[[float], None] = time.sleep,
                 finish: Callable[[], None] = torch.cuda.synchronize):
        if not 0 < share <= 1:
            raise ValueError("the share of the graphics card is above 0 and at most 1")
        self.share, self.group = share, group
        self.clock, self.sleep, self.finish = clock, sleep, finish
        self.steps, self.begin = 0, clock()

    def step(self) -> None:
        if self.share == 1:
            return
        self.steps += 1
        if self.steps % self.group:
            return
        self.finish()  # until here the work was only handed over
        busy = self.clock() - self.begin
        self.sleep(busy * (1 / self.share - 1))
        self.begin = self.clock()
