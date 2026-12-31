"""The neural network: it first imitates the script, then plays by itself.

    python -m learn.collect    the script plays and answers what it would do
    python -m learn.dagger     the network learns those answers, plays, and learns from
                               what the script would have done there; for every seed
    python -m learn.evaluate   the network plays in the game, on new seeds
    python -m learn.report     success per fault, next to random and the script
    python -m learn.exam       the same on products nobody trained on
    python -m learn.train      only the training, to try something out
"""
