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
        from factosim.train.ppo import ActorCritic, apply_mask

        self.torch = torch
        self.greedy = greedy
        self._apply_mask = apply_mask
        ckpt = torch.load(pad, map_location="cpu", weights_only=False)
        self.net = ActorCritic(env.n_channels, env.n_actions,
                               env.cfg.height, env.cfg.width)
        self.net.load_state_dict(ckpt["model"])
        self.net.eval()
        # Dezelfde beperking als tijdens de training, anders laat de trace
        # gedrag zien dat de policy nooit gehad heeft. Met een dynamisch
        # masker verandert die beperking per beurt, dus dan moet hij bij
        # elke zet opnieuw opgehaald worden -- één keer bij aanmaak was
        # precies de fout die deze regel wilde voorkomen.
        self.env = env
        self.dyn = getattr(env, "dyn_masker", False)
        self.mask = None if self.dyn else torch.as_tensor(env.action_mask())

    def act(self, obs):
        torch = self.torch
        mask = (torch.as_tensor(np.ascontiguousarray(self.env.geldige_acties()))
                if self.dyn else self.mask)
        with torch.no_grad():
            logits, _ = self.net(torch.as_tensor(obs))
            logits = self._apply_mask(logits, mask)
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


def kies_wereld(env, agent, kies, rng):
    """Speel alle werelden één keer en kies er één uit om te tonen.

    Zonder dit zie je altijd wereld 0, en die is meestal representatief voor
    niets. Juist een **mislukte** wereld is diagnostisch waardevol: bij
    `frac_nonzero = 0,99` zitten de leerzame gevallen in die laatste procent,
    en die vind je nooit door de eerste de beste episode te bekijken.

    De env wordt hierna opnieuw ge-reset, dus dit is een verkenning en geen
    meting. Belangrijk: dezelfde `seed` levert dezelfde werelden, dus de
    trace die erna volgt hoort bij de wereld die hier gekozen is.
    """
    obs = env.reset()
    if hasattr(agent, "reset"):
        agent.reset()
    for _ in range(env.build_steps):
        obs, _, _, info = env.step(np.asarray(agent.act(obs)))

    scoorde = info["produced"] > 0
    if kies == "gelukt":
        kandidaten = np.nonzero(scoorde)[0]
    elif kies == "mislukt":
        kandidaten = np.nonzero(~scoorde)[0]
    else:
        kandidaten = np.arange(env.sim.N)

    aantal, n = int(scoorde.sum()), env.sim.N
    samenvatting = (f"{aantal}/{n} werelden scoorden "
                    f"({aantal / n:.1%}); gezocht: {kies}")
    if not len(kandidaten):
        return None, samenvatting + " -- geen enkele gevonden"
    return int(rng.choice(kandidaten)), samenvatting


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--task", default="B.001", choices=sorted(TASKS))
    p.add_argument("--agent", default="scripted", choices=["scripted", "random"])
    p.add_argument("--checkpoint", default=None,
                   help="pad naar checkpoint.pt; overrulet --agent")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--n-envs", type=int, default=1,
                   help="hoeveel werelden spelen om uit te kiezen; alleen "
                        "zinvol samen met --kies")
    p.add_argument("--kies", default=None,
                   choices=["mislukt", "gelukt", "willekeurig"],
                   help="welke wereld je wil zien. 'mislukt' is de nuttigste: "
                        "daar zie je wát er misging in plaats van dat het lukte")
    p.add_argument("--dyn-masker", action="store_true",
                   help="speel met het dynamische actiemasker (F37). Zet dit "
                        "aan als het checkpoint ermee getraind is -- anders "
                        "speelt de policy in een andere env dan hij kent")
    p.add_argument("--frontier", action="store_true",
                   help="bovenop --dyn-masker: alleen cellen die aan iets "
                        "grenzen")
    p.add_argument("--instroom", action="store_true",
                   help="bovenop --dyn-masker: alleen de kop van een keten")
    p.add_argument("--out", default="experiments/traces")
    p.add_argument("--alle-stappen", action="store_true",
                   help="elke bouwstap in ASCII, niet alleen begin en eind")
    p.add_argument("--geen-html", action="store_true")
    args = p.parse_args()

    n_envs = max(args.n_envs, 1)
    if args.kies and n_envs == 1:
        n_envs = 256          # kiezen uit één wereld is geen kiezen

    cfg = Config(n_envs=n_envs, height=12, width=12, ore_patch=ORE_PATCH,
                 seed=args.seed)
    env = TASKS[args.task](cfg=cfg, dyn_masker=args.dyn_masker,
                           frontier=args.frontier, instroom=args.instroom)
    agent, agent_naam = maak_agent(args.agent, env, args.checkpoint, args.seed)

    wereld, samenvatting = 0, None
    if args.kies:
        wereld, samenvatting = kies_wereld(
            env, agent, args.kies, np.random.default_rng(args.seed))
        print(samenvatting)
        if wereld is None:
            raise SystemExit(
                f"Geen wereld die '{args.kies}' is. Probeer een andere "
                f"--seed, meer --n-envs, of --kies willekeurig.")
        print(f"getoond: wereld {wereld} van {n_envs}\n")
        # `kies_wereld` heeft al een episode gespeeld en `episode_trace`
        # speelt er zo nog een. Bij een task waar elke reset nieuwe werelden
        # trekt (B.002, B.003, B.005, C.002) is wereld `n` in die tweede
        # episode een ANDERE wereld -- dan toont de trace een mislukking
        # terwijl er "gelukt" boven staat. Een verse env met dezelfde seed
        # geeft bij reset exact de werelden waaruit gekozen is.
        env = TASKS[args.task](cfg=Config(n_envs=n_envs, height=12, width=12,
                                          ore_patch=ORE_PATCH, seed=args.seed),
                               dyn_masker=args.dyn_masker,
                               frontier=args.frontier,
                               instroom=args.instroom)
        agent, agent_naam = maak_agent(args.agent, env, args.checkpoint,
                                       args.seed)

    tr = episode_trace(env, agent, n=wereld, task=args.task,
                       agent_naam=agent_naam)

    # ------------------------------------------------------------- terminal
    print(f"task {args.task}   agent {agent_naam}   seed {args.seed}")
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
                                            seed=args.seed),
                                 dyn_masker=args.dyn_masker,
                                 frontier=args.frontier,
                                 instroom=args.instroom)
    start_env.reset()
    print(render_grid(start_env.sim, 0,
                      kop="STARTPOSITIE (voorgebouwd door de task)"))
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
    if args.kies:
        stam += f"-{args.kies}{wereld}"

    (out / f"{stam}.json").write_text(
        json.dumps(tr, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\ngeschreven: {out / (stam + '.json')}")

    if not args.geen_html:
        pad = out / f"{stam}.html"
        pad.write_text(to_html(tr), encoding="utf-8")
        print(f"geschreven: {pad}   <- open dit in een browser")


def _herspeel_en_toon(args, agent, tr):
    """Elke bouwstap als schaakbord, rechtstreeks uit de trace.

    Herspeelde vroeger de episode in een verse env. Dat gaf bij een task met
    variatie een ANDERE wereld dan die in de trace stond -- twee plaatjes die
    elk op zichzelf klopten maar niet bij elkaar hoorden.
    """
    for s in tr["stappen"][1:]:
        print(_bord_uit_trace(tr, s["stap"], f"NA STAP {s['stap']}: {s['label']}"))
        print()


def _bord_uit_trace(tr, stap, kop):
    """Eén momentopname uit de trace als schaakbord.

    Bewust uit de TRACE en niet uit een levende sim: zo tonen terminal en
    HTML gegarandeerd dezelfde wereld.
    """
    s = tr["stappen"][stap]
    regels = [kop]
    regels.append("     " + " ".join(f"{x:>3d}" for x in range(tr["breedte"])))

    ent_code = [".", "D", "b", "i", "F", "A", "C"]
    dir_code = ["^", ">", "v", "<"]
    item_code = [".", "o", "p", "g"]
    richtbaar, machine = {1, 2, 3}, {1, 4, 5}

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
    regels.append(f"tick {s['tick']}   kist: {kist}")
    return "\n".join(regels)


def _eindbord(tr):
    return _bord_uit_trace(tr, len(tr["stappen"]) - 1,
                           f"EINDRESULTAAT (tick {tr['stappen'][-1]['tick']}, "
                           f"na nadraaien)")


if __name__ == "__main__":
    main()
