# Two-head arc-fitting file, original and both outputs

The file behind the "arc fitting on" rows of the firmware table in `bench/RESULTS.md`, put here so anyone with [U1 Dry Run](https://github.com/DesignMaster-Solutions/u1-dryrun) can replay it.

Sliced with Snapmaker Orca 2.4.1 (command line), stock `Snapmaker U1 (0.4 nozzle)`, `0.20mm Standard`, arc fitting on, Generic PLA ×2: a 30 mm cylinder on T0, a 20 mm cube on T1, 4 mm tall, prime tower on. 610 G2/G3 arcs, 20 tool changes.

| file | what | sha256 |
|---|---|---|
| `arcfit.gcode` | original | `0ab97fab0b61ac2ba130eab33baf53410f4ec21363e2ac5fc92713124ee6face` |
| `arcfit_fixed_0.3.1.gcode` | `u1skew fix --xy 0.005`, 0.3.1 and current master | `7866908362352c5195f90382a5b32fc78f5ae33bd7a895688aabc3b9edb43ff7` |
| `arcfit_fixed_0.3.0_DO_NOT_PRINT.gcode` | same command on 0.3.0 (4d34db3), M83/G90 bug | `c70511142fdf5b8e3851d4fbb82c31e533ec20cd05a0a00574e16b5502b75f28` |

The 0.3.0 output is here for replay only. It over-extrudes on T0; do not send it to a printer.

Rebuild the two outputs:

```
python -m u1skew fix --xy 0.005 bench/twohead/arcfit.gcode -o out_031.gcode   # on master
git checkout 4d34db3
python -m u1skew fix --xy 0.005 bench/twohead/arcfit.gcode -o out_030.gcode
```

Both match the hashes above byte for byte.

## Our Dry Run results

Run on u1-dryrun e84f74d, u1-klipper 7ac453b, `run.py FILE --out DIR`. The summaries are in `dryrun/` as the runner wrote them (the 0.3.0 one still carries its old file name, `arcfit_fixed030.gcode`).

| file | verdict | moves | motion time | extruder / extruder1 |
|---|---|---|---|---|
| original | clean | 22,983 | 702 s | 963 / 744 mm |
| 0.3.1 | clean | 21,648 | 703 s | 963 / 744 mm |
| 0.3.0 | clean | 21,648 | 771 s | 8,281 / 744 mm |

These are our numbers until someone else replays the files. No print has been made from any of them.

## Second replay (alandebortolo)

alandebortolo replayed all three files on his runner (u1-dryrun 6e337b7, u1-klipper 7ac453b) after checking the sha256 values above, and posted the result on the forum: https://forum.snapmaker.com/t/44673/9

| file | extruder / extruder1 (his run) |
|---|---|
| original | 963 / 744 mm |
| 0.3.1 | 963 / 744 mm |
| 0.3.0 | 8,281 / 744 mm |

He reports moves, the 20 tool changes and motion time (702, 703, 771 s) matching our summaries line for line. These are his numbers, quoted from his post.

His note on the verdict: Dry Run calls the 0.3.0 file clean because it only checks refused commands and surface scars, not extrusion volume. Neither run printed anything, and timelapse, defect detection, auto unload and purifier commands were not exercised.

## Checking filament with `--against`

Since U1 Dry Run v1.2.0 you no longer compare the T0 totals by eye. Run the original first, then the processed file with `--against <original-out>/report.json`: a head whose filament moved by more than 2% is listed as `FILAMENT` and the run exits 1.

Our run on v1.2.0 (10c9454), same three files, output in `dryrun/against-v1.2.0.txt`:

| file | `--against` original | exit |
|---|---|---|
| 0.3.1 | clean, 963 / 744 mm | 0 |
| 0.3.0 | `FILAMENT extruder: 8281 mm here, 963 mm in arcfit.gcode (8.6x)` | 1 |

If you run any post-processor on U1 files, u1skew or not, this is the check to add after it.


## A third reading, from a different tool (alandebortolo's Purge Ledger)

alandebortolo ran his [U1 Purge Ledger](https://github.com/DesignMaster-Solutions/u1-purge-ledger) on these three files at 375ddd7. The ledger does not replay firmware. It reads extrusion straight from the G-code and splits it between prime tower and part.

With his fix in d51c5b6 (https://forum.snapmaker.com/t/44126/13) the part is 2689.3 mm3 in the original, 20292.1 in 0.3.0 and 2689.3 in 0.3.1, tower 1483.8 in all three. We ran d51c5b6 on the same files and got the same numbers (`ledger/d51c5b6.txt`). Original and 0.3.1 have identical part and tower volumes. Dry Run also reports the same filament use for both files on both heads (963 / 744 mm).

The extra filament in the 0.3.0 file: 20292.1 − 2689.3 = 17602.8 mm3, which is 7,318.4 mm of 1.75 mm filament. Dry Run, in whole millimetres, has 8,281 − 963 = 7,318.

His first run (c2f53dc, https://forum.snapmaker.com/t/44126/11) had the original at 2339.4 mm3. That version counted G0/G1 only and missed the 349.9 mm3 the original still extrudes on 571 G2/G3 arcs; we pointed it out in 44126/12 and he fixed it the same day. The c2f53dc numbers are kept in `ledger/c2f53dc.txt`. The part-volume ratio from that run was 8.67x (20292.1 / 2339.4). With arcs counted it is 7.55x (20292.1 / 2689.3). Dry Run's 8.6x is T0 alone, tower included.

Still no print behind any of this.
