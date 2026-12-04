"""Measure -> calc -> fix -> print again, on a simulated out-of-square printer.

The real question a U1 owner has is not "does the transform match Klipper's
formula" (the unit tests cover that) but "if I print the square, read my
calipers, type the numbers into `u1skew calc` and slice with the factor it
gives me, does the next square come out square?". A wrong sign anywhere in
that chain (corner labels, formula, transform direction) doubles the skew
instead of removing it, and nothing short of a printer would notice.

So this script stands in for the printer. It replays a sliced G-code file
through a frame that is out of square by a known amount -- commanded (x, y)
lands at (x + k*y, y), which is the error Klipper's [skew_correction]
assumes and undoes -- and reads the outer wall the way you would with
calipers:

  A front-left, C back-right, D back-left, B front-right corner of the outer
  wall (extremes of x+y and x-y), AC and BD the diagonals, AD the left edge,
  each rounded to 0.01 mm.

Then it runs the real CLI: `u1skew calc` on those readings, `u1skew fix`
with the factor it printed, replays the fixed file through the same frame and
measures again. A control run applies the factor with the opposite sign.

The printer model and the G-code replay here share no code with u1skew.

Usage:
  python bench/closed_loop.py FILE.gcode [--skew 0.002,0.005,0.01] [--trials 200]

FILE.gcode should be a skew test square sliced for the U1; bench/square_stl.py
writes the model (RESULTS.md says how it was sliced).
"""

import argparse
import math
import os
import random
import re
import subprocess
import sys
import tempfile

WORD = re.compile(r"([A-Za-z])\s*([-+]?(?:\d+\.?\d*|\.\d+))")


def outer_wall_points(text):
    """Commanded XY end points of every extruding move inside ;TYPE:Outer wall."""
    absolute, rel_e = True, False
    x = y = None
    kind = ""
    pts = []
    for raw in text.splitlines():
        s = raw.strip()
        if s.startswith(";TYPE:"):
            kind = s[6:]
            continue
        body = s.split(";")[0].strip()
        if not body:
            continue
        head = body.split()[0].upper()
        w = {m.group(1).upper(): float(m.group(2)) for m in WORD.finditer(body[len(head):])}
        if head == "G90":
            absolute = True
        elif head == "G91":
            absolute = False
        elif head == "M83":
            rel_e = True
        elif head == "M82":
            rel_e = False
        elif head == "G92" and ("X" in w or "Y" in w):
            sys.exit("G92 on X/Y not supported by this replay")
        elif head in ("G0", "G1", "G2", "G3"):
            if absolute:
                x = w.get("X", x)
                y = w.get("Y", y)
            else:
                x = None if x is None else x + w.get("X", 0.0)
                y = None if y is None else y + w.get("Y", 0.0)
            e = w.get("E", 0.0)
            if head in ("G2", "G3") and e > 0 and kind == "Outer wall":
                sys.exit("extruding arc in the outer wall; slice with arc fitting off")
            if kind == "Outer wall" and e > 0 and rel_e and x is not None and y is not None:
                pts.append((x, y))
    if not rel_e:
        sys.exit("expected relative extrusion (M83), as the stock U1 profile uses")
    return pts


def printed(pts, k):
    return [(x + k * y, y) for x, y in pts]


def calipers(pts, noise=0.0, rng=None):
    a = min(pts, key=lambda p: p[0] + p[1])
    c = max(pts, key=lambda p: p[0] + p[1])
    b = max(pts, key=lambda p: p[0] - p[1])
    d = min(pts, key=lambda p: p[0] - p[1])
    out = []
    for p, q in ((a, c), (b, d), (a, d)):
        v = math.dist(p, q)
        if noise:
            v += rng.uniform(-noise, noise)
        out.append(round(v, 2))
    return out  # AC, BD, AD


def angle_at_a(ac, bd, ad):
    """Corner angle at A minus 90 degrees, from the readings (law of cosines)."""
    ab2 = (ac * ac + bd * bd) / 2 - ad * ad
    cos_a = (ac * ac - ab2 - ad * ad) / (2 * math.sqrt(ab2) * ad)
    return 90 - math.degrees(math.acos(-cos_a))


def cli(*args):
    r = subprocess.run([sys.executable, "-m", "u1skew", *args], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"u1skew {' '.join(args)} failed ({r.returncode}): {r.stderr.strip()}")
    return r.stdout + r.stderr


def calc(ac, bd, ad):
    out = cli("calc", "--ac", str(ac), "--bd", str(bd), "--ad", str(ad))
    m = re.search(r"--xy\s+([-+]?\d*\.?\d+(?:e[-+]?\d+)?)", out)
    if not m:
        sys.exit("could not find the factor in u1skew calc output:\n" + out)
    return float(m.group(1))


def fix(text, factor):
    fd, path = tempfile.mkstemp(suffix=".gcode")
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    try:
        cli("fix", "--xy", repr(factor), path)
        with open(path, encoding="utf-8", newline="") as f:
            return f.read()
    finally:
        os.remove(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("gcode")
    ap.add_argument("--skew", default="0.002,0.005,0.01")
    ap.add_argument("--trials", type=int, default=200)
    ap.add_argument("--noise", type=float, default=0.02, help="caliper error, +/- mm")
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()

    with open(a.gcode, encoding="utf-8", newline="") as f:
        text = f.read()
    base = outer_wall_points(text)
    print(f"{a.gcode}: {len(base)} outer-wall points")
    print()
    print("| printer skew | before: AC-BD | before: angle | calc factor | after: AC-BD | after: angle | sign flipped: AC-BD |")
    print("|---|---|---|---|---|---|---|")
    for k in [float(s) for s in a.skew.split(",")]:
        ac, bd, ad = calipers(printed(base, k))
        f = calc(ac, bd, ad)
        fixed = outer_wall_points(fix(text, f))
        ac2, bd2, ad2 = calipers(printed(fixed, k))
        flip = outer_wall_points(fix(text, -f))
        ac3, bd3, _ = calipers(printed(flip, k))
        print(f"| {k} ({math.degrees(math.atan(k)):.3f} deg) | {ac - bd:+.2f} mm | {angle_at_a(ac, bd, ad):+.3f} deg "
              f"| {f:.6f} | {ac2 - bd2:+.2f} mm | {angle_at_a(ac2, bd2, ad2):+.3f} deg | {ac3 - bd3:+.2f} mm |")

    if a.trials:
        # Caliper error only changes the factor, so the residual of a run is
        # k - f exactly (u1skew is exact to 0.0005 mm, see real_check.py);
        # one real fix per skew above is enough, the trials need only calc
        # (imported here instead of a subprocess per trial, same function).
        from u1skew.measure import skew_factor

        rng = random.Random(a.seed)
        print()
        print(f"Caliper error +/-{a.noise} mm on each reading, then rounded to 0.01 mm; {a.trials} trials per skew:")
        print()
        print("| printer skew | residual angle, median | residual angle, 95th pct | residual AC-BD, 95th pct |")
        print("|---|---|---|---|")
        for k in [float(s) for s in a.skew.split(",")]:
            pts = printed(base, k)
            res = []
            for _ in range(a.trials):
                ac, bd, ad = calipers(pts, a.noise, rng)
                from_measure = skew_factor(ac, bd, ad)
                res.append(k - from_measure)
            res.sort(key=abs)
            p50, p95 = abs(res[len(res) // 2]), abs(res[int(len(res) * 0.95) - 1])
            side = math.dist(min(base, key=lambda p: p[0] + p[1]), min(base, key=lambda p: p[0] - p[1]))
            print(f"| {k} | {math.degrees(math.atan(p50)):.3f} deg | {math.degrees(math.atan(p95)):.3f} deg "
                  f"| {p95 * side * math.sqrt(2):.2f} mm |")


if __name__ == "__main__":
    main()
