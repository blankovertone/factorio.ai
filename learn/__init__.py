"""The neural network: it first imitates the script, then plays by itself.

    python -m learn.collect    the script plays and answers what it would do
    python -m learn.dagger     the network learns those answers, plays, and learns from
                               what the script would have done there; for every seed
    python -m learn.maps       goes on with real maps and assemblers
    python -m learn.nothing    goes on with learning task 2, build from nothing
    python -m learn.relabel    after a change of the script: new answers to the old
                               situations; learn.maps --old then learns those
    python -m learn.evaluate   the network plays in the game, on new seeds
    python -m learn.report     success per fault, next to random and the script
    python -m learn.exam       the same on products nobody trained on
    python -m learn.train      only the training, to try something out
"""

import os

# Before numpy is imported: it sets 0.6 GB aside for its threads, in every playing
# process, and nothing here does the matrix work they are for.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
