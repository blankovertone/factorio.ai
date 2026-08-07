"""B.002 per gatpositie: welke van de vijf kent hij, en weet hij dat zelf?

**`frac_nonzero` is op B.002 een telling, geen schaal.** Het gat komt uit vijf
posities, dus de score kan maar zes waarden aannemen: 0/5 tot 5/5. Een
gemiddelde van 0,777 klinkt precies maar betekent "vier van de vijf"; het
verschil tussen 0,598 en 0,777 is één positie. Wie die getallen als continu
leest, trekt conclusies uit ruis -- dat is op 2026-08-07 vier keer bijna
gebeurd (F26, F29).

Dit script splitst uit waar het naar toe hoort:

    per gatpositie   welke posities kent hij, en welke niet
    klaar-kolom      zegt hij daar ook dat hij klaar is

Die tweede kolom is een gratis kwaliteitsmeter (F28): zegt hij klaar in
precies de werelden die scoren, dan weet hij wanneer hij goed zit.

    python scripts/b002_per_gat.py --run experiments/runs/<runmap>
    python scripts/b002_per_gat.py            # alleen vloer en plafond
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np

from factosim.agents import RandomAgent, ScriptedAgent
from factosim.sim import Config
from factosim.tasks import BELT_X, ORE_PATCH, TASKS


def bouw(n_envs, seed, klaar_bonus=0.0):
    return TASKS["B.002"](Config(n_envs=n_envs, height=12, width=12,
                                 ore_patch=ORE_PATCH, seed=seed),
                          klaar_bonus=klaar_bonus)


def speel(env, agent, episodes):
    """Score en klaar-rate per gatpositie.

    De gatpositie wordt bij elke reset opnieuw getrokken, dus die leggen we
    per episode vast vóór we spelen.
    """
    posities = list(BELT_X)
    raak = np.zeros(len(posities))
    klaar = np.zeros(len(posities))
    totaal = np.zeros(len(posities))
    for _ in range(episodes):
        obs = env.reset()
        gat = env.gat_x.copy()
        info = None
        for _ in range(env.build_steps):
            obs, _, _, info = env.step(agent.act(obs))
        for i, x in enumerate(posities):
            hier = gat == x
            raak[i] += (info["produced"][hier] > 0).sum()
            klaar[i] += (info["klaar_beurt"][hier] > 0).sum()
            totaal[i] += hier.sum()
    t = np.maximum(totaal, 1)
    return raak / t, klaar / t


def netwerk_agent(pad, env, device, greedy=True):
    import torch
    from factosim.train.ppo import ActorCritic, PPOConfig, apply_mask

    ckpt = torch.load(pad, map_location="cpu", weights_only=False)
    net = ActorCritic(env.n_channels, env.n_actions, env.cfg.height,
                      env.cfg.width, tuple(PPOConfig(**ckpt["ppo_config"]).channels)).to(device)
    net.load_state_dict(ckpt["model"])
    net.eval()
    mask = torch.as_tensor(env.action_mask(), device=device)

    class _Agent:
        def act(self, obs):
            with torch.no_grad():
                logits, _ = net(torch.from_numpy(obs).to(device))
                logits = apply_mask(logits, mask)
                a = (logits.argmax(-1) if greedy else
                     torch.distributions.Categorical(logits=logits).sample())
            return a.cpu().numpy()

        def reset(self):
            pass

    return _Agent()


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0],
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--run", default=None, metavar="MAP")
    p.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    p.add_argument("--n-envs", type=int, default=512)
    p.add_argument("--episodes", type=int, default=8)
    p.add_argument("--eval-seed", type=int, default=10_000)
    p.add_argument("--device", default=None)
    a = p.parse_args()

    device = a.device
    if device is None:
        try:
            import torch
            device = "cuda" if torch.cuda.is_available() else "cpu"
        except ImportError:
            device = "cpu"

    posities = list(BELT_X)
    print(f"\nB.002 per gatpositie · {a.n_envs} envs × {a.episodes} episodes\n")
    print(f"{'':>22s} " + " ".join(f"{'x='+str(x):>7s}" for x in posities)
          + f" {'totaal':>9s}")

    env = bouw(a.n_envs, a.eval_seed)
    sc, _ = speel(env, RandomAgent(env, seed=a.eval_seed), a.episodes)
    print(f"{'random (vloer)':>22s} " + " ".join(f"{v:>7.3f}" for v in sc)
          + f" {sc.mean():>9.3f}")

    env = bouw(a.n_envs, a.eval_seed)
    sc, _ = speel(env, ScriptedAgent(env), a.episodes)
    print(f"{'scripted (plafond)':>22s} " + " ".join(f"{v:>7.3f}" for v in sc)
          + f" {sc.mean():>9.3f}")

    if not a.run:
        return
    run = Path(a.run)
    if not run.is_absolute():
        run = ROOT / run
    print()
    for s in a.seeds:
        wijzer = run / f"seed{s}" / "checkpoint.txt"
        if not wijzer.exists():
            print(f"{'seed ' + str(s):>22s}   (geen checkpoint)")
            continue
        env = bouw(a.n_envs, a.eval_seed)
        agent = netwerk_agent(Path(wijzer.read_text(encoding="utf-8").strip()),
                              env, device)
        sc, kl = speel(env, agent, a.episodes)
        gekend = int((sc > 0.5).sum())
        print(f"{'seed ' + str(s) + ' score':>22s} "
              + " ".join(f"{v:>7.3f}" for v in sc)
              + f" {sc.mean():>9.3f}   ({gekend} van {len(posities)} gekend)")
        print(f"{'zegt klaar':>22s} " + " ".join(f"{v:>7.3f}" for v in kl))

    print("\nscore per positie is 0 of 1: hij kent hem of niet. Het gemiddelde "
          "is dus\neen telling met zes mogelijke waarden -- lees het zo, niet "
          "als schaal.")


if __name__ == "__main__":
    main()
