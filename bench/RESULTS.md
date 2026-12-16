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
| arc fitting on | u1skew | 14,351 | 0.0005 mm | 0 | yes | unchanged (0.3.1; see below) |
| arc fitting on | gskewer | 14,351 | 0.750 mm | 713 | – | – |

Up to 0.3.0 the arc-fitting-on row was wrong about extrusion. u1skew and this check both assumed G90 resets E to absolute; Klipper keeps G90/G91 and M82/M83 as separate flags, and the U1 start G-code sends M83 then G90. Flattened extruding arcs therefore got cumulative E values: 1,721.95 mm in, 9,040.35 mm out. The firmware run below caught it; 0.3.1 fixes the parser and this check, and adds a regression test.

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

"after: AC−BD +0.00 mm" means the two diagonals read the same once each is rounded to 0.01 mm. It does not mean the square is exact: the model still has 0.0153 / 0.0169 / 0.0197 mm of X drift over the 100 mm edge, and whether real calipers can see that is not something this model can say.

One round undershoots the factor by 7.65 % / 3.39 % / 1.97 %. Most of it is a fixed offset from the slice, not from the skew: with k = 0 the corner picked as C is the end of the first-layer seam, 0.040 mm short of the corner, so the unrounded diagonals already differ by −0.0283 mm and `calc` would return −0.000201. Every skewed case is short by that same 0.000201 before rounding. The slice used `elefant_foot_compensation = 0`; other settings move the corners differently.

Flipping the sign doubles the error, as it should. That catches one sign error in the chain; two that cancel would not show here.

Caliper error: each of the three lengths gets its own uniform ±0.02 mm error, then is rounded to 0.01 mm; 200 trials per skew (`--seed 1`). The residual angle is atan(|k − f|); the AC−BD column is |k − f| × edge × √2.

| printer skew | residual angle, median | residual angle, 95th pct | residual AC−BD, 95th pct |
|---|---|---|---|
| 0.002 | 0.013° | 0.021° | 0.05 mm |
| 0.005 | 0.010° | 0.022° | 0.05 mm |
| 0.01 | 0.011° | 0.023° | 0.06 mm |

Share of trials at or under 0.020°: 86 % / 89.5 % / 89.5 %. Run from the repo root with `python -m bench.closed_loop <file.gcode>`.

![closed loop](closed_loop.png)

Chart: `python -m bench.closed_loop_chart <file.gcode> bench/closed_loop.png` (same seed, same numbers as the tables).

### The same loop on the trial square

`trial/skew_square_100.stl` is the one people are asked to print, so it gets its own run. Slice: `bench/skew_square_100_u1.gcode`, Snapmaker Orca 2.4.1 command line, stock U1 0.4, 0.20mm Standard, Generic PLA, arc fitting off, 10m56s; 119 outer-wall points. Unlike the slice above it keeps the profile's `elefant_foot_compensation = 0.15`.

`python -m bench.closed_loop bench/skew_square_100_u1.gcode`:

| printer skew | before: AC−BD | before: corner A − 90° | calc factor | after: AC−BD | after: corner A − 90° | sign flipped: AC−BD |
|---|---|---|---|---|---|---|
| 0.002 (0.115°) | +0.28 mm | −0.114° | 0.001988 | +0.00 mm | +0.000° | +0.56 mm |
| 0.005 (0.286°) | +0.70 mm | −0.285° | 0.004971 | +0.01 mm | −0.004° | +1.40 mm |
| 0.01 (0.573°) | +1.40 mm | −0.570° | 0.009941 | +0.01 mm | −0.004° | +2.81 mm |

The slice still has a seam (the outer wall stops 0.06 mm short of where it started), but with k = 0 the corners this replay picks give equal diagonals to 0.0001 mm, and on unrounded readings `calc` returns k at all three skews. The 0.59 % undershoot in the table comes from rounding the readings to 0.01 mm. After the fix the unrounded diagonals differ by 0.0055 / 0.0082 mm; AC and BD are each rounded before subtracting, which is where the +0.01 mm comes from. X drift left over the 100 mm edge, estimated from (k − f) × 100 mm: 0.0012 / 0.0029 / 0.0059 mm.

With ±0.02 mm caliper error (200 trials, `--seed 1`) the 95th percentile residual is 0.013° / 0.011° / 0.012°, 0.03 mm on the diagonals. The two slices use different first-layer compensation, so this table and the plain-square one are not a controlled comparison.

This is still a model of a printer, not a printer.

## Through the U1 firmware (`bench/trace_diff.py`, `bench/trace_path.py`)

The two real U1 files above, original and after `u1skew fix --xy 0.005` (0.3.1), run through [U1 Dry Run](https://github.com/DesignMaster-Solutions/u1-dryrun) (e84f74d): Snapmaker's own u1-klipper at 7ac453b (firmware 2.1.0) in Klipper batch mode with the stock `printer.cfg`. The runner keeps the state commands before the first layer (M83, G90, G92 …) but replaces the start sequence: wiping, probing and the start purge are skipped, and each report lists the hardware commands it could not exercise. So this checks what the firmware's motion code does with the moves of this file, not the whole start sequence and not how the print looks. The fixed files are byte-identical with and without the 0.3.1 tool-change / gcode-state guard below.

| file | firmware verdict | moves | tool changes | motion time | extruder / extruder1 filament |
|---|---|---|---|---|---|
| arc fitting off, original | clean, exit 0 | 20,563 | 20 | 702.4 s | 963 / 744 mm |
| arc fitting off, fixed | clean, exit 0 | 21,651 | 20 | 702.3 s | 963 / 744 mm |
| arc fitting on, original | clean, exit 0 | 22,983 | 20 | 702.3 s | 963 / 744 mm |
| arc fitting on, fixed | clean, exit 0 | 21,648 | 20 | 702.7 s | 963 / 744 mm |
| arc fitting on, fixed by 0.3.0 | clean, exit 0 | 21,648 | 20 | 771 s | 8,281 / 744 mm |

The arc-fitting-on original and both outputs (0.3.1 and the buggy 0.3.0) are in `bench/twohead/` with hashes.

Reproduce: build U1 Dry Run as its README says, run `run.py FILE.gcode --out DIR` for each file, then `python bench/trace_diff.py ORIG/trace.txt FIXED/trace.txt 0.005` (arc fitting off) or `bench/trace_path.py` (arc fitting on).

Move targets recorded by the batch replay (its move trace), records where E grows only:

- Arc fitting off: 17,980 records in both runs (181 of them E-only, no XY), paired in order; the script refuses if the counts differ. None of the 39 arcs in this file extrude, which is why they pair. Every X moved by −0.005 × Y to within 0.0005 mm (largest shift 0.836 mm); Y, Z and E per move identical; same head on every pair.
- Arc fitting on: the firmware cuts the original arcs into its own 0.5 mm chords (`[gcode_arcs] resolution: 0.5`), so moves don't pair. Instead every end point of the fixed run, un-sheared (x + 0.005·y), was measured against the original run's extrusion path on the same layer and head: 17,997 points, worst 0.011 mm, 10 over 0.01 mm. All 10 come from one source arc (radius 5.195 mm). The firmware splits an arc into floor(length / 0.5) segments, so its chords there are 0.681 mm long, with a sag of 0.0112 mm; the measured distance is 0.0110 mm. This is one-way (fixed end points to the original path), so it shows the end points sit on the original path, sheared, not that every original segment is covered.

With 0.3.0 the arc-fitting-on fixed file also ran clean (re-run kept as the last table row), but with 8,281 mm of filament on extruder instead of 963 mm and 771 s of motion. That is the M83/G90 bug described above, and the reason 0.3.1 exists.

0.3.1 also follows `SAVE_GCODE_STATE` / `RESTORE_GCODE_STATE` (they carry the E mode in Klipper), and refuses to split an extruding arc in absolute E right after a tool change or macro, where the firmware's logical E has been reset. Neither happens in stock U1 files, which use relative E.

## The U1 Dry Run example files (`bench/DRYRUN_AB.md`)

Same runner, all 24 example files it ships (Snapmaker Orca 2.4.0–2.4.2, OrcaSlicer 2.4.2 / 2.5.0-rc, 929,618 lines together), each original vs `fix --xy 0.005` by 0.3.1 and by 0.3.0. Full per-file table in `bench/DRYRUN_AB.md`.

- `fix` exited 0 on all 24 and refused nothing. It flattened 1,281 arcs; 57 of them extrude (OrcaSlicer files with arc fitting on), the rest are travel arcs, most of them the full-circle spiral lifts Orca writes as `G3 Z… I… J… P1`. Largest XY shift per file 0.60–1.29 mm.
- 23 files replayed to the end in all three versions: net filament per head identical at the 0.1 mm the report rounds to (361,986 mm in total, both sides), tool-change count identical, 0 firmware errors before and after. The runner predicts the same number of surface scars before and after (7 in 6 files, all in the originals too); one of them, in `tower-right-edge-orca-2.4.1-wall-gap-off`, crosses 91.0 mm before and 93.5 mm after. These are replay metrics, not a claim that a print would look the same.
- Replayed motion time: 86,557.3 s original, 86,534.7 s fixed, summed over the 23. 16 files within 1 s, four +1.2 to +1.9 s. The three `no-sparse-layers` variants of the same test plate each plan 10.8 s (0.52 %) less motion. Each has 199 spiral-lift arcs; the firmware (`[gcode_arcs] resolution: 0.5`) would cut them into 2,901 segments, u1skew writes 6,965 lines, and the difference, 4,064, is exactly the difference in replayed moves. That the 10.8 s comes from the different segmentation and not the shear has not been isolated (that needs a split-only, no-shear replay).
- `brim-by-object-orcaslicer-2.5.0-rc` hits the runner's 900 s timeout in all three replays, original included (no motion time in the report), so it is not counted above.
- 0.3.0 wrote byte-identical files to 0.3.1 here. All 57 extruding arcs, in two files, come after an `M83` that follows the last `G90`, so E is relative under both versions and the M83/G90 bug never triggers. In the Snapmaker Orca 2.4.1 arc-fitting file above, all 571 extruding arcs come after a `G90`. None of these 24 is a Snapmaker Orca slice with arc fitting on, so they do not tell how common that is.
