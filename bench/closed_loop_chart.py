"""Chart of the closed-loop bench: python -m bench.closed_loop_chart SQUARE.gcode OUT.png"""
import math
import random
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from bench.closed_loop import calc, calipers, fix, outer_wall_points, printed
from u1skew.measure import skew_factor

SKEWS = [0.002, 0.005, 0.01]
TRIALS, NOISE, SEED = 200, 0.02, 1

INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
GREY, BLUE, ORANGE = "#b8b8b8", "#257de0", "#f47230"


def deg(k):
    return math.degrees(math.atan(k))


def main(gcode, out):
    text = open(gcode, encoding="utf-8", newline="").read()
    base = outer_wall_points(text)

    rows = []
    for k in SKEWS:
        ac, bd, ad = calipers(printed(base, k))
        f = calc(ac, bd, ad)
        ac2, bd2, _ = calipers(printed(outer_wall_points(fix(text, f)), k))
        ac3, bd3, _ = calipers(printed(outer_wall_points(fix(text, -f)), k))
        rows.append((ac - bd, ac2 - bd2, ac3 - bd3))

    # same RNG order as bench.closed_loop, so the percentiles match RESULTS.md
    rng = random.Random(SEED)
    trials = []
    for k in SKEWS:
        pts = printed(base, k)
        res = [deg(abs(k - skew_factor(*calipers(pts, NOISE, rng)))) for _ in range(TRIALS)]
        trials.append(sorted(res))

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 15, "text.color": INK,
                         "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2})
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(16, 9), dpi=140,
                                 gridspec_kw={"width_ratios": [1.15, 1], "wspace": 0.28})
    fig.patch.set_facecolor("white")

    labels = [f"{deg(k):.3f}° skew\n(factor {k})" for k in SKEWS]
    w = 0.26
    series = [("Before", GREY, 0), ("After one calc → fix", BLUE, 1), ("Same factor, sign flipped (control)", ORANGE, 2)]
    for name, color, j in series:
        xs = [i + (j - 1) * (w + 0.03) for i in range(len(SKEWS))]
        vals = [r[j] for r in rows]
        a1.bar(xs, vals, w, color=color, label=name, zorder=3)
        if j == 1:  # zero-height bars, keep the blue visible at the baseline
            a1.hlines([0] * len(xs), [x - w / 2 for x in xs], [x + w / 2 for x in xs], color=color, lw=6, zorder=4)
        for x, v in zip(xs, vals):
            a1.text(x, v + 0.04, f"{v:.2f}", ha="center", va="bottom", fontsize=14,
                    color=INK, fontweight="bold" if j == 1 else "normal")
    a1.set_xticks(range(len(SKEWS)), labels)
    a1.set_ylabel("AC − BD, diagonals read to 0.01 mm (mm)")
    a1.set_ylim(0, max(r[2] for r in rows) * 1.18)
    a1.set_title("Diagonal difference on a 100 mm square", loc="left", fontsize=18, pad=14)
    a1.legend(frameon=False, loc="upper left", fontsize=14)

    for i, res in enumerate(trials):
        jitter = random.Random(i)
        xs = [i + jitter.uniform(-0.22, 0.22) for _ in res]
        a2.scatter(xs, res, s=22, color=BLUE, alpha=0.45, linewidths=0, zorder=3)
        p50, p95 = res[len(res) // 2], res[int(len(res) * 0.95) - 1]
        a2.hlines(p50, i - 0.3, i + 0.3, color=INK, lw=2.5, zorder=4)
        a2.hlines(p95, i - 0.3, i + 0.3, color=INK, lw=1.5, ls=(0, (4, 3)), zorder=4)
        a2.text(i + 0.33, p50, f"median {p50:.3f}°", va="center", fontsize=13)
        a2.text(i + 0.33, p95, f"95th pct {p95:.3f}°", va="center", fontsize=13)
    a2.set_xticks(range(len(SKEWS)), labels)
    a2.set_xlim(-0.5, len(SKEWS) - 0.5 + 0.75)
    a2.set_ylim(0, max(max(r) for r in trials) * 1.1)
    a2.set_ylabel("Skew left after one round (degrees)")
    a2.set_title(f"With ±{NOISE} mm caliper error, {TRIALS} runs each", loc="left", fontsize=18, pad=14)

    for ax in (a1, a2):
        ax.grid(axis="y", color=GRID, lw=1, zorder=0)
        ax.tick_params(length=0)
        for s in ("top", "right", "left"):
            ax.spines[s].set_visible(False)
        ax.spines["bottom"].set_color(GREY)

    fig.suptitle("u1skew closed loop: measure, calc, fix, measure again", x=0.06, ha="left",
                 y=0.975, fontsize=24, fontweight="bold")
    fig.text(0.06, 0.905, "Simulated skewed U1 printing a sliced 100 mm square (Snapmaker Orca 2.4.1, stock U1 profile). "
             "A model of a printer, not a print.", fontsize=14.5, color=INK2)
    fig.subplots_adjust(left=0.07, right=0.97, top=0.82, bottom=0.12)
    fig.savefig(out, facecolor="white")

    for k, r, t in zip(SKEWS, rows, trials):
        print(k, " ".join(f"{v:+.2f}" for v in r), f"p50 {t[len(t)//2]:.3f} p95 {t[int(len(t)*0.95)-1]:.3f}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
