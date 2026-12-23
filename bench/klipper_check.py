"""Point-by-point check of u1skew against Klipper's own skew_correction.py.

Klipper is GPLv3 and u1skew is MIT, so the file is not copied in here. Fetch
it yourself and pass the path:

    curl -o /tmp/skew_correction.py https://raw.githubusercontent.com/Klipper3d/klipper/53acdfd0a5421d93a41da0a77a982752af10f8b0/klippy/extras/skew_correction.py
    python bench/klipper_check.py /tmp/skew_correction.py

The file only imports math. The checker loads it and calls its
calc_skew_factor, PrinterSkew.calc_skew and PrinterSkew.calc_unskew directly,
so nothing below re-types Klipper's formulas.

Three parts:
  1. AC/BD/AD readings -> factor and angle, u1skew vs Klipper;
  2. a grid of points over the U1 volume through both transforms, with
     xz and yz non-zero too;
  3. two real U1 files: every move end point u1skew writes vs Klipper's
     calc_skew of the original end point, and every chord vertex of every
     flattened arc pulled back through Klipper's calc_unskew and measured
     against the original arc's radius. Run at the default 3 decimals and
     again at 6, to show what is left is output rounding.
"""

import hashlib
import importlib.util
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from real_check import MOVE, SAFE, replay, words  # noqa: E402
from u1skew.core import Bounds, Skew, correct_text  # noqa: E402
from u1skew.measure import angle_from_factor, skew_factor  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FILES = [os.path.join(HERE, "skew_square_100_u1.gcode"),
         os.path.join(HERE, "twohead", "arcfit.gcode")]


def load_klipper(path):
    spec = importlib.util.spec_from_file_location("klipper_skew_correction", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def klipper_transform(mod, xy, xz=0.0, yz=0.0):
    # PrinterSkew.__init__ wants a live printer; calc_skew/calc_unskew only
    # read the three factors.
    ps = object.__new__(mod.PrinterSkew)
    ps.xy_factor, ps.xz_factor, ps.yz_factor = xy, xz, yz
    return ps


def readings(deg, side=100.0):
    """Caliper readings, to 0.01 mm, of a side x side square printed on an
    XY pair that is 90 + deg degrees (Klipper's AC/BD/AD naming)."""
    s = math.sin(math.radians(deg))
    ac = math.sqrt(2 * side * side * (1 + s))
    bd = math.sqrt(2 * side * side * (1 - s))
    return round(ac, 2), round(bd, 2), round(side, 2)


CASES = [
    ("square", (141.42, 141.42, 100.00)),
    ("calc page example (0.286 deg)", (141.18, 140.48, 99.58)),
    ("-0.22 deg (1Rolf, 40556 #18)", readings(-0.22)),
    ("0.5 deg", readings(0.5)),
    ("2 deg", readings(2.0)),
    ("5 deg", readings(5.0)),
]


def part1(mod):
    rows = []
    for name, (ac, bd, ad) in CASES:
        fu = skew_factor(ac, bd, ad)
        fk = mod.calc_skew_factor(ac, bd, ad)
        rows.append((name, ac, bd, ad, fu, fk, abs(fu - fk),
                     angle_from_factor(fu), math.degrees(fk)))
    return rows


def part2(mod):
    worst = 0.0
    n = 0
    for xy, xz, yz in [(0.005, 0, 0), (-0.0038, 0, 0), (0.0349, 0, 0),
                       (0.01, 0.004, -0.003), (-0.02, -0.006, 0.008)]:
        ours = Skew(xy=xy, xz=xz, yz=yz)
        ks = klipper_transform(mod, xy, xz, yz)
        for x in range(0, 271, 10):
            for y in range(0, 271, 10):
                for z in (0.0, 0.2, 50.0, 135.0, 270.0):
                    a = ours.apply(float(x), float(y), z)
                    b = ks.calc_skew([float(x), float(y), z, 0.0])
                    worst = max(worst, abs(a[0] - b[0]), abs(a[1] - b[1]), abs(a[2] - b[2]))
                    back = ks.calc_unskew([a[0], a[1], a[2], 0.0])
                    worst = max(worst, abs(back[0] - x), abs(back[1] - y))
                    n += 1
    return n, worst


def arcs_in(text):
    """Machine-space (start, centre, r_start, r_end) of every G2/G3 in order."""
    absolute = True
    pos = {"X": None, "Y": None}
    off = {"X": 0.0, "Y": 0.0}
    out = []
    for raw in text.splitlines():
        body = raw.split(";")[0].strip()
        if not body:
            continue
        head = body.split()[0].upper()
        w = words(body)
        if head == "G90":
            absolute = True
        elif head == "G91":
            absolute = False
        elif head == "G28":
            pos = {"X": None, "Y": None}
            off = {"X": 0.0, "Y": 0.0}
        elif head == "G92":
            for a in ("X", "Y"):
                if a in w and pos[a] is not None:
                    off[a] = pos[a] + off[a] - w[a]
                    pos[a] = w[a]
        elif head in ("G0", "G1", "G2", "G3"):
            start = None if None in pos.values() else (pos["X"] + off["X"], pos["Y"] + off["Y"])
            for a in ("X", "Y"):
                if a in w:
                    if absolute:
                        pos[a] = w[a]
                    elif pos[a] is not None:
                        pos[a] += w[a]
            if head in ("G2", "G3"):
                cx, cy = start[0] + w.get("I", 0.0), start[1] + w.get("J", 0.0)
                end = (pos["X"] + off["X"], pos["Y"] + off["Y"])
                out.append((cx, cy, math.hypot(start[0] - cx, start[1] - cy),
                            math.hypot(end[0] - cx, end[1] - cy)))
        elif not SAFE.match(head):
            pos = {"X": None, "Y": None}
    return out


def chord_groups(text):
    """Machine-space vertices of every flattened arc in u1skew output."""
    absolute = True
    pos = {"X": None, "Y": None}
    groups, left = [], 0
    for raw in text.splitlines():
        m = re.match(r"; u1skew: G[23] flattened to (\d+) segments", raw)
        if m:
            left = int(m.group(1))
            groups.append([])
            continue
        body = raw.split(";")[0].strip()
        if not body:
            continue
        head = body.split()[0].upper()
        w = words(body)
        if head == "G90":
            absolute = True
        elif head == "G91":
            absolute = False
        elif MOVE.match(body):
            for a in ("X", "Y"):
                if a in w:
                    pos[a] = w[a] if absolute else pos[a] + w[a]
            if left and ("X" in w or "Y" in w):
                groups[-1].append((pos["X"], pos["Y"]))
                left -= 1
    return groups


def part3(mod, path, xy, digits=3):
    text = open(path, encoding="utf-8", errors="replace").read()
    out, rep = correct_text(text, Skew(xy=xy), bounds=Bounds(), xyz_digits=digits)
    ks = klipper_transform(mod, xy)
    t_in, _ = replay(text, forget_on_macro=True)
    t_out, _ = replay(out, forget_on_macro=True)
    assert len(t_in) == len(t_out), (len(t_in), len(t_out))
    worst, n = 0.0, 0
    for a, b in zip(t_in, t_out):
        if a is None or b is None:
            continue
        k = ks.calc_skew([a[0], a[1], 0.0, 0.0])
        worst = max(worst, abs(k[0] - b[0]), abs(k[1] - b[1]))
        n += 1
    arcs = arcs_in(text)
    groups = chord_groups(out)
    assert len(arcs) == len(groups), (len(arcs), len(groups))
    arc_worst, verts = 0.0, 0
    for (cx, cy, r0, r1), g in zip(arcs, groups):
        lo, hi = min(r0, r1), max(r0, r1)
        for vx, vy in g:
            u = ks.calc_unskew([vx, vy, 0.0, 0.0])
            d = math.hypot(u[0] - cx, u[1] - cy)
            arc_worst = max(arc_worst, lo - d, d - hi, 0.0)
            verts += 1
    return {"file": os.path.basename(path), "xy": xy, "digits": digits, "end_points": n,
            "end_point_max_diff_mm": float(f"{worst:.2g}"), "arcs": len(arcs),
            "chord_vertices": verts, "chord_vertex_max_off_arc_mm": float(f"{arc_worst:.2g}")}


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    src = argv[1]
    sha = hashlib.sha256(open(src, "rb").read()).hexdigest()
    mod = load_klipper(src)
    print(f"Klipper skew_correction.py sha256 {sha}")
    print()
    print("Part 1: readings -> factor")
    print("| case | AC | BD | AD | u1skew factor | Klipper factor | |diff| | u1skew deg (atan) | Klipper prints deg |")
    print("|---|---|---|---|---|---|---|---|---|")
    p1 = part1(mod)
    for name, ac, bd, ad, fu, fk, d, du, dk in p1:
        print(f"| {name} | {ac:.2f} | {bd:.2f} | {ad:.2f} | {fu:.9f} | {fk:.9f} | {d:.1e} | {du:.4f} | {dk:.4f} |")
    print(f"max factor diff {max(r[6] for r in p1):.1e}")
    print()
    n, worst = part2(mod)
    print(f"Part 2: {n} points over 270x270x270, five factor sets, skew and unskew: max diff {worst:.1e} mm")
    print()
    print("Part 3: real U1 files")
    for digits in (3, 6):
        for xy in (0.005, -0.0038, 0.0349):
            for f in FILES:
                print(part3(mod, f, xy, digits))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
