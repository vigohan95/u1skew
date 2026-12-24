# The browser port against the Python original (`bench/js_parity.js`)

`docs/u1skew_core.js` is `u1skew/core.py` moved to JavaScript so the
[page](https://vigohan95.github.io/u1skew/) can fix a file without Python.
A port is only worth having if it writes the same file, so this script runs
both on the same input and counts the lines that differ.

```
node bench/js_parity.js 3000
```

What came out (Node 24.15, Python 3.11.9, Windows):

- The two real U1 files (the trial square and the two-head arc-fitting file)
  at five factor sets, including the three used in `KLIPPER_CHECK.md` and one
  with XZ and YZ: 197,245 output lines, 0 differ. The report numbers (lines
  changed, arcs, segments, out-of-bed list, warnings) are the same too.
- 3,000 generated files that mix moves, arcs in I/J and R form, helices,
  G90/G91, M82/M83, G92, homing, tool changes, macros, odd spellings and CRLF
  line ends. 1,767 give the same output and report; 1,232 are refused by both
  with the same message. At the default 3 decimals that is 3,390,445 lines
  with 0 differing.
- At 6 decimals, 1 line in 1,092,848 differs, by 0.000001 mm: `Y-1.0077`
  against `Y-1.007699` on an arc vertex. sin, cos and atan2 come from V8 on
  one side and the C library on the other and can disagree in the last bit;
  when a coordinate sits on a rounding boundary that shows. The same can
  happen between Python on Windows and Python on Linux. At 3 decimals the
  odds are a thousand times smaller and it has not shown up, but I can't
  promise it never will. On an arc vertex it would be one unit in the last
  digit. If it lands on the rounding of the segment count, one side splits
  the arc into one more chord than the other; both stay within the chord
  tolerance of the same curve and end on the same point.
- 34 hand-written cases for what random files don't reach: exact rounding
  ties, factors that are powers of two, repeated words, an arc smaller than
  the tolerance and one exactly twice it, a radius of 1e17, `P0` and `P1.0`,
  the marker on line 200 and on line 201, lone CR, NEL, U+2028, a BOM, a
  no-break space inside a move, Z of 1e21, a 400-digit command number. 26 give
  the same output, 6 the same refusal, and in 2 Python raises (OverflowError,
  ZeroDivisionError) where the port refuses with a message.

Because the output is the same bytes, the Klipper comparison in
`KLIPPER_CHECK.md` holds for the browser version as it stands: those runs used
the same two files at xy = 0.005, -0.0038 and 0.0349.

Two more checks go through the page itself rather than the core:

- `node tests/fix_page.js` drives the script in `docs/index.html` with a
  stand-in DOM, drops both files on it and compares the bytes behind the Save
  link, and the summary line, with what `python -m u1skew fix` writes. It also
  checks the refusals: no factor, an angle typed as a factor, a file that
  leaves the bed, a file corrected twice, a file that is not UTF-8.
- `tests/browser_drop.html` does the drop in a real browser. In headless
  Chrome 159 the saved file had the same sha256 as the CLI output for both
  files (`30590ee0…0379` for the square at 0.005, `340a94fb…9f60` for the
  arc-fitting file at -0.0038).

Known differences from the Python tool:

- Python reads a file that is not valid UTF-8 and keeps the odd bytes. The
  page refuses it and says to use the command line. Both refuse a `.3mf`
  package (a zip) and say to export plain G-code.
- `--xy 0` on the command line writes the file with only the marker added.
  The page asks for a factor instead.
- The page holds the whole file in memory several times over while it works.
  The two bench files (0.5 MB) are instant; I have not tried a 100 MB one.
- Python accepts non-ASCII digits in a G-code word. The port only reads ASCII
  digits and leaves such a line unchanged.
- The page refuses a factor above 0.05 (2.9 degrees), because the likely cause
  is an angle typed into the factor box. The CLI takes whatever it is given.
- The page has no `--bed-x`, `--chord-tol` or XZ/YZ inputs. The core takes
  them; the page uses the U1 bed and the defaults.

Full output of the run:

```
Real files, docs/u1skew_core.js against u1skew/core.py
  bench/skew_square_100_u1.gcode xy=0.005 xz=0 yz=0: 15568 lines, 11613 changed, 9 arcs, differing lines 0, report fields differing 0
  bench/skew_square_100_u1.gcode xy=-0.0038 xz=0 yz=0: 15568 lines, 11613 changed, 9 arcs, differing lines 0, report fields differing 0
  bench/skew_square_100_u1.gcode xy=0.0349 xz=0 yz=0: 15577 lines, 11613 changed, 9 arcs, differing lines 0, report fields differing 0
  bench/skew_square_100_u1.gcode xy=0.005 xz=0.002 yz=-0.001: 15568 lines, 11655 changed, 9 arcs, differing lines 0, report fields differing 0
  bench/skew_square_100_u1.gcode xy=0 xz=0 yz=0: 15253 lines, 0 changed, 0 arcs, differing lines 0, report fields differing 0
  bench/twohead/arcfit.gcode xy=0.005 xz=0 yz=0: 25426 lines, 13387 changed, 610 arcs, differing lines 0, report fields differing 0
  bench/twohead/arcfit.gcode xy=-0.0038 xz=0 yz=0: 25424 lines, 13387 changed, 610 arcs, differing lines 0, report fields differing 0
  bench/twohead/arcfit.gcode xy=0.0349 xz=0 yz=0: 25551 lines, 13387 changed, 610 arcs, differing lines 0, report fields differing 0
  bench/twohead/arcfit.gcode xy=0.005 xz=0.002 yz=-0.001: 25426 lines, 13565 changed, 610 arcs, differing lines 0, report fields differing 0
  bench/twohead/arcfit.gcode xy=0 xz=0 yz=0: 17884 lines, 0 changed, 0 arcs, differing lines 0, report fields differing 0
  total: 197245 lines compared, differing lines 0

Hand-written edge cases: 34, differ 0
  (26 with output, 6 refused, 2 where Python raises and JS refuses)

Generated files, seeds 1..3000
  same output and same report: 1767
  same but for a last-place digit: 1 (largest gap 1.0e-6 mm)
  both refuse with the same message: 1232
  Python raises something else, JS does not write a file either: 0
  anything else: 0
  at 3 decimals: 3390445 lines compared, differing lines 0
  at 6 decimals: 1092848 lines compared, differing lines 1
  33461 arcs flattened
```
