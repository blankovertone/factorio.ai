"""De twaalf H.001-patronen: de scripted oplossing naast wat de policy bouwt.

Twaalf patronen (vier windrichtingen x drie offsets) en de score per patroon is
in de praktijk binair -- 0 % of 100 %. Het totaal zegt dus welke FRACTIE hij
mist, niet WELKE, en al helemaal niet waaróm. Deze pagina zet ze naast elkaar:

    links   de scripted oplossing -- de referentie, altijd 100 %
    rechts  wat de policy ervan maakt, bij voorkeur een MISLUKTE wereld

De bochtrichting staat erbij, want die lijkt de as die ertoe doet: op
2026-08-09 kon geen van beide policies een bocht naar het NOORDEN maken, terwijl
zuid en west koud allebei lukten. `oost -1` en `west +1` zijn voor ons twee
losse patronen maar voor het netwerk hetzelfde probleem.

    python scripts/h001_naast_elkaar.py --run experiments/runs/<runmap> --seed 1
    python scripts/h001_naast_elkaar.py --run <koud> --vergelijk <warm>

Open daarna `experiments/traces/h001-patronen.html`.
"""

import argparse
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np

from factosim.agents import ScriptedAgent
from factosim.explain import cell_code
from factosim.sim import Config
from factosim.tasks import ORE_PATCH, TASKS

RICHTING = {0: "noord", 1: "oost", 2: "zuid", 3: "west"}
VLAGGEN = ("dyn_masker", "frontier", "instroom")


def bochtrichting(d, off):
    """Waar de keten heen buigt, absoluut. Offset +1 draait met de klok mee."""
    p = (d + 1) % 4
    return "recht" if off == 0 else RICHTING[p if off > 0 else (p + 2) % 4]


def bouw(runmap, n_envs, seed):
    p = {}
    if runmap:
        c = json.load(open(Path(runmap) / "config.json", encoding="utf-8"))
        p = {k: c["env_params"].get(k, False) for k in VLAGGEN}
    return TASKS["H.001"](Config(n_envs=n_envs, height=12, width=12,
                                 ore_patch=ORE_PATCH, seed=seed), **p)


def laad_net(runmap, env, seed):
    import torch
    from factosim.train.migrate import migreer_naar_nu
    from factosim.train.ppo import ActorCritic

    wijzer = Path(runmap) / f"seed{seed}" / "checkpoint.txt"
    pad = Path(wijzer.read_text(encoding="utf-8").strip())
    ck = torch.load(pad, map_location="cpu", weights_only=False)
    cfg = ck.get("ppo_config", {})
    model, _ = migreer_naar_nu(ck["model"])
    net = ActorCritic(env.n_channels, env.n_actions, env.cfg.height,
                      env.cfg.width, tuple(cfg.get("channels", (32, 64))),
                      conv_head=bool(cfg.get("conv_head", False)),
                      head_dilations=tuple(cfg.get("head_dilations", ())))
    net.load_state_dict(model)
    net.eval()
    return net


def speel(env, net=None):
    """Eén episode; geeft de eindtoestand van alle werelden."""
    import torch
    from factosim.train.ppo import apply_mask

    obs = env.reset()
    agent = ScriptedAgent(env) if net is None else None
    for _ in range(env.build_steps):
        if agent is not None:
            a = np.asarray(agent.act(obs))
        else:
            m = (torch.as_tensor(np.ascontiguousarray(env.geldige_acties()))
                 if env.dyn_masker else torch.as_tensor(env.action_mask()))
            with torch.no_grad():
                lg, _ = net(torch.from_numpy(obs))
            a = apply_mask(lg, m).argmax(-1).numpy()
        obs, _, _, info = env.step(a)
    return info


def grid_html(sim, n, doel=None):
    """Het bord als tabel. `doel` markeert de cellen die gevuld hadden moeten
    worden, zodat een gat meteen opvalt in plaats van geteld te moeten worden."""
    wil = set()
    if doel is not None:
        wil = {(int(y), int(x)) for y, x in zip(*doel)}
    rijen = []
    for y in range(sim.H):
        cellen = []
        for x in range(sim.W):
            code = cell_code(sim, n, y, x).strip() or "&middot;"
            klas = "leeg" if code == "&middot;" else "vol"
            if (y, x) in wil:
                klas += " doel"
            cellen.append(f'<td class="{klas}">{code}</td>')
        rijen.append("<tr>" + "".join(cellen) + "</tr>")
    return f'<table class=grid>{"".join(rijen)}</table>'


PAGINA = """<!doctype html>
<meta charset="utf-8"><title>H.001 — de twaalf patronen</title>
<style>
 body{{font:14px/1.5 system-ui,sans-serif;margin:2rem auto;max-width:82rem;
      padding:0 1rem;color:#1a1a1a;background:#fff}}
 h1{{font-size:1.4rem;margin-bottom:.2rem}}
 p.sub{{color:#666;margin-top:0}}
 table.grid{{border-collapse:collapse;font:11px/1 ui-monospace,monospace}}
 table.grid td{{width:1.35rem;height:1.35rem;text-align:center;
                border:1px solid #eee;color:#333}}
 td.leeg{{color:#ddd}}
 td.doel{{background:#fff3cd;font-weight:700}}
 .paar{{display:flex;gap:1.2rem;align-items:flex-start;margin:.4rem 0 1.6rem}}
 .kolom h3{{font-size:.85rem;margin:.2rem 0;font-weight:600}}
 .kop{{border-top:2px solid #333;margin-top:1.6rem;padding-top:.5rem}}
 .ok{{color:#137333;font-weight:600}} .fout{{color:#c5221f;font-weight:600}}
 .noord{{background:#fde7e9;padding:.05rem .4rem;border-radius:3px}}
 @media(prefers-color-scheme:dark){{
   body{{background:#161616;color:#e8e8e8}} table.grid td{{border-color:#333;color:#ccc}}
   td.leeg{{color:#444}} td.doel{{background:#4a3f13}}
   .kop{{border-color:#777}} .ok{{color:#81c995}} .fout{{color:#f28b82}}
   .noord{{background:#5c2b2b}}}}
</style>
<h1>H.001 — de twaalf patronen</h1>
<p class=sub>Links de scripted oplossing (altijd 100 %), rechts wat de policy
bouwt. Geel = cellen die gevuld hadden moeten worden. De <b>bochtrichting</b> is
absoluut: <code>oost −1</code> en <code>west +1</code> buigen allebei naar het
noorden en zijn voor een convolutie hetzelfde probleem, ook al zijn het voor ons
twee patronen.</p>
{blokken}
"""


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--run", required=True, help="runmap met seed<n>/checkpoint.txt")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--n-envs", type=int, default=1024)
    p.add_argument("--wereld-seed", type=int, default=42)
    p.add_argument("--out", default="experiments/traces/h001-patronen.html")
    a = p.parse_args()

    # scripted en policy op DEZELFDE werelden: anders vergelijk je twee
    # verschillende opgaven en lijkt elk verschil een fout van de policy
    env_s = bouw(a.run, a.n_envs, a.wereld_seed)
    info_s = speel(env_s)
    env_p = bouw(a.run, a.n_envs, a.wereld_seed)
    net = laad_net(a.run, env_p, a.seed)
    info_p = speel(env_p, net)

    d, off = env_s.richting, env_s.offset
    sc_s, sc_p = info_s["produced"] > 0, info_p["produced"] > 0
    assert sc_s.all(), "scripted haalt niet elk patroon -- de task is stuk"

    blokken = []
    for dd in range(4):
        for oo in (-1, 0, 1):
            k = np.nonzero((d == dd) & (off == oo))[0]
            if not len(k):
                continue
            # bij voorkeur een wereld die de policy MIST -- daar zie je wat
            mis = k[~sc_p[k]]
            n = int(mis[0]) if len(mis) else int(k[0])
            b = bochtrichting(dd, oo)
            doel = (env_s.doel_y[n], env_s.doel_x[n])
            score = sc_p[k].mean()
            klas = "ok" if score > .5 else "fout"
            merk = f' <span class=noord>buigt naar {b}</span>' if b == "noord" \
                else f" buigt naar {b}" if b != "recht" else " rechtdoor"
            blokken.append(
                f'<div class=kop><b>{RICHTING[dd]}, offset {oo:+d}</b>{merk}'
                f' &middot; policy scoort <span class={klas}>{score:.0%}</span>'
                f' over {len(k)} werelden'
                f'{" &middot; getoond: een MISLUKTE wereld" if len(mis) else ""}'
                f'</div>'
                f'<div class=paar>'
                f'<div class=kolom><h3>scripted &mdash; {info_s["produced"][n]} erts</h3>'
                f'{grid_html(env_s.sim, n, doel)}</div>'
                f'<div class=kolom><h3>policy &mdash; {info_p["produced"][n]} erts</h3>'
                f'{grid_html(env_p.sim, n, doel)}</div>'
                f'</div>')
            print(f"{RICHTING[dd]:>6s} {oo:+d}  buigt naar {b:>6s}  "
                  f"policy {score:>6.1%}")

    uit = ROOT / a.out
    uit.parent.mkdir(parents=True, exist_ok=True)
    uit.write_text(PAGINA.format(blokken="\n".join(blokken)), encoding="utf-8")
    print(f"\ngeschreven: {uit}   <- open dit")


if __name__ == "__main__":
    main()
