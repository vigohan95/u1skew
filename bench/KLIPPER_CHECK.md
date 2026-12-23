# u1skew vs Klipper's skew_correction.py (`bench/klipper_check.py`)

Klipper's file is GPLv3 and is not copied into this repo. The run below used
`klippy/extras/skew_correction.py` at Klipper commit 53acdfd (last commit to
touch the file), sha256 `ad4c1878…5248`. The checker imports that file and calls
`calc_skew_factor`, `PrinterSkew.calc_skew` and `PrinterSkew.calc_unskew`
themselves, so Klipper's side is Klipper's code, not a retyped formula.

Readings for the angled cases are what a 100 mm square printed at that skew
would measure, rounded to 0.01 mm like a caliper. The -0.22° row is the
worst angle 1Rolf reported on a U1 in forum topic 40556 (#18), turned into
readings; the 0.286° row is the example on the calc page.

What came out:

- Factor from AC/BD/AD: identical to the last bit on all six cases, 0.0 difference.
- 19,600 points over the 270 × 270 × 270 mm volume, five factor sets with XZ
  and YZ non-zero too, through both transforms and back through Klipper's
  `calc_unskew`: largest difference 5.7e-14 mm.
- Two real U1 files (the trial square and the two-head arc-fitting file),
  at xy = 0.005, -0.0038 and 0.0349 (2°): every move end point u1skew wrote
  against Klipper's `calc_skew` of the original end point, and every vertex
  of every flattened arc pulled back through `calc_unskew` and measured
  against the original arc. At the default 3 decimals the largest difference
  is 0.0005 mm on end points and 0.0007 mm on arc vertices, which is the
  rounding of the output numbers; written at 6 decimals the same check gives
  5e-7 mm and 7e-7 mm.

One thing that is not a u1skew difference: Klipper's `CALC_MEASURED_SKEW`
and `GET_CURRENT_SKEW` print `degrees(factor)`, treating the tan as an angle
in radians. `u1skew calc` prints `atan(factor)`. Under 0.5° the two agree to
0.0001°; at 5° Klipper prints 5.0137° where the angle is 5.0009°. The factor,
which is what both tools apply, is the same.

Full output of the run:

```
Klipper skew_correction.py sha256 ad4c1878171ca4892c54b797db42f5086be7d6d46a95108b5bfd685489085248

Part 1: readings -> factor
| case | AC | BD | AD | u1skew factor | Klipper factor | |diff| | u1skew deg (atan) | Klipper prints deg |
|---|---|---|---|---|---|---|---|---|
| square | 141.42 | 141.42 | 100.00 | 0.000000000 | 0.000000000 | 0.0e+00 | 0.0000 | 0.0000 |
| calc page example (0.286 deg) | 141.18 | 140.48 | 99.58 | 0.004970563 | 0.004970563 | 0.0e+00 | 0.2848 | 0.2848 |
| -0.22 deg (1Rolf, 40556 #18) | 141.15 | 141.69 | 100.00 | -0.003818427 | -0.003818427 | 0.0e+00 | -0.2188 | -0.2188 |
| 0.5 deg | 142.04 | 140.80 | 100.00 | 0.008768377 | 0.008768377 | 0.0e+00 | 0.5024 | 0.5024 |
| 2 deg | 143.87 | 138.93 | 100.00 | 0.034947014 | 0.034947014 | 0.0e+00 | 2.0015 | 2.0023 |
| 5 deg | 147.46 | 135.12 | 100.00 | 0.087504970 | 0.087504970 | 0.0e+00 | 5.0009 | 5.0137 |
max factor diff 0.0e+00

Part 2: 19600 points over 270x270x270, five factor sets, skew and unskew: max diff 5.7e-14 mm

Part 3: real U1 files
{'file': 'skew_square_100_u1.gcode', 'xy': 0.005, 'digits': 3, 'end_points': 13253, 'end_point_max_diff_mm': 0.0005, 'arcs': 9, 'chord_vertices': 315, 'chord_vertex_max_off_arc_mm': 0.00066}
{'file': 'arcfit.gcode', 'xy': 0.005, 'digits': 3, 'end_points': 14351, 'end_point_max_diff_mm': 0.0005, 'arcs': 610, 'chord_vertices': 7542, 'chord_vertex_max_off_arc_mm': 0.0007}
{'file': 'skew_square_100_u1.gcode', 'xy': -0.0038, 'digits': 3, 'end_points': 13253, 'end_point_max_diff_mm': 0.0005, 'arcs': 9, 'chord_vertices': 315, 'chord_vertex_max_off_arc_mm': 0.00067}
{'file': 'arcfit.gcode', 'xy': -0.0038, 'digits': 3, 'end_points': 14351, 'end_point_max_diff_mm': 0.0005, 'arcs': 610, 'chord_vertices': 7540, 'chord_vertex_max_off_arc_mm': 0.00069}
{'file': 'skew_square_100_u1.gcode', 'xy': 0.0349, 'digits': 3, 'end_points': 13253, 'end_point_max_diff_mm': 0.0005, 'arcs': 9, 'chord_vertices': 324, 'chord_vertex_max_off_arc_mm': 0.00063}
{'file': 'arcfit.gcode', 'xy': 0.0349, 'digits': 3, 'end_points': 14351, 'end_point_max_diff_mm': 0.0005, 'arcs': 610, 'chord_vertices': 7667, 'chord_vertex_max_off_arc_mm': 0.00071}
{'file': 'skew_square_100_u1.gcode', 'xy': 0.005, 'digits': 6, 'end_points': 13253, 'end_point_max_diff_mm': 2.8e-14, 'arcs': 9, 'chord_vertices': 315, 'chord_vertex_max_off_arc_mm': 6.8e-07}
{'file': 'arcfit.gcode', 'xy': 0.005, 'digits': 6, 'end_points': 14351, 'end_point_max_diff_mm': 2.8e-14, 'arcs': 610, 'chord_vertices': 7542, 'chord_vertex_max_off_arc_mm': 6.9e-07}
{'file': 'skew_square_100_u1.gcode', 'xy': -0.0038, 'digits': 6, 'end_points': 13253, 'end_point_max_diff_mm': 4e-07, 'arcs': 9, 'chord_vertices': 315, 'chord_vertex_max_off_arc_mm': 6.9e-07}
{'file': 'arcfit.gcode', 'xy': -0.0038, 'digits': 6, 'end_points': 14351, 'end_point_max_diff_mm': 4e-07, 'arcs': 610, 'chord_vertices': 7540, 'chord_vertex_max_off_arc_mm': 6.9e-07}
{'file': 'skew_square_100_u1.gcode', 'xy': 0.0349, 'digits': 6, 'end_points': 13253, 'end_point_max_diff_mm': 5e-07, 'arcs': 9, 'chord_vertices': 324, 'chord_vertex_max_off_arc_mm': 6.6e-07}
{'file': 'arcfit.gcode', 'xy': 0.0349, 'digits': 6, 'end_points': 14351, 'end_point_max_diff_mm': 5e-07, 'arcs': 610, 'chord_vertices': 7667, 'chord_vertex_max_off_arc_mm': 7e-07}
```
