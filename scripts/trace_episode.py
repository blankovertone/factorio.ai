"""Speel één episode en leg vast wat er gebeurde -- in de terminal en in HTML.

Bedoeld om samen naar te kijken: wat stond er, wat heeft de agent geplaatst,
en wat kwam er uit. De spelregels staan in docs/SPELREGELS.md.

Draai:
    python scripts/trace_episode.py                          # t1 met de scripted agent
    python scripts/trace_episode.py --task B.002
    python scripts/trace_episode.py --agent random --seed 3
    python scripts/trace_episode.py --checkpoint experiments/runs/<run>/seed0/checkpoint.pt
    python scripts/trace_episode.py --alle-stappen           # elke bouwstap in ASCII

Standaard schrijft hij naar experiments/traces/ -- klein genoeg om te
committen, zodat een resultaat ook op de andere machine te bekijken is.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np

from factosim.agents import RandomAgent, ScriptedAgent
from factosim.explain import LEGENDA, render_grid
from factosim.sim import Config
from factosim.tasks import ORE_PATCH, TASKS
from factosim.trace import episode_trace
from factosim.viewer import to_html


class CheckpointAgent:
    """Een getrainde policy achter dezelfde `act(obs)` als de andere agents.

    Torch wordt hier pas geimporteerd: op de laptop staat het niet en dan
    moeten scripted en random gewoon blijven werken.
    """

    def __init__(self, env, pad, greedy=True):
        import torch
        from factosim.train.ppo import ActorCritic

        self.torch = torch
        self.greedy = greedy
        ckpt = torch.load(pad, map_location="cpu", weights_only=False)
        self.net = ActorCritic(env.n_channels, env.n_actions,
                               env.cfg.height, env.cfg.width)
        self.net.load_state_dict(ckpt["model"])
        self.net.eval()

    def act(self, obs):
        torch = self.torch
        with torch.no_grad():
            logits, _ = self.net(torch.as_tensor(obs))
            if self.greedy:
                return logits.argmax(-1).numpy()
            probs = torch.distributions.Categorical(logits=logits)
            return probs.sample().numpy()

    def reset(self):
        pass


def maak_agent(naam, env, checkpoint, seed):
    if checkpoint:
        return CheckpointAgent(env, checkpoint), f"checkpoint {Path(checkpoint).name}"
    if naam == "random":
        return RandomAgent(env, seed=seed), "random"
    return ScriptedAgent(env), "scripted"


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--task", default="B.001", choices=sorted(TASKS))
    p.add_argument("--agent", default="scripted", choices=["scripted", "random"])
    p.add_argument("--checkpoint", default=None,
                   help="pad naar checkpoint.pt; overrulet --agent")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--out", default="experiments/traces")
    p.add_argument("--alle-stappen", action="store_true",
                   help="elke bouwstap in ASCII, niet alleen begin en eind")
    p.add_argument("--geen-html", action="store_true")
    args = p.parse_args()

    cfg = Config(n_envs=1, height=12, width=12, ore_patch=ORE_PATCH,
                 seed=args.seed)
    env = TASKS[args.task](cfg=cfg)
    agent, agent_naam = maak_agent(args.agent, env, args.checkpoint, args.seed)

    tr = episode_trace(env, agent, n=0, taak=args.task, agent_naam=agent_naam)

    # ------------------------------------------------------------- terminal
    print(f"taak {args.task}   agent {agent_naam}   seed {args.seed}")
    print(f"doel-item: {tr['doel_item']}   {tr['erts_tekst']}")
    print(f"{tr['build_steps']} bouwbeurten van {tr['ticks_per_step']} ticks, "
          f"daarna {tr['settle_ticks']} ticks nadraaien")
    print()
    print(LEGENDA)

    # NIET env.reset() op de env die net gespeeld is: taken met variatie
    # (B.002) trekken bij elke reset een nieuwe wereld, en dan toon je een
    # startpositie waar de trace helemaal niet over gaat. Een verse env met
    # dezelfde seed geeft wél exact de wereld die hierboven gespeeld is.
    start_env = TASKS[args.task](cfg=Config(n_envs=1, height=12, width=12,
                                            ore_patch=ORE_PATCH,
                                            seed=args.seed))
    start_env.reset()
    print(render_grid(start_env.sim, 0,
                      kop="STARTPOSITIE (voorgebouwd door de taak)"))
    print()

    for s in tr["stappen"][1:]:
        vlag = "  <-- geweigerd" if s["illegaal"] else ""
        print(f"  stap {s['stap']}: {s['label']}"
              f"   beloning {s['reward']:+.2f}{vlag}")
    print()

    if args.alle_stappen:
        _herspeel_en_toon(args, agent, tr)

    print(_eindbord(tr))
    print()
    print(f"totale beloning: {tr['totaal_reward']:+.2f}   "
          f"geproduceerd: {tr['stappen'][-1]['geproduceerd']} {tr['doel_item']}")

    # ---------------------------------------------------------------- files
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    stam = f"{args.task}-{agent_naam.split()[0]}-seed{args.seed}"

    (out / f"{stam}.json").write_text(
        json.dumps(tr, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\ngeschreven: {out / (stam + '.json')}")

    if not args.geen_html:
        pad = out / f"{stam}.html"
        pad.write_text(to_html(tr), encoding="utf-8")
        print(f"geschreven: {pad}   <- open dit in een browser")


def _herspeel_en_toon(args, agent, tr):
    """Elke bouwstap als schaakbord. Aparte doorloop omdat de trace de
    ruwe arrays bewaart en `render_grid` een levende sim wil."""
    cfg = Config(n_envs=1, height=12, width=12, ore_patch=ORE_PATCH,
                 seed=args.seed)
    env = TASKS[args.task](cfg=cfg)
    obs = env.reset()
    if hasattr(agent, "reset"):
        agent.reset()
    for i in range(env.build_steps):
        acties = np.asarray(agent.act(obs))
        obs, _, _, _ = env.step(acties)
        s = tr["stappen"][i + 1]
        print(render_grid(env.sim, 0, kop=f"NA STAP {i + 1}: {s['label']}"))
        print()


def _eindbord(tr):
    """Het eindresultaat uit de trace zelf, zodat dit gegarandeerd hetzelfde
    is als wat de HTML toont."""
    s = tr["stappen"][-1]
    regels = [f"EINDRESULTAAT (tick {s['tick']}, na nadraaien)"]
    regels.append("     " + " ".join(f"{x:>3d}" for x in range(tr["breedte"])))

    ent_code = [".", "D", "b", "i", "F", "A", "C"]
    dir_code = ["^", ">", "v", "<"]
    item_code = [".", "o", "p", "g"]
    richtbaar, machine = {1, 2, 3, 4, 5}, {1, 4, 5}

    for y in range(tr["hoogte"]):
        cellen = []
        for x in range(tr["breedte"]):
            e = s["ent"][y][x]
            if e == 0:
                cellen.append(" : " if tr["erts"][y][x] else " . ")
                continue
            d = dir_code[s["dir"][y][x]] if e in richtbaar else " "
            if e == 2:
                inhoud = item_code[s["item"][y][x]]
            elif e in machine:
                uit = s["buf_out"][y][x]
                inhoud = "+" if uit > 9 else (str(uit) if uit else ".")
            else:
                inhoud = "."
            cellen.append(ent_code[e] + d + inhoud)
        regels.append(f"{y:>3d}  " + " ".join(cellen))

    kist = ", ".join(f"{k}={v}" for k, v in s["kist"].items()) or "leeg"
    regels.append("")
    regels.append(f"kist: {kist}")
    return "\n".join(regels)


if __name__ == "__main__":
    main()
