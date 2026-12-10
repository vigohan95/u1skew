"""Write the skew test square used by bench/closed_loop.py as an ASCII STL.

A hollow square frame: 100 x 100 mm outside, 6 mm walls, 2 mm tall. Big
enough that 0.01 mm caliper readings resolve a 0.1 degree skew, small
enough to slice and print in a few minutes.

--mark fills the inside of corner A (front-left as printed) with a small
block, so the corners can still be told apart once the part is off the bed.
The outer wall, where the diagonals are measured, does not change.

Usage: python bench/square_stl.py out.stl [--size 100] [--wall 6] [--height 2] [--mark 8]
"""

import argparse


def frame(size, wall, height):
    o = [(0, 0), (size, 0), (size, size), (0, size)]
    i = [(wall, wall), (size - wall, wall), (size - wall, size - wall), (wall, size - wall)]
    tris = []

    def quad(a, b, c, d):  # counter-clockwise seen from outside
        tris.append((a, b, c))
        tris.append((a, c, d))

    for k in range(4):
        n = (k + 1) % 4
        ob, on, ib, in_ = o[k], o[n], i[k], i[n]
        quad((*ob, 0), (*on, 0), (*on, height), (*ob, height))      # outer wall
        quad((*in_, 0), (*ib, 0), (*ib, height), (*in_, height))    # inner wall
        quad((*ob, height), (*on, height), (*in_, height), (*ib, height))  # top
        quad((*ib, 0), (*in_, 0), (*on, 0), (*ob, 0))               # bottom
    return tris


def block(x0, y0, x1, y1, height):
    c = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    tris = []
    for k in range(4):
        a, b = c[k], c[(k + 1) % 4]
        tris += [((*a, 0), (*b, 0), (*b, height)), ((*a, 0), (*b, height), (*a, height))]
    tris += [((*c[0], height), (*c[1], height), (*c[2], height)), ((*c[0], height), (*c[2], height), (*c[3], height))]
    tris += [((*c[0], 0), (*c[2], 0), (*c[1], 0)), ((*c[0], 0), (*c[3], 0), (*c[2], 0))]
    return tris


def write(path, tris):
    with open(path, "w", newline="\n") as f:
        f.write("solid skew_square\n")
        for a, b, c in tris:
            f.write("facet normal 0 0 0\n outer loop\n")
            for v in (a, b, c):
                f.write("  vertex %g %g %g\n" % v)
            f.write(" endloop\nendfacet\n")
        f.write("endsolid skew_square\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--size", type=float, default=100)
    ap.add_argument("--wall", type=float, default=6)
    ap.add_argument("--height", type=float, default=2)
    ap.add_argument("--mark", type=float, default=0, help="corner A marker size in mm, 0 = none")
    a = ap.parse_args()
    tris = frame(a.size, a.wall, a.height)
    if a.mark:
        # overlaps the walls by 0.5 mm so the slicer merges it into one part
        tris += block(a.wall - 0.5, a.wall - 0.5, a.wall + a.mark, a.wall + a.mark, a.height)
    write(a.out, tris)
