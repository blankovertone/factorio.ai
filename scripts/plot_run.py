"""Trainingscurves van een run plotten.

Draai:
    python scripts/plot_run.py experiments/runs/2026-08-05-t1_gap
    python scripts/plot_run.py <runmap> --out ergens/anders.png

Leest `seed*/metrics.csv` uit een runmap en zet er zes panelen van. De
baselines uit `config.json` komen als stippellijn in het frac_nonzero-paneel
-- zonder vloer en plafond zegt een curve niets (docs/METRICS.md §2).

Elke seed is een eigen lijn. Drie lijnen die hetzelfde doen is een
resultaat; een lijn is een anekdote.
"""

import argparse
import csv
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")               # geen scherm nodig, ook niet over ssh
import matplotlib.pyplot as plt
import numpy as np

# Vaste toewijzing, nooit doorgecycled: seed-index -> kleur. Okabe-Ito,
# gevalideerd op onderscheidbaarheid bij kleurenblindheid.
SEED_COLORS = ["#0072B2", "#D55E00", "#009E73",
               "#E69F00", "#CC79A7", "#56B4E9"]
OVERFLOW_COLOR = "#8a8a8a"          # seed 7 en verder: grijs, niet een nieuwe hue
GRID_COLOR = "#d9d9d9"
BASE_COLOR = "#6b6b6b"

# (kolom, titel, ondertitel, richting). Volgorde = leesvolgorde uit
# docs/METRICS.md §6. De richting staat in het paneel, zodat je zonder het
# document kunt zien of een lijn de goede kant op gaat.
PANELS = [
    ("frac_nonzero", "frac_nonzero", "aandeel werelden dat produceert — het antwoord",
     "↑ naar het plafond"),
    ("mean_reward", "mean_reward", "beloning per episode, incl. bonus en boetes",
     "↑ hoger is beter"),
    ("entropy", "entropy", "onbeslistheid — hoort te zakken, niet in te storten",
     "↓ geleidelijk, niet steil"),
    ("illegal_rate", "illegal_rate", "aandeel beurten met een verboden plaatsing",
     "↓ lager is beter"),
    ("explained_var", "explained_var", "kwaliteit van de criticus — onder 0 is stuk",
     "↑ boven 0, richting 1"),
    ("value_loss", "value_loss", "hoe ver de criticus ernaast zit",
     "↓ lager is beter"),
    ("klaar_rate", "klaar_rate", "aandeel werelden dat zegt klaar te zijn",
     "hoort mee te lopen met frac_nonzero"),
    ("klaar_beurt", "klaar_beurt", "in wélke beurt hij dat zegt",
     "↓ tot de laatste nodige zet, niet eerder"),
]


def read_metrics(path: Path):
    """metrics.csv -> dict van kolomnaam naar float-array."""
    with path.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        return {}
    out = {}
    for key in rows[0]:
        vals = []
        for r in rows:
            try:
                vals.append(float(r[key]))
            except (TypeError, ValueError):
                vals.append(np.nan)
        out[key] = np.array(vals)
    return out


def load_run(run_dir: Path):
    seeds = []
    for d in sorted(run_dir.glob("seed*")):
        m = read_metrics(d / "metrics.csv") if (d / "metrics.csv").exists() else {}
        if m:
            seeds.append((d.name, m))
    cfg = {}
    cfg_path = run_dir / "config.json"
    if cfg_path.exists():
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    return seeds, cfg


def subtitle(run_dir: Path, seeds, cfg):
    bits = [cfg.get("task", run_dir.name), f"{len(seeds)} seed(s)"]
    if cfg.get("n_envs"):
        bits.append(f"{cfg['n_envs']} envs")
    if cfg.get("total_steps"):
        bits.append(f"{cfg['total_steps']:,} env-steps")
    if cfg.get("smoke"):
        bits.append("SMOKE — geen leerclaim")
    h = cfg.get("git_hash", "")
    if h and h != "onbekend":
        bits.append(h[:7] + ("+dirty" if h.endswith("+dirty") else ""))
    return "  ·  ".join(bits)


def learn_threshold(cfg):
    """De lijn waarboven 'het produceert' niet meer aan toeval ligt.

    De random-vloer is een fractie p gemeten over N werelden; de ruis daarop
    is sqrt(p(1-p)/N). Drie keer die ruis erbovenop is de drempel. Is de
    vloer nul (t3, t4), dan is één scorende wereld al meer dan toeval, dus
    geldt 1/N als ondergrens.
    """
    p = ((cfg.get("baselines") or {}).get("random") or {}).get("frac_nonzero")
    n = cfg.get("n_envs")
    if p is None or not n:
        return None
    return max(p + 3.0 * float(np.sqrt(p * (1 - p) / n)), 1.0 / n)


def learn_step(m, thr):
    """Vanaf welke env-step de curve de drempel houdt tot het eind.

    Niet de eerste keer dat hij eroverheen piekt -- dat kan ruis zijn --
    maar het begin van de reeks die niet meer terugvalt. `None` als de run
    onder de drempel eindigt: dan is er niets geleerd.
    """
    fn, gs = m.get("frac_nonzero"), m.get("global_step")
    if fn is None or thr is None or len(fn) == 0 or not (fn[-1] > thr):
        return None
    above = fn > thr
    i = len(above) - 1
    while i > 0 and above[i - 1]:
        i -= 1
    return float(gs[i])


def draw_baselines(ax, cfg, xmax, thr):
    """Vloer, plafond en leerdrempel in het frac_nonzero-paneel."""
    base = cfg.get("baselines") or {}
    for name, label in (("random", "random (vloer)"), ("scripted", "scripted (plafond)")):
        v = (base.get(name) or {}).get("frac_nonzero")
        if v is None:
            continue
        ax.axhline(v, color=BASE_COLOR, lw=1.0, ls="--", zorder=1)
        ax.annotate(f"{label}  {v:.4f}", xy=(xmax, v), xytext=(-4, 3),
                    textcoords="offset points", ha="right", va="bottom",
                    fontsize=7, color=BASE_COLOR)
    if thr is not None:
        ax.axhline(thr, color=BASE_COLOR, lw=1.0, ls=":", zorder=1)
        # Links uitgelijnd: vloer en drempel liggen dicht bij elkaar op een
        # as van 0 tot 1, dus de labels mogen niet aan dezelfde kant staan.
        ax.annotate(f"aantoonbaar boven toeval  {thr:.4f}", xy=(0, thr),
                    xytext=(4, 3), textcoords="offset points",
                    ha="left", va="bottom", fontsize=7, color=BASE_COLOR)


def heeft_data(col, seeds):
    """Bestaat de kolom én staat er iets in?

    Twee gevallen die allebei geen paneel verdienen: een run van vóór de
    klaar-bonus mist de kolom, en een run waarin geen enkele wereld `klaar`
    zegt heeft een `klaar_beurt` die volledig nan is. Een leeg vak in de
    plaat leest als een meting die mislukt is, en dat is iets anders dan
    gedrag dat niet voorkwam.
    """
    for _, m in seeds:
        v = m.get(col)
        if v is not None and len(v) and not np.all(np.isnan(v)):
            return True
    return False


def plot(run_dir: Path, out_path: Path):
    seeds, cfg = load_run(run_dir)
    if not seeds:
        sys.exit(f"geen seed*/metrics.csv gevonden in {run_dir}")

    # Twee vaste rijen, breedte volgt het aantal panelen. Zo houdt een oude
    # run zijn vertrouwde 2x3 en groeit een run mét klaar-kolommen naar 2x4.
    panelen = [p for p in PANELS if heeft_data(p[0], seeds)]
    ncols = int(np.ceil(len(panelen) / 2))
    fig, axes = plt.subplots(2, ncols, figsize=(5 * ncols, 8.5),
                             constrained_layout=True)
    for leeg in axes.flat[len(panelen):]:
        leeg.set_visible(False)

    xmax = max(float(m["global_step"][-1]) for _, m in seeds)
    thr = learn_threshold(cfg)
    learned = [learn_step(m, thr) for _, m in seeds]

    for idx, (ax, (col, title, sub, richting)) in enumerate(zip(axes.flat, panelen)):
        for i, (name, m) in enumerate(seeds):
            if col not in m:
                continue
            color = SEED_COLORS[i] if i < len(SEED_COLORS) else OVERFLOW_COLOR
            ax.plot(m["global_step"], m[col], lw=1.8, color=color,
                    label=name, zorder=3, solid_capstyle="round")
            # Het leermoment in élk paneel: zo zie je wat entropy, criticus
            # en illegal_rate deden op het moment dat het kwartje viel.
            if learned[i] is not None:
                ax.axvline(learned[i], color=color, lw=1.0, ls=":",
                           alpha=0.55, zorder=2)
                if col == "frac_nonzero":   # alleen hier een tekstlabel
                    ax.annotate(f"leermoment {learned[i]/1000:,.0f}k",
                                xy=(learned[i], 0.98),
                                xycoords=("data", "axes fraction"),
                                xytext=(-3, 0), textcoords="offset points",
                                rotation=90, va="top", ha="right",
                                fontsize=7, color=color)

        if col == "frac_nonzero":
            draw_baselines(ax, cfg, xmax, thr)
            ax.set_ylim(-0.05, 1.05)
            if not any(v is not None for v in learned):
                ax.annotate("leerdrempel niet gehaald", xy=(0.5, 0.5),
                            xycoords="axes fraction", ha="center",
                            fontsize=9, color="#4a4a4a")
        if col in ("explained_var", "mean_reward"):
            ax.axhline(0, color=GRID_COLOR, lw=1.0, zorder=1)

        # Titel op twee regels in één tekstobject: constrained_layout rekent
        # dan met de volle hoogte en niets botst.
        ax.set_title(f"{title}\n", fontsize=11, loc="left", pad=14)
        ax.annotate(sub, xy=(0, 1.0), xycoords="axes fraction",
                    xytext=(0, 6), textcoords="offset points",
                    fontsize=8, color="#6b6b6b", annotation_clip=False)
        ax.annotate(richting, xy=(1.0, 1.0), xycoords="axes fraction",
                    xytext=(0, 6), textcoords="offset points", ha="right",
                    fontsize=8, color="#4a4a4a", annotation_clip=False)
        ax.grid(True, color=GRID_COLOR, lw=0.6, zorder=0)
        ax.set_axisbelow(True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color(GRID_COLOR)
        ax.tick_params(labelsize=8, color=GRID_COLOR, labelcolor="#4a4a4a")
        # Alleen waar niets ónder het paneel staat -- dat is de onderste rij,
        # plus een paneel in de bovenste rij boven een leeggelaten vak.
        if idx + ncols >= len(panelen):
            ax.set_xlabel("env-steps", fontsize=8, color="#6b6b6b")

    # Eén legenda, rechtsboven naast de kop -- identiteit mag nooit alleen
    # aan kleur hangen. Buiten de panelen, zodat er niets overlapt.
    handles, labels = axes.flat[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper right", ncols=min(len(labels), 6),
               frameon=False, fontsize=9, bbox_to_anchor=(0.995, 1.0))

    fig.suptitle(subtitle(run_dir, seeds, cfg), fontsize=10,
                 color="#4a4a4a", x=0.005, ha="left")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"geschreven: {out_path}")


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("run_dir", help="map met config.json en seed*/metrics.csv")
    p.add_argument("--out", default=None, help="default: <run_dir>/curves.png")
    a = p.parse_args()

    run_dir = Path(a.run_dir).resolve()
    if not run_dir.is_dir():
        sys.exit(f"bestaat niet: {run_dir}")
    plot(run_dir, Path(a.out) if a.out else run_dir / "curves.png")


if __name__ == "__main__":
    main()
