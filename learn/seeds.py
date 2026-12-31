"""Which seeds are for what. A situation the network trained on proves nothing.

tasks/ measures and tests with seeds below 1 000 000; those stay out of it."""

TRAIN = range(1_000_000, 2_000_000)
DAGGER = range(2_000_000, 3_000_000)  # also trained on, once the network plays
VALIDATION = range(3_000_000, 3_100_000)  # to choose the best model
TEST = range(4_000_000, 4_100_000)  # only for the result that is reported


def take(which: range, first: int, count: int) -> range:
    chosen = which[first:first + count]
    if first < 0 or len(chosen) != count:
        raise ValueError(f"{count} seeds from {first} do not fit in {which}")
    return chosen
