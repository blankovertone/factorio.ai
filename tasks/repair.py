"""Learning task 1, "what is missing?" (docs/leertaken/L1-wat-ontbreekt-er.md)

    python -m tasks.repair measure     success per fault for every player
    python -m tasks.repair show        play every fault on the viewer server
"""

from __future__ import annotations

import argparse

from game.chains import ORES
from tasks.faults import ASSEMBLERS, NAMES, faults_in
from tasks.measure import measure
from tasks.players import PLAYERS
from tasks.show import show


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    m = commands.add_parser("measure")
    m.add_argument("--seeds", type=int, default=20, help="per fault and player")
    m.add_argument("--first", type=int, default=0, help="the first seed")
    m.add_argument("--servers", type=int, default=8)
    m.add_argument("--players", nargs="+", choices=PLAYERS, default=list(PLAYERS))
    m.add_argument("--faults", nargs="+", choices=[*NAMES, *ASSEMBLERS, *faults_in(4)], metavar="FAULT", help="default: all of the step")
    s = commands.add_parser("show")
    m.add_argument("--step", type=int, choices=(1, 2, 3, 4, 5), default=2, help="of L1; 3 is real terrain, see tasks.lands, 4 has two faults on it, 5 assemblers in the way")
    for command in (m, s):
        command.add_argument("--product", choices=ORES, help="ask for this one every time; otherwise the seed picks one, never steel or bricks")
    s.add_argument("--faults", nargs="+", choices=NAMES, default=list(NAMES))
    s.add_argument("--seed", type=int, default=1)
    s.add_argument("--pause", type=float, default=2.5, help="seconds between two actions")
    s.add_argument("--server", nargs=3, metavar=("NAME", "GAME_PORT", "RCON_PORT"), default=["watch", "34197", "27015"])
    args = parser.parse_args()
    if args.command == "measure":
        measure(args.seeds, args.servers, args.first, args.players,
                args.faults or faults_in(args.step), args.product, args.step)
    else:
        name, game_port, rcon_port = args.server
        show(name, int(game_port), int(rcon_port), args.faults, args.seed, args.pause, args.product)


if __name__ == "__main__":
    main()
