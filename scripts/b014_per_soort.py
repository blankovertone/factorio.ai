"""B.014 uitgesplitst: kiest de agent per positie, of legt hij overal hetzelfde?

**De uitkomst van B.014 is drie getallen, geen één.** Wat er werkt hangt af
van waar het gat ligt (gemeten 2026-08-07, vastgelegd in `tests/test_env.py`):

| gat            | belt | inserter |
|----------------|------|----------|
| recht stuk     | ja   | ja       |
| de bocht       | ja   | **nee**  |
| naast de kist  | **nee** | ja    |

Een inserter verplaatst 180 graden -- oost<>west of noord<>zuid -- van belt
naar belt of van belt naar kist. Hij kan geen hoek om; een belt kan geen kist
vullen.

Daaruit volgt hoe je de tabel leest:

    hoog / hoog / nul      -> legt overal een BELT
    hoog / nul  / hoog     -> legt overal een INSERTER
    hoog / hoog / hoog     -> leest de cel en kiest
    laag / laag / laag     -> heeft de task niet geleerd

Het rechte stuk is de controle: daar kan hij niet fout kiezen, alleen de
richting moet kloppen. Zakt hij daar in, dan is het probleem niet
belt-versus-inserter maar iets anders.

    python scripts/b014_per_soort.py --run experiments/runs/<runmap>
    python scripts/b014_per_soort.py            # alleen vloer en plafond
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np

from factosim.agents import RandomAgent, ScriptedAgent
from factosim.sim import Config
from factosim.tasks import GAT_NAAM, ORE_PATCH, TASKS


def bouw(n_envs, seed):
    return TASKS["B.014"](Config(n_envs=n_envs, height=12, width=12,
                                 ore_patch=ORE_PATCH, seed=seed))


def speel(env, agent, episodes):
    """Score per gatsoort. Eén episode telt per wereld mee bij de soort die
    díé wereld had -- de soort wordt bij elke reset opnieuw getrokken."""
    raak = np.zeros(3)
    totaal = np.zeros(3)
    for _ in range(episodes):
        obs = env.reset()
        soort = env.gat_soort.copy()          # vóór het spelen vastleggen
        info = None
        for _ in range(env.build_steps):
            obs, _, _, info = env.step(agent.act(obs))
        gescoord = info["produced"] > 0
        for s in range(3):
            hier = soort == s
            raak[s] += gescoord[hier].sum()
            totaal[s] += hier.sum()
    return raak / np.maximum(totaal, 1), totaal


def netwerk_agent(pad, env, device, greedy=True):
    """Een checkpoint als agent met dezelfde `act()`-interface als de rest."""
    import torch
    from factosim.train.ppo import ActorCritic, PPOConfig, apply_mask

    ckpt = torch.load(pad, map_location="cpu", weights_only=False)
    cfg = PPOConfig(**ckpt["ppo_config"])
    net = ActorCritic(env.n_channels, env.n_actions, env.cfg.height,
                      env.cfg.width, tuple(cfg.channels)).to(device)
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
    p.add_argument("--run", default=None, metavar="MAP",
                   help="runmap met seed<n>/checkpoint.txt; zonder dit alleen "
                        "vloer en plafond")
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

    rijen = []
    env = bouw(a.n_envs, a.eval_seed)
    rijen.append(("random (vloer)", speel(env, RandomAgent(env, seed=a.eval_seed),
                                          a.episodes)[0]))
    env = bouw(a.n_envs, a.eval_seed)
    rijen.append(("scripted (plafond)", speel(env, ScriptedAgent(env), a.episodes)[0]))

    if a.run:
        run = Path(a.run)
        if not run.is_absolute():
            run = ROOT / run
        for s in a.seeds:
            wijzer = run / f"seed{s}" / "checkpoint.txt"
            if not wijzer.exists():
                print(f"overgeslagen: {wijzer} bestaat niet")
                continue
            env = bouw(a.n_envs, a.eval_seed)
            agent = netwerk_agent(Path(wijzer.read_text(encoding="utf-8").strip()),
                                  env, device)
            rijen.append((f"policy seed {s}", speel(env, agent, a.episodes)[0]))

    kop = [GAT_NAAM[s] for s in range(3)]
    print(f"\nB.014 per gatsoort · {a.n_envs} envs x {a.episodes} episodes\n")
    print(f"{'':>20s} " + " ".join(f"{k:>15s}" for k in kop))
    for naam, scores in rijen:
        print(f"{naam:>20s} " + " ".join(f"{v:>15.3f}" for v in scores))

    print("\nhoog/hoog/nul = overal een belt · hoog/nul/hoog = overal een "
          "inserter\nhoog/hoog/hoog = leest de cel en kiest")


if __name__ == "__main__":
    main()
