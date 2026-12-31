"""Which seeds are for what. A situation the network trained on proves nothing.

tasks/ measures and tests with seeds below 1 000 000; those stay out of it."""

TRAIN = range(1_000_000, 2_000_000)
DAGGER = range(2_000_000, 3_000_000)  # also trained on, once the network plays
VALIDATION = range(3_000_000, 3_100_000)  # to choose the best model
# Only for a result that is reported. The first 2000 were used for the trial of
# 2026-12-31; a next result starts behind them.
TEST = range(4_000_000, 4_100_000)

# Products no network was trained on. Fixed on 2026-12-31, before any network saw
# one: 200 seeds for each of the 16 cases of step 2. Played once, by networks that
# were chosen already; the result is never used to choose or change one.
EXAM = {"steel-plate": range(5_000_000, 5_003_200), "stone-brick": range(5_100_000, 5_103_200)}


def take(which: range, first: int, count: int) -> range:
    chosen = which[first:first + count]
    if first < 0 or len(chosen) != count:
        raise ValueError(f"{count} seeds from {first} do not fit in {which}")
    return chosen
