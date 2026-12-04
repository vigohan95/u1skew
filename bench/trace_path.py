"""For files with extruding arcs: un-shear every extrusion end point of the fixed
file's firmware trace (x + f*y) and measure its distance to the original file's
firmware toolpath (extrusion segments on the same Z, same head)."""
import math, sys
from collections import defaultdict

def segs(path):
    out, last = [], {}
    for ln in open(path, encoding="utf-8"):
        p = ln.split()
        if not p or p[0] != "M":
            continue
        x, y, z, e = map(float, p[1:5]); k = p[7]
        prev = last.get(k)
        if prev and e > prev[3] + 1e-6:
            out.append((prev[0], prev[1], x, y, round(z, 3), k))
        last[k] = (x, y, z, e)
        for other in last:
            if other != k:
                pass
    return out

def dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)

orig, fixed, f = segs(sys.argv[1]), segs(sys.argv[2]), float(sys.argv[3])
grid = defaultdict(list)
for s in orig:
    ax, ay, bx, by, z, k = s
    for gx in range(int(min(ax, bx)) // 2, int(max(ax, bx)) // 2 + 1):
        for gy in range(int(min(ay, by)) // 2, int(max(ay, by)) // 2 + 1):
            grid[(z, k, gx, gy)].append(s)
worst, over, n = 0.0, 0, 0
for ax, ay, bx, by, z, k in fixed:
    px, py = bx + f * by, by
    cands = grid.get((z, k, int(px) // 2, int(py) // 2), [])
    d = min((dist(px, py, *c[:4]) for c in cands), default=float("inf"))
    n += 1; worst = max(worst, d); over += d > 0.01
print(f"fixed-file extrusion segments {n}, original segments {len(orig)}; "
      f"un-sheared end point to original firmware path: max {worst:.4f} mm, >0.01 mm: {over}")
