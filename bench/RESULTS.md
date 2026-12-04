xy skew factor 0.01 (0.573 deg)

| case | u1skew max error (mm) | u1skew loop gap (mm) | gskewer max error (mm) | gskewer loop gap (mm) |
|---|---|---|---|---|
| square, one axis per line | 0.000 | 0.000 | 1.000 | 1.000 |
| square, X and Y on every line | 0.000 | 0.000 | 0.000 | 0.000 |
| circle as G2 (arc fitting on) | 0.001 | 0.000 | 0.100 | 1.000 |
| G91 relative moves | 0.000 | 0.000 | 1.500 | 1.500 |

## Real U1 G-code (`bench/real_check.py`)

Sliced with Snapmaker Orca 2.4.1 (command line), stock `Snapmaker U1 (0.4 nozzle)` printer, `0.20mm Standard` process, Generic PLA ×2: a 30 mm cylinder on T0 and a 20 mm cube on T1, 4 mm tall, prime tower on. Default profile has arc fitting **off** but spiral Z-hop still writes `G3 Z.. I.. J.. P1` helices. xy = 0.005 (0.286°).

| file | lines | moves | arcs | tool changes | EXCLUDE_OBJECT lines | single-axis moves |
|---|---|---|---|---|---|---|
| stock profile (arc fitting off) | 23,491 | 20,027 | 39 | 24 | 82 | 1,501 |
| arc fitting on | 17,883 | 14,418 | 610 | 24 | 82 | 1,501 |

Every move end point and the position at every non-move line, compared with the skew transform of the original:

| file | tool | points checked | max error | points off by > 0.01 mm | other lines identical | extrusion total |
|---|---|---|---|---|---|---|
| arc fitting off | u1skew | 19,960 | 0.0005 mm | 0 | yes | unchanged |
| arc fitting off | gskewer | 19,960 | 0.087 mm | 88 | – | – |
| arc fitting on | u1skew | 14,351 | 0.0005 mm | 0 | yes | unchanged |
| arc fitting on | gskewer | 14,351 | 0.750 mm | 713 | – | – |

(0.0005 mm is the 3-decimal rounding of the output. gskewer also leaves every arc as a circle; that shape error is not in this table, see the synthetic table above.)

Post-processing hook: the slicer's command line does not run post-processing scripts (they run on export from the GUI), so the call was reproduced the way the slicer makes it — one command string, quoted interpreter path, temp file path with spaces appended: exit 0 and file rewritten; a second run on the same file exits 2 and leaves it alone.

Speed: 715,320 lines in 13.2 s.

## Closed loop: measure, calc, fix, measure again (`bench/closed_loop.py`)

The unit tests prove the transform matches Klipper's formula. They don't prove the whole chain has the right sign: corner labels, `calc`, the direction of `fix`. A sign error there doubles the skew and only a printer would notice. So this bench stands in for the printer.

Model: `bench/square_stl.py` (100 × 100 mm hollow square, 6 mm walls, 2 mm tall), sliced with Snapmaker Orca 2.4.1 command line, stock U1 0.4 printer, 0.20mm Standard, Generic PLA, arc fitting off; 180 outer-wall points. The "printer" lands commanded (x, y) at (x + k·y, y), the error Klipper's `[skew_correction]` undoes. "Calipers" read the outer wall corners (extremes of x+y and x−y), rounded to 0.01 mm. Then the real CLI runs: `u1skew calc` on the readings, `u1skew fix` with the factor it printed, and the fixed file goes through the same printer. The control applies the factor with the sign flipped. The replay shares no code with u1skew.

| printer skew | before: AC−BD | before: corner A − 90° | calc factor | after: AC−BD | after: corner A − 90° | sign flipped: AC−BD |
|---|---|---|---|---|---|---|
| 0.002 (0.115°) | +0.26 mm | −0.106° | 0.001847 | +0.00 mm | +0.000° | +0.52 mm |
| 0.005 (0.286°) | +0.68 mm | −0.277° | 0.004831 | +0.00 mm | +0.000° | +1.35 mm |
| 0.01 (0.573°) | +1.38 mm | −0.562° | 0.009803 | +0.00 mm | +0.000° | +2.76 mm |

One round undershoots the factor by 2–8 % (0.01 mm rounding, and the sliced corners are not perfect points). What's left is 0.015–0.019 mm of X drift over the 100 mm edge, under what calipers resolve, so a second round would read the same numbers. Flipping the sign doubles the error, as it should.

Caliper error ±0.02 mm on each reading before rounding, 200 trials per skew (`--seed 1`):

| printer skew | residual angle, median | residual angle, 95th pct | residual AC−BD, 95th pct |
|---|---|---|---|
| 0.002 | 0.013° | 0.021° | 0.05 mm |
| 0.005 | 0.010° | 0.022° | 0.05 mm |
| 0.01 | 0.011° | 0.023° | 0.06 mm |

So with ordinary calipers one print-measure-fix round gets you to about 0.02°, whatever the starting skew.

This is still a model of a printer, not a printer.
