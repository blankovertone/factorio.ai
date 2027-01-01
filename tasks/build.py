"""Learning task 2, "build from nothing" (docs/leertaken/L2-bouw-vanaf-nul.md)

    python -m tasks.build measure --step 3                       script, random and idle
    python -m tasks.build measure --step 3 --network <model>     and a network, on the processor

Step 1: two or three parts are missing. 2: only the drill and the chest are there.
3: only the ore and the chest. 4: the same, with an obstacle. The seeds are those of
our own measurements, below 1 million: nothing is ever trained or examined on them.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from game.chains import ORES
from tasks.faults import L2, faults_in
from tasks.measure import measure
from tasks.players import PLAYERS, is_network

OWN_SEEDS = 1_000_000  # learn/seeds.py begins here


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    m = parser.add_subparsers(dest="command", required=True).add_parser("measure")
    m.add_argument("--step", type=int, choices=L2, required=True, help="of L2")
    m.add_argument("--seeds", type=int, default=20, help="per fault and player")
    m.add_argument("--first", type=int, default=0, help="the first seed")
    m.add_argument("--players", nargs="+", choices=PLAYERS, default=["script", "random", "idle"])
    m.add_argument("--network", help="a model (.pt) that plays too")
    m.add_argument("--faults", nargs="+", metavar="FAULT", help="default: all of the step")
    m.add_argument("--product", choices=ORES, help="ask for this one every time; otherwise the seed picks one, never steel or bricks")
    m.add_argument("--servers", type=int, default=2)
    m.add_argument("--server", nargs=4, metavar=("NAME", "GAME_PORT", "RCON_PORT", "CORE"), default=["build", "35300", "28300", "13"],
                   help="the servers are NAME-1 and so on, and count up from these ports and this processor core")
    m.add_argument("--out", type=Path, help="write every episode here as well, one line each")
    args = parser.parse_args(arguments)
    step = L2[args.step]
    faults = args.faults or faults_in(step)
    if unknown := set(faults) - set(faults_in(step)):
        parser.error(f"not in step {args.step}: {', '.join(sorted(unknown))}; choose from {', '.join(faults_in(step))}")
    if args.network and not (is_network(args.network) and Path(args.network).is_file()):
        parser.error(f"{args.network} is not a model")
    if args.first < 0 or args.first + args.seeds > OWN_SEEDS:
        parser.error(f"only seeds below {OWN_SEEDS}: the others are for training and examining")
    name, game_port, rcon_port, core = args.server
    players = args.players + ([args.network] if args.network else [])
    outcomes = measure(args.seeds, args.servers, args.first, players, faults, args.product, step,
                       name=name, game_port=int(game_port), rcon_port=int(rcon_port), core=int(core))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text("".join(json.dumps(asdict(o)) + "\n" for o in outcomes), encoding="utf-8")


if __name__ == "__main__":
    main()
