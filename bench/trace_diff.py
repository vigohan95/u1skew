"""Compare u1-dryrun firmware traces of the original and the u1skew-fixed file.

Takes the extrusion moves (E grows) of both traces in order; the fixed file only
splits arcs, and the stock U1 profile has no extruding arcs, so they pair 1:1.
Expected for xy=f: x_fixed = x_orig - f*y_orig, y unchanged.
"""
import sys

def moves(path):
    out, last_e = [], {}
    for ln in open(path, encoding="utf-8"):
        p = ln.split()
        if not p or p[0] != "M":
            continue
        x, y, z, e = map(float, p[1:5])
        ext = p[7]
        if ext in last_e and e > last_e[ext] + 1e-6:
            out.append((x, y, z, e - last_e[ext], ext))
        last_e[ext] = e
    return out

orig, fixed, f = moves(sys.argv[1]), moves(sys.argv[2]), float(sys.argv[3])
print(f"records with E growing: orig {len(orig)}, fixed {len(fixed)}")
if len(orig) != len(fixed):
    sys.exit("counts differ: the files do not pair 1:1 (extruding arcs?); use trace_path.py")
n = min(len(orig), len(fixed))
worst_res = worst_y = worst_z = worst_e = 0.0
max_dx = 0.0
bad = 0
for (x0, y0, z0, e0, k0), (x1, y1, z1, e1, k1) in zip(orig[:n], fixed[:n]):
    dx = x1 - x0
    res = abs(dx - (-f * y0))
    max_dx = max(max_dx, abs(dx))
    worst_res = max(worst_res, res)
    worst_y = max(worst_y, abs(y1 - y0))
    worst_z = max(worst_z, abs(z1 - z0))
    worst_e = max(worst_e, abs(e1 - e0))
    bad += (res > 0.01) or k0 != k1
print(f"max |dx| {max_dx:.4f} mm; max |dx - (-f*y)| {worst_res:.4f} mm; "
      f"max |dy| {worst_y:.4f}; max |dz| {worst_z:.4f}; max |dE| {worst_e:.5f}; "
      f"pairs off by >0.01 mm or other head: {bad}")
