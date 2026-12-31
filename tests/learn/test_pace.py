"""The limit on the graphics card, with a clock of its own."""

import pytest

from learn.pace import Pace


class Time:
    def __init__(self):
        self.now, self.busy, self.waits = 0.0, 0.0, []

    def work(self, seconds):
        self.now += seconds
        self.busy += seconds

    def sleep(self, seconds):
        self.now += seconds
        self.waits.append(seconds)


def paced(share, steps, seconds=0.06):
    t = Time()
    pace = Pace(share, clock=lambda: t.now, sleep=t.sleep, finish=lambda: None)
    for _ in range(steps):
        t.work(seconds)
        pace.step()
    return t


@pytest.mark.parametrize("share", [0.3, 0.6, 0.9])
def test_the_card_is_busy_for_its_share_in_short_groups(share):
    t = paced(share, 400)
    assert t.busy / t.now == pytest.approx(share)
    assert len(t.waits) == 100 and max(t.waits) < 1


def test_without_a_limit_it_never_waits():
    assert not paced(1.0, 100).waits


@pytest.mark.parametrize("share", [0, 1.1, 60])
def test_a_wrong_share_is_refused(share):
    with pytest.raises(ValueError, match="at most 1"):
        Pace(share)
