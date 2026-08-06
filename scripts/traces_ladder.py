"""Maak van elke trede een trace om naar te kijken, plus een index.

Dit is stap 3 van de werkverdeling in `docs/CURRICULUM.md`: Koen kijkt naar
de scripted oplossing en zegt of dít de test is die hij bedoelde. Pas daarna
gaat er een training tegenaan.

Per trede meerdere seeds, want bij een variabele opzet ziet één wereld er
niet uit als de volgende -- juist dat verschil is wat je wilt zien.

    python scripts/traces_ladder.py
    python scripts/traces_ladder.py --seeds 0 1 2 3

Open daarna `experiments/traces/index.html`.
"""

import argparse
import html
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np

from factosim.agents import ScriptedAgent
from factosim.sim import BELT, Config
from factosim.tasks import CURRICULUM, ORE_PATCH, TASKS
from factosim.trace import episode_trace
from factosim.viewer import to_html

ROOT = Path(__file__).resolve().parents[1]


def feiten(env):
    """Wat deze trede van de agent vraagt -- afgeleid uit de env zelf, niet
    overgeschreven uit CURRICULUM.md. Zo kan het niet uiteenlopen.

    Vraagt een env met VEEL werelden. De variatie van een trede zit tussen
    werelden, dus met n_envs=1 lijkt elke trede vast en toont deze index
    precies het tegenovergestelde van wat hij moet laten zien.
    """
    assert env.sim.N > 1, "feiten() heeft meerdere werelden nodig"
    env.reset()
    if getattr(env, "doelplan", False):
        n = np.arange(env.sim.N)[:, None]
        staat = env.sim.ent[n, env.doel_y, env.doel_x]
        weg = (staat != env.doel_ent) & env.doel_geldig
        mist = weg.sum(axis=1)
        types = sorted({int(t) for t in env.doel_ent[weg]})
        opzet = (len(np.unique(env.rij_drill)) > 1
                 or len(np.unique(env.rij_kist)) > 1)
    else:
        mist, types, opzet = np.array([1]), [BELT], False

    # Verschillen de startposities überhaupt tussen werelden? Zo ja, en de
    # opzet ligt vast, dan is het de plek van het ontbrekende stuk dat
    # verspringt -- dat is de as waar B.002 op zit, en die zou onzichtbaar
    # blijven als we alleen naar erts en kist keken.
    leeg = env.sim.ent == 0
    verschilt = not (leeg == leeg[0]).all()

    varieert = ("opzet + plek" if opzet and verschilt else
                "opzet" if opzet else
                "plek" if verschilt else "niets")
    naam = {1: "drill", 2: "belt", 3: "inserter", 4: "furnace", 6: "kist"}
    return {
        "zetten": (f"{mist.min()}–{mist.max()}" if mist.min() != mist.max()
                   else str(int(mist.min()))),
        "types": ", ".join(naam.get(t, str(t)) for t in types),
        "beurten": env.build_steps,
        "opzet": varieert,
    }


INDEX = """<!doctype html>
<meta charset="utf-8"><title>factosim — de basisladder</title>
<style>
 body{{font:15px/1.5 system-ui,sans-serif;margin:2rem auto;max-width:56rem;
      padding:0 1rem;color:#1a1a1a;background:#fff}}
 h1{{font-size:1.4rem;margin-bottom:.2rem}}
 p.sub{{color:#666;margin-top:0}}
 table{{border-collapse:collapse;width:100%}}
 th,td{{padding:.45rem .6rem;border-bottom:1px solid #e5e5e5;text-align:left;
       vertical-align:top}}
 th{{font-weight:600;font-size:.85rem;color:#555;text-transform:uppercase;
     letter-spacing:.03em}}
 td.naam{{font-weight:600;font-variant-numeric:tabular-nums}}
 td.num{{font-variant-numeric:tabular-nums;color:#444}}
 a{{color:#0b5cad;text-decoration:none;margin-right:.5rem}}
 a:hover{{text-decoration:underline}}
 .var{{background:#fff3cd;padding:.05rem .35rem;border-radius:3px}}
 @media(prefers-color-scheme:dark){{
   body{{background:#161616;color:#e8e8e8}} th{{color:#aaa}}
   th,td{{border-color:#333}} td.num{{color:#bbb}} a{{color:#6cb6ff}}
   .var{{background:#4a3f13}}}}
</style>
<h1>factosim — de basisladder</h1>
<p class=sub>De scripted oplossing per trede. Klik een seed om de bouwstappen
te doorlopen. Wat elke trede vraagt en waarom staat in
<code>docs/CURRICULUM.md</code>.</p>
<table>
<tr><th>Trede<th>De agent plaatst<th>Zetten<th>Beurten<th>Wat varieert<th>Bekijk</tr>
{rijen}
</table>
"""


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    p.add_argument("--out", default="experiments/traces")
    a = p.parse_args()

    out = ROOT / a.out
    out.mkdir(parents=True, exist_ok=True)
    rijen = []

    for trede in CURRICULUM:
        def bouw(seed, n=1):
            return TASKS[trede](cfg=Config(n_envs=n, height=12, width=12,
                                           ore_patch=ORE_PATCH, seed=seed))

        f = feiten(bouw(a.seeds[0], n=256))
        links = []
        for seed in a.seeds:
            env = bouw(seed)
            tr = episode_trace(env, ScriptedAgent(env), taak=trede,
                               agent_naam="scripted")
            stam = f"{trede}-scripted-seed{seed}"
            (out / f"{stam}.html").write_text(to_html(tr), encoding="utf-8")
            gelukt = tr["stappen"][-1]["geproduceerd"] > 0
            links.append(f'<a href="{stam}.html">seed {seed}'
                         f'{"" if gelukt else " ⚠"}</a>')
            if not gelukt:
                print(f"  LET OP: {trede} seed {seed} produceert niets")

        opzet = (f"<span class=var>{f['opzet']}</span>"
                 if f["opzet"] != "niets" else f["opzet"])
        rijen.append(
            f'<tr><td class=naam>{trede}<td>{html.escape(f["types"])}'
            f'<td class=num>{f["zetten"]}<td class=num>{f["beurten"]}'
            f'<td>{opzet}<td>{"".join(links)}</tr>')
        print(f"{trede}: {f['types']} · {f['zetten']} zetten · {f['opzet']}")

    (out / "index.html").write_text(INDEX.format(rijen="\n".join(rijen)),
                                    encoding="utf-8")
    print(f"\ngeschreven: {out / 'index.html'}   <- open dit")


if __name__ == "__main__":
    main()
