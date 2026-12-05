# u1skew on the U1 Dry Run example files

All 24 `.gcode.gz` files in [U1 Dry Run](https://github.com/DesignMaster-Solutions/u1-dryrun) `examples/` at e84f74d: U1 files sliced with Snapmaker Orca 2.4.0–2.4.2 and OrcaSlicer 2.4.2/2.5.0-rc that the runner keeps as regression cases for U1 bug reports (929,618 lines together). Each one was run through `u1skew fix --xy 0.005` with 0.3.1 and with 0.3.0, then the original and both outputs were replayed with U1 Dry Run on u1-klipper 7ac453b (firmware 2.1.0), the runner's config (the stock `printer.cfg` with sections for missing hardware and services disabled, start sequence replaced), same settings for all. 72 replays.

Columns: arcs in the input (how many of them extrude); what `fix` 0.3.1 did (exit code, arcs it flattened, largest XY shift); filament summed over all heads (mm) and motion time (s) from each replay; firmware errors and surface scars reported by the runner (original / 0.3.1 / 0.3.0); tool changes (original / 0.3.1).

`brim-by-object-orcaslicer-2.5.0-rc` stops at the runner's 900 s compute limit in all three replays (the original too); filament is what was extruded until the cut, and there is no motion time.

| file | arcs (with E) | fix 0.3.1 | orig E mm / time s | 0.3.1 E / time | 0.3.0 E / time | errors o/31/30 | scars o/31/30 | TC o/31 |
|---|---|---|---|---|---|---|---|---|
| bed-for-late-interface-orca-2.4.1.gcode | 64 (0) | rc 0, 64 arcs split, shift 1.272 | 2222.8 / 1472.6 | 2222.8 / 1472.2 | 2222.8 / 1472.2 | 0/0/0 | 0/0/0 | 2/2 |
| brim-by-object-orca-2.4.1.gcode | 87 (0) | rc 0, 87 arcs split, shift 0.697 | 988.9 / 881.8 | 988.9 / 882.4 | 988.9 / 882.4 | 0/0/0 | 0/0/0 | 2/2 |
| brim-by-object-orcaslicer-2.5.0-rc.gcode | 0 (0) | rc 0, 0 arcs split, shift 0.697 | 652.9 / cut at 900 s | 652.9 / cut at 900 s | 652.9 / cut at 900 s | 0/0/0 | 0/0/0 | 1/1 |
| dropped-toolchanges-orca-2.4.2-alpha.gcode | 23 (0) | rc 0, 23 arcs split, shift 1.22 | 2290.2 / 1145.0 | 2290.2 / 1146.2 | 2290.2 / 1146.2 | 0/0/0 | 0/0/0 | 1/1 |
| helado-pipewrx-orca-2.4.1.gcode | 80 (0) | rc 0, 80 arcs split, shift 0.903 | 7873.4 / 2226.0 | 7873.4 / 2226.1 | 7873.4 / 2226.1 | 0/0/0 | 1/1/1 | 19/19 |
| no-sparse-layers-orca-2.4.1.gcode | 199 (0) | rc 0, 199 arcs split, shift 1.249 | 6793.0 / 2084.1 | 6793.0 / 2073.3 | 6793.0 / 2073.3 | 0/0/0 | 0/0/0 | 1/1 |
| no-sparse-layers-orca-2.4.2-alpha.gcode | 199 (0) | rc 0, 199 arcs split, shift 1.249 | 6793.0 / 2092.5 | 6793.0 / 2081.7 | 6793.0 / 2081.7 | 0/0/0 | 0/0/0 | 1/1 |
| no-sparse-layers-orca-2.4.2.gcode | 199 (0) | rc 0, 199 arcs split, shift 1.249 | 6793.0 / 2092.5 | 6793.0 / 2081.7 | 6793.0 / 2081.7 | 0/0/0 | 0/0/0 | 1/1 |
| no-tower-return-orca-2.4.1-absolute-lift.gcode | 49 (0) | rc 0, 49 arcs split, shift 0.602 | 1406.0 / 805.5 | 1406.0 / 807.1 | 1406.0 / 807.1 | 0/0/0 | 0/0/0 | 50/50 |
| no-tower-return-orca-2.4.1.gcode | 49 (0) | rc 0, 49 arcs split, shift 0.602 | 1406.0 / 798.6 | 1406.0 / 800.2 | 1406.0 / 800.2 | 0/0/0 | 0/0/0 | 50/50 |
| ring-orcaslicer-2.4.2.gcode | 67 (53) | rc 0, 67 arcs split, shift 1.184 | 26876.8 / 5675.7 | 26876.8 / 5675.0 | 26876.8 / 5675.0 | 0/0/0 | 0/0/0 | 0/0 |
| sign-orca-2.4.0.gcode | 14 (0) | rc 0, 14 arcs split, shift 1.243 | 32207.6 / 7264.3 | 32207.6 / 7266.2 | 32207.6 / 7266.2 | 0/0/0 | 0/0/0 | 15/15 |
| sign-orca-2.4.1-linux.gcode | 29 (0) | rc 0, 29 arcs split, shift 1.27 | 32679.4 / 7120.3 | 32679.4 / 7120.8 | 32679.4 / 7120.8 | 0/0/0 | 1/1/1 | 15/15 |
| sign-orca-2.4.1-patched-linux.gcode | 30 (0) | rc 0, 30 arcs split, shift 1.27 | 32681.4 / 7120.2 | 32681.4 / 7120.8 | 32681.4 / 7120.8 | 0/0/0 | 0/0/0 | 15/15 |
| sign-orca-2.4.1.gcode | 29 (0) | rc 0, 29 arcs split, shift 1.27 | 32679.4 / 7119.8 | 32679.4 / 7120.7 | 32679.4 / 7120.7 | 0/0/0 | 1/1/1 | 15/15 |
| sign-orca-2.4.2-alpha-linux.gcode | 29 (0) | rc 0, 29 arcs split, shift 1.27 | 32670.4 / 7143.6 | 32670.4 / 7144.2 | 32670.4 / 7144.2 | 0/0/0 | 0/0/0 | 15/15 |
| small-area-flow-orca-2.4.1.gcode | 5 (0) | rc 0, 5 arcs split, shift 0.789 | 537.6 / 190.6 | 537.6 / 190.6 | 537.6 / 190.6 | 0/0/0 | 0/0/0 | 0/0 |
| small-area-flow-orca-2.4.2-alpha.gcode | 5 (0) | rc 0, 5 arcs split, shift 0.789 | 537.6 / 191.0 | 537.6 / 191.0 | 537.6 / 191.0 | 0/0/0 | 0/0/0 | 0/0 |
| small-area-flow-orcaslicer-2.4.2.gcode | 9 (4) | rc 0, 9 arcs split, shift 0.789 | 530.2 / 189.6 | 530.2 / 189.6 | 530.2 / 189.6 | 0/0/0 | 0/0/0 | 0/0 |
| toolchange-retraction-printer-value-orca-2.4.2-alpha.gcode | 28 (0) | rc 0, 28 arcs split, shift 1.286 | 3632.7 / 2530.4 | 3632.7 / 2530.9 | 3632.7 / 2530.9 | 0/0/0 | 0/0/0 | 28/28 |
| tower-right-edge-orca-2.4.1-wall-gap-off.gcode | 29 (0) | rc 0, 29 arcs split, shift 1.031 | 32682.8 / 7098.5 | 32682.8 / 7099.0 | 32682.8 / 7099.0 | 0/0/0 | 2/2/2 | 15/15 |
| tower-right-edge-orca-2.4.2-alpha.gcode | 29 (0) | rc 0, 29 arcs split, shift 1.035 | 32681.4 / 7138.5 | 32681.4 / 7138.7 | 32681.4 / 7138.7 | 0/0/0 | 1/1/1 | 15/15 |
| tower-right-edge-orca-2.4.2.gcode | 29 (0) | rc 0, 29 arcs split, shift 1.035 | 32681.4 / 7138.0 | 32681.4 / 7138.5 | 32681.4 / 7138.5 | 0/0/0 | 1/1/1 | 15/15 |
| tower-right-edge-orcaslicer-2.5.0-rc.gcode | 0 (0) | rc 0, 0 arcs split, shift 1.029 | 32341.3 / 7038.2 | 32341.3 / 7037.8 | 32341.3 / 7037.8 | 0/0/0 | 0/0/0 | 15/15 |

Reproduce: `python -m u1skew fix --xy 0.005 FILE.gcode -o FIXED.gcode`, then `run.py FILE.gcode --out A` and `run.py FIXED.gcode --out B` in U1 Dry Run, and compare `report.json`.

## Arc fitting on, single head (2026-12-05)

None of the 24 examples is a Snapmaker Orca slice with arc fitting on, so I sliced three round parts myself: Snapmaker Orca 2.4.1 command line, stock U1 0.4 printer, 0.20mm Standard with `enable_arc_fitting = 1`, Generic PLA, one head. Parts: a 60/40 mm ring 4 mm tall, a 40 mm disc 8 mm tall, a 90 × 30 mm stadium 3 mm tall. Same runner, same `fix --xy 0.005`.

| file | arcs (with E) | fix 0.3.1 | orig E mm / time s | 0.3.1 E / time | 0.3.0 E / time | errors o/31/30 | scars o/31/30 | TC o/31 |
|---|---|---|---|---|---|---|---|---|
| knob-arcfit-sm241.gcode | 1160 (1121) | rc 0, 1160 arcs split, shift 0.779 | 1665.9 / 521.7 | 1665.9 / 522.1 | 1665.9 / 522.1 | 0/0/0 | 0/0/0 | 0/0 |
| ring-arcfit-sm241.gcode | 1454 (1435) | rc 0, 1454 arcs split, shift 0.829 | 1625.7 / 494.2 | 1625.7 / 494.2 | 1625.7 / 494.2 | 0/0/0 | 0/0/0 | 0/0 |
| stadium-arcfit-sm241.gcode | 545 (531) | rc 0, 545 arcs split, shift 0.754 | 2121.0 / 491.8 | 2121.0 / 492.5 | 2121.0 / 492.5 | 0/0/0 | 0/0/0 | 0/0 |

0.3.0 and 0.3.1 write byte-identical files here. In a one-head slice the start G-code's last G90 comes before its `M83`, and nothing after that touches the E mode. The two-head file in RESULTS.md is different: its tool-change block does `G91` / `G90` for a Z lift after the `M83`, and that is where 0.3.0 switched E back to absolute. The old bug needs an extruding arc after a `G90` that follows `M83`; a tool-change block is one way to get there, not the only one (the regression test triggers it with just `M83`, `G90` and an arc).
