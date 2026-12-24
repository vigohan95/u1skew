// Runs docs/u1skew_core.js and u1skew/core.py on the same input and counts
// lines that differ. Usage: node bench/js_parity.js [generated files, default 2000]
// PYTHON=python3 picks the interpreter.
const fs = require("fs");
const path = require("path");
const { spawnSync } = require("child_process");
const u = require("../docs/u1skew_core.js");

const here = __dirname;
const rel = (p) => path.relative(path.join(here, ".."), p).replace(/\\/g, "/");
const FILES = [path.join(here, "skew_square_100_u1.gcode"), path.join(here, "twohead", "arcfit.gcode")];
const FACTORS = [
  [0.005, 0, 0],
  [-0.0038, 0, 0],
  [0.0349, 0, 0],
  [0.005, 0.002, -0.001],
  [0, 0, 0],
];

function python(cases) {
  const r = spawnSync(process.env.PYTHON || "python", [path.join(here, "js_parity_ref.py")], {
    input: JSON.stringify(cases),
    maxBuffer: 1 << 30,
    encoding: "utf8",
  });
  if (r.status !== 0) throw new Error("python side failed: " + r.stderr);
  return JSON.parse(r.stdout);
}

function js(text, c) {
  const opts = { chordTol: c.chord_tol ?? 0.005, xyzDigits: c.xyz_digits ?? 3 };
  if (c.bounds) opts.bounds = new u.Bounds();
  try {
    const [out, report] = u.correctText(text, new u.Skew(c.xy, c.xz, c.yz), opts);
    return { out, report };
  } catch (e) {
    if (e instanceof u.SkewError) return { error: e.message };
    return { crash: e.constructor.name };
  }
}

// lines that differ, position by position, plus any length difference
function diffLines(a, b) {
  const la = a.split("\n");
  const lb = b.split("\n");
  let n = Math.abs(la.length - lb.length);
  for (let i = 0; i < Math.min(la.length, lb.length); i++) if (la[i] !== lb[i]) n++;
  return n;
}

function reportDiffs(a, b) {
  const bad = [];
  for (const k of Object.keys(b)) {
    // Math.hypot and math.hypot can differ in the last bit; the figure is shown to 3 decimals
    if (k === "max_shift") {
      if (Math.abs(a[k] - b[k]) > 1e-12) bad.push(k);
    } else if (JSON.stringify(a[k]) !== JSON.stringify(b[k])) bad.push(k);
  }
  return bad;
}

let failed = false;
console.log("Real files, docs/u1skew_core.js against u1skew/core.py");
const fileCases = [];
for (const f of FILES) for (const [xy, xz, yz] of FACTORS) fileCases.push({ file: f, xy, xz, yz, bounds: true });
const ref = python(fileCases);
let realLines = 0;
let realDiff = 0;
fileCases.forEach((c, i) => {
  const bytes = fs.readFileSync(c.file);
  const text = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(bytes);
  const mine = js(text, c);
  const theirs = ref[i];
  const tag = `${rel(c.file)} xy=${c.xy} xz=${c.xz} yz=${c.yz}`;
  if (!("out" in mine) || !("out" in theirs)) {
    failed = true;
    console.log(`  ${tag}: FAIL ${JSON.stringify(mine).slice(0, 120)} / ${JSON.stringify(theirs).slice(0, 120)}`);
    return;
  }
  const d = diffLines(mine.out, theirs.out);
  const rd = reportDiffs(mine.report, theirs.report);
  const n = theirs.out.split("\n").length - 1;
  realLines += n;
  realDiff += d;
  if (d || rd.length) failed = true;
  console.log(
    `  ${tag}: ${n} lines, ${theirs.report.lines_changed} changed, ${theirs.report.arcs_flattened} arcs, ` +
      `differing lines ${d}, report fields differing ${rd.length}` + (rd.length ? " (" + rd.join(",") + ")" : "")
  );
});
console.log(`  total: ${realLines} lines compared, differing lines ${realDiff}`);

// Inputs the generator below will not come up with: rounding ties, repeated
// words, degenerate arcs, unusual line ends, numbers at the edge of the format.
const ch = String.fromCharCode;
const pre = "G28\nG90\nM83\nG1 X100 Y100 Z0.2\n";
const many = (n) => "; pad\n".repeat(n);
const EDGE = [
  ["tie at 3 decimals", pre + "G1 X0.0625 Y0\nG1 X0.1875 Y0\nG1 X-0.0625 Y0\nG1 X2.5 Y0.5\n", { xy: 0.5 }],
  ["tie at 3 decimals, relative", pre + "G91\nG1 X0.0625 Y0\nG1 X0.0625 Y0\nG1 X-0.1875 Y0\n", { xy: 0.25 }],
  ["factor is a power of two", pre + "G1 X10 Y10\n", { xy: 2 ** -12 }],
  ["factor with 9 digits", pre + "G1 X10 Y10\n", { xy: 0.001953125, xz: 0.000244140625, yz: 1e-7 }],
  ["tiny factor", pre + "G1 X10 Y10\n", { xy: 1.5e-9 }],
  ["repeated F and E", pre + "G1 X10 Y20 F1000 E1 F2000 E2\nG2 X20 Y20 I5 J0 F100 E1 F200\n", { xy: 0.005 }],
  ["repeated X", pre + "G1 X10 X20 Y5\nG1 Y6 Y7\n", { xy: 0.005 }],
  ["arc smaller than the tolerance", pre + "G2 X100.002 Y100 I0.001 J0 E0.01\n", { xy: 0.005 }],
  ["arc exactly twice the tolerance", pre + "G2 I0.01 J0\n", { xy: 0, xz: 0.005 }],
  ["arc radius 1e17", pre + "G2 X101 Y100 I0.5 J1e17\nG2 X102 Y100 I0.5 J100000000000000000\n", { xy: 0.005 }],
  ["arc with J only, X only, Y only", pre + "G2 X100 Y90 J-5\nG3 X110 I5\nG3 Y80 I0 J5\n", { xy: 0.005 }],
  ["R arc back to its start", pre + "G2 X100 Y100 R5\n", { xy: 0.005 }],
  ["P0", pre + "G3 I5 J0 P0\n", { xy: 0.005 }],
  ["P0.00001", pre + "G3 I5 J0 P0.00001\n", { xy: 0.005 }],
  ["P1.0", pre + "G3 I5 J0 Z1 P1.0\n", { xy: 0.005 }],
  ["P1234567", pre + "G3 I5 J0 P1234567\n", { xy: 0.005 }],
  ["G00 G02 G03 G1.5", "G28\nG90\nG00 X10 Y10 Z1\nG02 X20 Y10 I5 J0\nG03 X10 Y10 I-5 J0\nG1.5 X3 Y3\n", { xy: 0.005 }],
  ["G-0", pre + "G-0 X5 Y5\nG1 X6 Y6\n", { xy: 0.005 }],
  ["Z of 1e21", "G90\nG1 X10 Y10 Z1000000000000000000000\nG1 X1 Y1 Z123456789012345678901234\n", { xy: 0.005 }],
  ["command number 400 digits long", pre + "G" + "9".repeat(400) + "\nG1 X10 Y10\n", { xy: 0.005 }],
  ["marker on line 200", many(199) + "; u1skew applied: xy=0.005 xz=0 yz=0\n" + pre, { xy: 0.005 }],
  ["marker on line 201", many(200) + "; u1skew applied: xy=0.005 xz=0 yz=0\n" + pre + "G1 X5 Y5\n", { xy: 0.005 }],
  ["lone CR, VT, FF", "G28\rG90\rG1 X10 Y10 Z1" + ch(11) + "G1 X20 Y20" + ch(12) + "G1 X30 Y30\r", { xy: 0.005 }],
  ["NEL, LS, PS, FS", "G90\nG1 X10 Y10 Z1" + ch(0x85) + "G1 X20 Y20" + ch(0x2028) + "G1 X30 Y30" + ch(0x2029) + "G1 X40 Y40" + ch(0x1c) + "G1 X50 Y50\n", { xy: 0.005 }],
  ["no-break space and US inside a line", "G90\nG1" + ch(0xa0) + "X10 Y10 Z1\nG1 X20" + ch(0x1f) + "Y20\n" + ch(0x3000) + "G1 X30 Y30\n", { xy: 0.005 }],
  ["BOM first", ch(0xfeff) + "G90\nG1 X10 Y10 Z1\nG1 X20\n", { xy: 0.005 }],
  ["BOM before a comment", ch(0xfeff) + "; header\nG90\nG1 X10 Y10 Z1\nG1 X20\n", { xy: 0.005 }],
  ["zero width space in a word", "G90\nG1 X10 Y10 Z1\nG1 X2" + ch(0x200b) + "0 Y20\nG1 X5\n", { xy: 0.005 }],
  ["long s in a macro name", "G90\nG1 X10 Y10 Z1\n" + ch(0x17f) + "ET_FAN SPEED=1\nG1 X5\nM73" + ch(0xe9) + "\nG1 X6\n", { xy: 0.005 }],
  ["state names", pre + "SAVE_GCODE_STATE NAME=A\nG91\nM82\nRESTORE_GCODE_STATE name=a MOVE=1\nG1 X5 Y5 E1\nSAVE_GCODE_STATE_X\nRESTORE_GCODE_STATE\nG2 X6 Y6 I1 J0 E1\n", { xy: 0.005 }],
  ["G92 then moves", pre + "G92 X0 Y0\nG1 X10 Y10\nG92 Z5\nG1 Z6\nG1 X20 Y20\nG92\nG1 X1 Y1 Z1\n", { xy: 0.005, yz: 0.001 }],
  ["negative zero results", "G90\nG1 X0 Y0 Z0\nG1 X-0.0001 Y-0.0001\nG91\nG1 X0 Y0\nG1 X-0 Y0 E-0\n", { xy: 0.005 }],
  ["out of bed", "G28\nG90\nG1 X5 Y260 Z0.2\nG1 X271 Y271\n", { xy: 0.03, bounds: true }],
  ["no final newline, CRLF", "G90\r\nG1 X10 Y10 Z1\r\nG1 X20 Y20 ; end", { xy: 0.005 }],
].map(([name, text, c]) => Object.assign({ name, text, xy: 0, xz: 0, yz: 0 }, c));

const edgeRef = python(EDGE);
let edgeBad = 0;
const edgeKinds = { output: 0, error: 0, crash: 0 };
EDGE.forEach((c, i) => {
  const mine = js(c.text, c);
  const theirs = edgeRef[i];
  let ok;
  if ("out" in theirs) ok = mine.out === theirs.out && !reportDiffs(mine.report, theirs.report).length;
  else if ("error" in theirs) ok = mine.error === theirs.error;
  else ok = "error" in mine || "crash" in mine;
  edgeKinds["out" in theirs ? "output" : "error" in theirs ? "error" : "crash"]++;
  if (!ok) {
    edgeBad++;
    console.log(`  FAIL ${c.name}\n    js: ${JSON.stringify(mine).slice(0, 400)}\n    py: ${JSON.stringify(theirs).slice(0, 400)}`);
  }
});
console.log(`\nHand-written edge cases: ${EDGE.length}, differ ${edgeBad}`);
console.log(`  (${edgeKinds.output} with output, ${edgeKinds.error} refused, ${edgeKinds.crash} where Python raises and JS refuses)`);
if (edgeBad) failed = true;

function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// Small files of the things core.py has branches for, in odd orders and odd
// spellings. Not meant to be printable. Seven in ten are tame enough to get
// through; the rest are there to hit the refusals.
function genFile(seed) {
  const r = rng(seed);
  const pick = (xs) => xs[Math.floor(r() * xs.length)];
  const tame = r() < 0.7;
  const rare = (p) => r() < (tame ? p * 0.03 : p);
  const coord = (lo, hi) => {
    const v = lo + r() * (hi - lo);
    const s = v.toFixed(pick([0, 1, 2, 3, 3, 3, 4]));
    const k = r();
    if (k < 0.03 && v > 0) return "+" + s;
    if (k < 0.06 && Math.abs(v) < 1) return s.replace(/^(-?)0\./, "$1.");
    if (k < 0.08 && !s.includes(".")) return s + ".";
    return s;
  };
  const word = (l, v) => (r() < 0.04 ? l.toLowerCase() : l) + (r() < 0.03 ? " " : "") + v;
  const eol = () => (r() < 0.05 ? "\r\n" : "\n");
  const tail = () => (r() < 0.1 ? " ; " + pick(["outer wall", "travel", "x;y", ""]) : "");
  const lines = [];
  const home = () => `G1 X${coord(20, 250)} Y${coord(20, 250)} Z${coord(0.2, 5)} F9000`;
  if (r() < 0.85) lines.push("G28");
  if (r() < 0.8) lines.push("G90");
  if (r() < 0.8) lines.push(pick(["M83", "M83", "M82"]));
  if (tame || r() < 0.85) lines.push(home());
  const n = 40 + Math.floor(r() * 120);
  for (let i = 0; i < n; i++) {
    const k = r();
    const relative = rare(0.15);
    const xy = () => (relative ? coord(-5, 5) : coord(-2, 272));
    if (k < 0.34) {
      const p = [word("G", pick(["1", "1", "1", "0", "01"]))];
      if (r() < 0.85) p.push(word("X", xy()));
      if (r() < 0.85) p.push(word("Y", xy()));
      if (r() < 0.1) p.push(word("Z", coord(0.2, 20)));
      if (r() < 0.6) p.push(word("E", coord(-1, 3)));
      if (r() < 0.2) p.push(word("F", pick(["1200", "9000", "18000"])));
      if (r() < 0.03) p.push(word("X", xy()));
      lines.push(p.join(r() < 0.05 ? "" : " ") + tail());
    } else if (k < 0.52) {
      const p = [word("G", pick(["2", "3"])), word("X", xy()), word("Y", xy())];
      if (r() < 0.15) p.push(word("Z", coord(0.2, 20)));
      if (r() < 0.8) {
        p.push(word("I", coord(-30, 30)));
        if (r() < 0.9) p.push(word("J", coord(-30, 30)));
      } else if (tame || r() < 0.9) p.push(word("R", tame ? pick(["", "-"]) + coord(200, 400) : coord(-200, 200)));
      if (r() < 0.1) p.push(word("P", rare(0.3) ? "2" : "1"));
      if (r() < 0.6) p.push(word("E", coord(0, 3)));
      if (r() < 0.2) p.push(word("F", "3000"));
      lines.push(p.join(" ") + tail());
    } else if (k < 0.56) {
      lines.push(`G3 I${coord(-10, 10)} J${coord(-10, 10)}` + (r() < 0.5 ? ` Z${coord(0.2, 20)} P1` : ""));
    } else if (k < 0.62) lines.push(rare(0.17) ? "G91" : pick(["G90", "M82", "M83", "G90", "M83"]));
    else if (k < 0.67) lines.push(rare(0.6) ? pick(["G92", `G92 X${coord(0, 50)}`, `G92 Z${coord(0, 2)} E1`]) : "G92 E0");
    else if (k < 0.7) {
      lines.push(pick(["G28", "G28 X", "G28 X Y", "G28 Z0"]));
      if (tame) lines.push("G90", home());
    }
    else if (k < 0.76) lines.push(`G1 Z${coord(0.2, 20)}` + (r() < 0.3 ? " F600" : ""));
    else if (k < 0.8) lines.push(`G1 E${coord(-2, 2)} F1800`);
    else if (k < 0.9) {
      lines.push(
        pick([
          "T0", "T1", "M400", "M73 P5 R10", "M104 S200", "M106 S255", "SET_PRINT_STATS_INFO CURRENT_LAYER=2",
          "TIMELAPSE_TAKE_FRAME", "MOVE_TO_DISCARD_FILAMENT_POSITION", "SAVE_GCODE_STATE NAME=a",
          "RESTORE_GCODE_STATE NAME=a", "RESTORE_GCODE_STATE NAME=b", "save_gcode_state", "restore_gcode_state",
          "EXCLUDE_OBJECT_START NAME=cube_1", "M117 X10 Y10", "M204 S5000", "SET_VELOCITY_LIMIT ACCEL=10000",
          "G4 P100", "G21", "M84", "M1 hello",
        ])
      );
      if (tame) lines.push("M83", "G90", home());
    }
    else if (k < 0.93) lines.push(rare(0.5) ? pick(["G18", "G19"]) : "G17");
    else if (k < 0.97) lines.push(pick(["; comment", "", "   ", ";TYPE:Outer wall", "; G1 X1 Y1"]));
    else {
      lines.push(pick(["G1", "G5 X1 Y1", "M83 ; rel", "g1 x10 y10", "G1 X1e3 Y5", "G1 X Y5", "N10 G1 X5 Y5", "G1\tX5\tY6"]));
      if (tame) lines.push("G90", home());
    }
  }
  const text = lines.map((l) => l + eol()).join("") + (r() < 0.1 ? "G1 X5 Y5" : "");
  const f = () => (r() < 0.15 ? 0 : Number(((r() - 0.5) * 0.07).toFixed(pick([3, 4, 6, 8]))));
  const z = () => (r() < 0.7 ? 0 : Number(((r() - 0.5) * 0.02).toFixed(5)));
  // JSON has no -0, so Python would be handed a different factor than JS
  return {
    text, xy: f() || 0, xz: z() || 0, yz: z() || 0, bounds: r() < 0.5,
    chord_tol: pick([0.005, 0.005, 0.02, 0.001]), xyz_digits: pick([3, 3, 3, 6]),
  };
}

// Largest gap between the numbers of two lines that are otherwise the same
// text, or Infinity when they are not.
function numberGap(a, b) {
  const num = /[-+]?(?:\d+\.?\d*|\.\d+)/g;
  if (a.replace(num, "#") !== b.replace(num, "#")) return Infinity;
  const na = a.match(num) || [];
  const nb = b.match(num) || [];
  let gap = 0;
  for (let i = 0; i < na.length; i++) gap = Math.max(gap, Math.abs(Number(na[i]) - Number(nb[i])));
  return gap;
}

const count = Number(process.argv[2] || 2000);
const cases = [];
for (let s = 1; s <= count; s++) cases.push(genFile(s));
const pref = python(cases);
const tally = { output: 0, lastPlace: 0, error: 0, crash: 0, differ: 0 };
const lines = { 3: 0, 6: 0 };
const lastPlaceLines = { 3: 0, 6: 0 };
let arcs = 0;
let worstGap = 0;
const firstBad = [];
cases.forEach((c, i) => {
  const mine = js(c.text, c);
  const theirs = pref[i];
  let ok = false;
  if ("out" in theirs && "out" in mine) {
    const a = mine.out.split("\n");
    const b = theirs.out.split("\n");
    lines[c.xyz_digits] += b.length - 1;
    arcs += theirs.report.arcs_flattened;
    if (mine.out === theirs.out) {
      ok = !reportDiffs(mine.report, theirs.report).length;
      if (ok) tally.output++;
    } else if (a.length === b.length) {
      // sin, cos and atan2 come from two math libraries, so a coordinate that
      // sits on a rounding boundary can land one last-place unit apart
      let off = 0;
      let gap = 0;
      for (let k = 0; k < a.length; k++) {
        if (a[k] === b[k]) continue;
        off++;
        gap = Math.max(gap, numberGap(a[k], b[k]));
      }
      ok = gap <= 1.5 * 10 ** -c.xyz_digits;
      if (ok) {
        tally.lastPlace++;
        lastPlaceLines[c.xyz_digits] += off;
        worstGap = Math.max(worstGap, gap);
      }
    }
  } else if ("error" in theirs) {
    ok = mine.error === theirs.error;
    if (ok) tally.error++;
  } else if ("crash" in theirs) {
    ok = "crash" in mine || "error" in mine;
    if (ok) tally.crash++;
  }
  if (!ok) {
    tally.differ++;
    if (firstBad.length < 3) {
      firstBad.push({ seed: i + 1, mine: JSON.stringify(mine).slice(0, 300), theirs: JSON.stringify(theirs).slice(0, 300) });
    }
  }
});
console.log(`\nGenerated files, seeds 1..${count}`);
console.log(`  same output and same report: ${tally.output}`);
console.log(`  same but for a last-place digit: ${tally.lastPlace}` + (tally.lastPlace ? ` (largest gap ${worstGap.toExponential(1)} mm)` : ""));
console.log(`  both refuse with the same message: ${tally.error}`);
console.log(`  Python raises something else, JS does not write a file either: ${tally.crash}`);
console.log(`  anything else: ${tally.differ}`);
console.log(`  at 3 decimals: ${lines[3]} lines compared, differing lines ${lastPlaceLines[3]}`);
console.log(`  at 6 decimals: ${lines[6]} lines compared, differing lines ${lastPlaceLines[6]}`);
console.log(`  ${arcs} arcs flattened`);
for (const b of firstBad) console.log("  seed", b.seed, "\n    js:", b.mine, "\n    py:", b.theirs);
if (failed || tally.differ || lastPlaceLines[3]) process.exitCode = 1;
