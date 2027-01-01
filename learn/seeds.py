"""Which seeds are for what. A situation the network trained on proves nothing.

tasks/ measures and tests with seeds below 1 000 000; those stay out of it. On
real maps the million a seed is in also decides which maps it can get (MAPS in
tasks/lands.py), so the maps to train, choose and test on differ as well."""

TRAIN = range(1_000_000, 2_000_000)
DAGGER = range(2_000_000, 3_000_000)  # also trained on, once the network plays
KOEN = range(2_900_000, 3_000_000)  # the end of it: exercises that Koen plays himself (F88, F90), never trained on
VALIDATION = range(3_000_000, 3_100_000)  # to choose the best model
# Only for a result that is reported. The first 2000 were used for the trial of
# 2026-12-31, and those up to 6800 for the result of F80; a next one starts behind
# them.
TEST = range(4_000_000, 4_050_000)
# Steps 3 and 4 of L1, real maps with one fault and with two. Fixed on 2027-01-01,
# before any of them was played.
TEST_REAL, TEST_PAIRS = range(4_050_000, 4_060_000), range(4_060_000, 4_070_000)
# Step 5, assemblers of somebody else on the grass field. Fixed on 2027-01-01,
# before any of them was played.
TEST_ASSEMBLERS = range(4_070_000, 4_080_000)

# Products no network was trained on. Fixed on 2026-12-31, before any network saw
# one: 200 seeds for each of the 16 cases of step 2. Played once, by networks that
# were chosen already; the result is never used to choose or change one.
EXAM = {"steel-plate": range(5_000_000, 5_003_200), "stone-brick": range(5_100_000, 5_103_200)}


def test_of(step: int) -> range:
    return {3: TEST_REAL, 4: TEST_PAIRS, 5: TEST_ASSEMBLERS}.get(step, TEST)


def take(which: range, first: int, count: int) -> range:
    chosen = which[first:first + count]
    if first < 0 or len(chosen) != count:
        raise ValueError(f"{count} seeds from {first} do not fit in {which}")
    return chosen
