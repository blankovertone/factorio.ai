"""Overzicht van getrainde runs, met per run een trace om naar te kijken.

`traces_ladder.py` toont wat een task VRAAGT (de scripted oplossing). Dit
toont wat een run ervan GEMAAKT heeft: het resultaat naast de vloer, de
vlaggen waarmee hij draaide, en een geslaagde én een mislukte episode van het
getrainde checkpoint.

Elke run wordt exact gereconstrueerd uit zijn eigen administratie -- de
maskervlaggen uit `config.json`, de netwerkvorm uit `ppo_config` in het
checkpoint. Niets wordt met de hand meegegeven, want een trace die met andere
vlaggen speelt dan de training gebruikte laat gedrag zien dat de policy nooit
gehad heeft (F38).

    python scripts/runs_index.py
    python scripts/runs_index.py --filter 2026-08-09

Open daarna `experiments/traces/runs.html`.
"""

import argparse
import csv
import html
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np

from factosim.sim import Config
from factosim.tasks import ORE_PATCH, TASKS
from factosim.trace import episode_trace
from factosim.viewer import to_html

ROOT = Path(__file__).resolve().parents[1]
VLAGGEN = ("dyn_masker", "frontier", "instroom")
BONUSSEN = ("klaar_bonus", "transport_bonus", "nabij_bonus", "dode_belt_straf")


class NetAgent:
    """Een checkpoint achter dezelfde `act(obs)` als de andere agents.

    Haalt het masker bij ELKE zet opnieuw op: met een dynamisch masker
    verandert het per beurt, en één keer ophalen bij aanmaak was precies de
    fout die F38 opleverde -- een trace die 0 erts toonde terwijl de training
    1,0 rapporteerde.
    """

    def __init__(self, env, pad, ppo_config, greedy=True):
        import torch
        from factosim.train.ppo import ActorCritic, apply_mask

        self.torch, self.greedy, self._mask = torch, greedy, apply_mask
        self.env = env
        self.dyn = getattr(env, "dyn_masker", False)
        from factosim.train.migrate import migreer_naar_nu

        ckpt = torch.load(pad, map_location="cpu", weights_only=False)
        # Runs van vóór het doelkanaal hebben 20 invoerkanalen, het netwerk 21.
        # Het nieuwe kanaal komt op gewicht nul binnen, dus de policy gedraagt
        # zich exact zoals tijdens zijn eigen training.
        model, _ = migreer_naar_nu(ckpt["model"])
        self.net = ActorCritic(
            env.n_channels, env.n_actions, env.cfg.height, env.cfg.width,
            tuple(ppo_config.get("channels", (32, 64))),
            conv_head=bool(ppo_config.get("conv_head", False)),
            head_dilations=tuple(ppo_config.get("head_dilations", ())))
        self.net.load_state_dict(model)
        self.net.eval()

    def act(self, obs):
        torch = self.torch
        m = torch.as_tensor(np.ascontiguousarray(self.env.geldige_acties())) \
            if self.dyn else torch.as_tensor(self.env.action_mask())
        with torch.no_grad():
            logits, _ = self.net(torch.as_tensor(obs))
        logits = self._mask(logits, m)
        if self.greedy:
            return logits.argmax(-1).numpy()
        return torch.distributions.Categorical(logits=logits).sample().numpy()

    def reset(self):
        pass


def bouw_env(cfg_json, n_envs, seed):
    p = cfg_json["env_params"]
    grid = cfg_json.get("grid", 12)
    y, x, h, w = ORE_PATCH
    patch = (min(y, grid - h), min(x, grid - w), h, w)
    return TASKS[cfg_json["task"]](
        Config(n_envs=n_envs, height=grid, width=grid, ore_patch=patch,
               seed=seed),
        **{k: p.get(k, False) for k in VLAGGEN},
        **{k: p.get(k, 0.0) for k in BONUSSEN})


def kies_en_trace(runmap, cfg_json, ckpt, ppo_config, out, seed=4242):
    """Speel 256 werelden, kies er een geslaagde en een mislukte uit.

    De env wordt daarna OPNIEUW gebouwd met dezelfde seed: `episode_trace`
    speelt een tweede episode, en bij een task die per reset nieuwe werelden
    trekt is wereld `n` daarin een andere wereld (F40).
    """
    env = bouw_env(cfg_json, 256, seed)
    obs = env.reset()
    agent = NetAgent(env, ckpt, ppo_config)
    for _ in range(env.build_steps):
        obs, _, _, info = env.step(np.asarray(agent.act(obs)))
    scoorde = info["produced"] > 0

    links = []
    for label, kandidaten in (("gelukt", np.nonzero(scoorde)[0]),
                              ("mislukt", np.nonzero(~scoorde)[0])):
        if not len(kandidaten):
            continue
        wereld = int(kandidaten[len(kandidaten) // 2])
        vers = bouw_env(cfg_json, 256, seed)
        tr = episode_trace(vers, NetAgent(vers, ckpt, ppo_config), n=wereld,
                           task=cfg_json["task"], agent_naam=runmap.name)
        stam = f"run-{runmap.name}-{label}"
        (out / f"{stam}.html").write_text(to_html(tr), encoding="utf-8")
        erts = tr["stappen"][-1]["geproduceerd"]
        links.append(f'<a href="{stam}.html">{label} ({erts})</a>')
    return links, float(scoorde.mean())


_VLOER_CACHE = {}


def meet_vloer(cfg_json, episodes=6, n_envs=512):
    """Random baseline in DEZELFDE env als de run, hier en nu gemeten.

    Niet de waarde uit `config.json`: runs van vóór 2026-08-09 middag maten
    hun vloer zonder de maskervlaggen door te geven (F40), en dan lijkt de
    winst ruim twee keer zo groot als hij is -- C.002-koud staat er met 0,034
    in waar 0,075 hoort, oftewel 6,1x tegen 2,8x.

    Gecachet per (task, grid, maskerconditie), want dat is alles waar de vloer
    van afhangt.
    """
    p = cfg_json["env_params"]
    sleutel = (cfg_json["task"], cfg_json.get("grid", 12),
               *(bool(p.get(k)) for k in VLAGGEN))
    if sleutel not in _VLOER_CACHE:
        env = bouw_env(cfg_json, n_envs, 99)
        rng = np.random.default_rng(0)
        scores = []
        for _ in range(episodes):
            env.reset()
            for _ in range(env.build_steps):
                _, _, _, info = env.step(env.random_actions(rng))
            scores.append(float((info["produced"] > 0).mean()))
        _VLOER_CACHE[sleutel] = float(np.mean(scores))
    return _VLOER_CACHE[sleutel]


def lees_run(map_):
    cfg = map_ / "config.json"
    if not cfg.exists():
        return None
    c = json.load(open(cfg, encoding="utf-8"))
    if c.get("frac_nonzero_mean") is None:
        return None                       # afgebroken run
    wijzer = map_ / "seed0" / "checkpoint.txt"
    ckpt = Path(wijzer.read_text(encoding="utf-8").strip()) if wijzer.exists() else None
    m = map_ / "seed0" / "metrics.csv"
    rijen = list(csv.DictReader(open(m))) if m.exists() else []
    laatste = rijen[-1] if rijen else {}
    # Helling over het laatste kwart: staat daar nog stijging op, dan is de
    # run een TUSSENSTAND en geen eindpunt. Dat onderscheid negeren was de
    # fout van 2026-08-09 -- elf conclusies uit runs die nog groeiden (F45).
    helling = float("nan")
    if len(rijen) > 8:
        st = np.array([float(x["global_step"]) for x in rijen])
        fn = np.array([float(x["frac_nonzero"]) for x in rijen])
        k = st > st.max() * 0.75
        if k.sum() > 2:
            helling = float(np.polyfit(st[k], fn[k], 1)[0] * 1e6)
    return {"map": map_, "cfg": c, "ckpt": ckpt if ckpt and ckpt.exists() else None,
            "metrics": laatste, "helling": helling,
            "ppo": (c.get("runs") or [{}])[0].get("config", {})}


PAGINA = """<!doctype html>
<meta charset="utf-8"><title>factosim — getrainde runs</title>
<style>
 body{{font:15px/1.5 system-ui,sans-serif;margin:2rem auto;max-width:74rem;
      padding:0 1rem;color:#1a1a1a;background:#fff}}
 h1{{font-size:1.4rem;margin-bottom:.2rem}}
 p.sub{{color:#666;margin-top:0}}
 table{{border-collapse:collapse;width:100%;font-size:14px}}
 th,td{{padding:.4rem .5rem;border-bottom:1px solid #e5e5e5;text-align:left;
       vertical-align:top;white-space:nowrap}}
 th{{font-weight:600;font-size:.8rem;color:#555;text-transform:uppercase;
     letter-spacing:.03em}}
 td.naam{{font-weight:600}}
 td.num{{font-variant-numeric:tabular-nums;text-align:right}}
 a{{color:#0b5cad;text-decoration:none;margin-right:.4rem}}
 a:hover{{text-decoration:underline}}
 .aan{{color:#137333;font-weight:600}} .uit{{color:#bbb}}
 .best{{background:#e6f4ea}}
 td.groeit{{color:#b06000;font-weight:600}}
 @media(prefers-color-scheme:dark){{
   body{{background:#161616;color:#e8e8e8}} th{{color:#aaa}}
   th,td{{border-color:#333}} a{{color:#6cb6ff}} .uit{{color:#555}}
   .aan{{color:#81c995}} .best{{background:#1e3a24}}
   td.groeit{{color:#f5b955}}}}
</style>
<h1>factosim — getrainde runs</h1>
<p class=sub>Wat elke run ervan gemaakt heeft. <b>×vloer</b> is de eerlijke
maat: de maskers tillen de random vloer mee omhoog, dus de absolute score
alleen zegt niets. Klik een trace voor de bouwstappen, of de curve voor het
verloop. Groen = beste ×vloer. Een <b>↑</b> bij de helling betekent dat de run aan het eind nog steeg — dan is de score een tussenstand en geen eindpunt (F45). Een <b>*</b> bij de vloer betekent dat de run
zelf een andere waarde noteerde -- die maten hun baseline zonder masker (F40);
hier staat de opnieuw gemeten waarde.</p>
<table>
<tr><th>run<th>task<th>masker<th>bonus<th>head<th class=num>steps<th class=num>score
<th class=num>vloer<th class=num>×vloer<th class=num>entropie
<th class=num>klaar<th class=num>helling<th>bekijk</tr>
{rijen}
</table>
<p class=sub>Wat elke task <i>vraagt</i> staat in <a href="index.html">de ladders</a>. Gemaakt met <code>python scripts/runs_index.py</code>.</p>
"""


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--filter", default="", help="alleen runs met dit in de naam")
    p.add_argument("--out", default="experiments/traces")
    p.add_argument("--geen-traces", action="store_true",
                   help="alleen de tabel verversen, geen episodes spelen")
    a = p.parse_args()

    out = ROOT / a.out
    out.mkdir(parents=True, exist_ok=True)
    mappen = sorted(d for d in (ROOT / "experiments/runs").iterdir()
                    if d.is_dir() and a.filter in d.name)

    runs = [r for r in (lees_run(d) for d in mappen) if r]
    if not runs:
        raise SystemExit(f"geen voltooide runs gevonden (filter {a.filter!r})")

    print("vloer opnieuw meten per maskerconditie...")
    factoren = []
    for r in runs:
        v = meet_vloer(r["cfg"])
        r["vloer"] = v
        uit_config = r["cfg"]["baselines"]["random"]["frac_nonzero"]
        r["vloer_scheef"] = abs(v - uit_config) > 0.02
        # Vloer exact nul (C.001) -- dan bestaat er geen factor. Dat is
        # geen ontbrekende meting maar een eigenschap van die task, en
        # "nan" in de tabel leest als een fout.
        factoren.append(r["cfg"]["frac_nonzero_mean"] / v if v else None)
    beste = max((f for f in factoren if f is not None), default=None)

    rijen = []
    for r, factor in zip(runs, factoren):
        c, p_ = r["cfg"], r["cfg"]["env_params"]
        naam = r["map"].name

        links = []
        if r["ckpt"] and not a.geen_traces:
            try:
                links, _ = kies_en_trace(r["map"], c, r["ckpt"], r["ppo"], out)
            except Exception as e:                       # noqa: BLE001
                print(f"  {naam}: trace mislukt ({type(e).__name__}: {e})")
        if (r["map"] / "curves.png").exists():
            links.append(f'<a href="../runs/{naam}/curves.png">curve</a>')

        # Met een vinkje/streepje in plaats van alleen kleur: de tabel moet
        # ook leesbaar zijn als je geen kleurverschil ziet.
        masker = " ".join(
            f'<span class={"aan" if p_.get(k) else "uit"}>'
            f'{"+" if p_.get(k) else "-"}{k[:3]}</span>'
            for k in VLAGGEN)
        bonus = " ".join(f"{k.split('_')[0]} {p_[k]:g}"
                         for k in BONUSSEN if p_.get(k)) or "—"
        head = ("conv" + (f" dil{''.join(str(d) for d in r['ppo']['head_dilations'])}"
                          if r["ppo"].get("head_dilations") else "")
                if r["ppo"].get("conv_head") else "linear")
        m = r["metrics"]
        # Nog stijgend = nog niet uitgeleerd; die score is een tussenstand.
        h = r["helling"]
        groeit = h == h and h > 0.02
        hel = ("—" if h != h else f'{h:+.3f}{" ↑" if groeit else ""}')
        klasse = (" class=best" if beste and factor is not None
                  and abs(factor - beste) < 1e-9 else "")
        f_tekst = f"{factor:.2f}×" if factor is not None else "vloer 0"
        rijen.append(
            f'<tr{klasse}><td class=naam>{html.escape(naam[11:])}<td>{c["task"]}'
            f'<td>{masker}<td>{html.escape(bonus)}<td>{head}'
            f'<td class=num>{c["total_steps"]/1e6:g}M'
            f'<td class=num>{c["frac_nonzero_mean"]:.4f}'
            f'<td class=num>{r["vloer"]:.4f}{"*" if r["vloer_scheef"] else ""}'
            f'<td class=num>{f_tekst}'
            f'<td class=num>{float(m.get("entropy", "nan")):.2f}'
            f'<td class=num>{float(m.get("klaar_rate", "nan")):.2f}'
            f'<td class=num{" class=groeit" if groeit else ""}>{hel}'
            f'<td>{"".join(links)}</tr>')
        print(f"{naam[11:]:<28s} {f_tekst:>8s}  {len(links)} link(s)")

    (out / "runs.html").write_text(PAGINA.format(rijen="\n".join(rijen)),
                                   encoding="utf-8")
    print(f"\ngeschreven: {out / 'runs.html'}   <- open dit")


if __name__ == "__main__":
    main()
