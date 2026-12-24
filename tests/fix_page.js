// Drives the fix section of docs/index.html with a stand-in DOM: drops a file,
// takes the bytes behind the Save link and compares them with what
// `python -m u1skew fix` writes for the same file and factor.
// Usage: node tests/fix_page.js docs/index.html
const fs = require("fs");
const os = require("os");
const path = require("path");
const { spawnSync } = require("child_process");
const { resolveObjectURL } = require("buffer");

const root = path.join(__dirname, "..");
const html = fs.readFileSync(process.argv[2] || path.join(root, "docs", "index.html"), "utf8");
const src = html.match(/<script src="([^"]+)"><\/script>/)[1];
global.u1skew = require(path.join(root, "docs", src));
const els = {};
const mk = (id) => els[id] || (els[id] = { value: "", hidden: id === "sim", innerHTML: "", className: "", l: {}, addEventListener(e, f) { this.l[e] = f; } });
global.document = { getElementById: mk };
eval(html.match(/<script>([\s\S]*)<\/script>/)[1]);

const eq = (name, a, b) => {
  console.log(a === b ? "ok  " : "FAIL", name, a === b ? "" : `\n  got  ${a}\n  want ${b}`);
  if (a !== b) process.exitCode = 1;
};
const type = (id, v) => { els[id].value = v; els[id].l.input(); };
const fileOf = (p) => ({ name: path.basename(p), arrayBuffer: async () => { const b = fs.readFileSync(p); return b.buffer.slice(b.byteOffset, b.byteOffset + b.length); } });
const dropFile = (p) => els.drop.l.drop({ preventDefault() {}, dataTransfer: { files: [fileOf(p)] } });
const saved = async () => {
  const m = els.fixout.innerHTML.match(/download="([^"]+)" href="([^"]+)"/);
  return m ? { name: m[1], bytes: Buffer.from(await resolveObjectURL(m[2]).arrayBuffer()) } : null;
};

function cli(file, xy) {
  const out = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "u1skew-")), "out.gcode");
  const r = spawnSync(process.env.PYTHON || "python", ["-m", "u1skew", "fix", "--xy", xy, "-o", out, file], { cwd: root, encoding: "utf8" });
  return { status: r.status, summary: r.stderr.trim().split(/\r?\n/)[0], bytes: r.status === 0 ? fs.readFileSync(out) : null };
}

(async () => {
  const square = path.join(root, "bench", "skew_square_100_u1.gcode");
  const arcfit = path.join(root, "bench", "twohead", "arcfit.gcode");

  await dropFile(square);
  eq("no factor yet: asks for one", /Type a factor first/.test(els.fixout.innerHTML), true);

  // readings typed in the calc part carry over to the factor box
  type("ac", "141.18"); type("bd", "140.48"); type("ad", "99.58");
  eq("factor box filled from readings", els.xy.value, "0.00497056");
  await dropFile(square);
  let got = await saved();
  let want = cli(square, "0.00497056");
  eq("square: save name", got && got.name, "skew_square_100_u1_u1skew.gcode");
  eq("square: bytes same as CLI", got && got.bytes.equals(want.bytes), true);
  eq("square: summary same as CLI", els.fixout.innerHTML.match(/<pre>([^<]*)<\/pre>/)[1].replace(/&#62;/g, ">"), want.summary);
  console.log("     ", want.summary, `(${want.bytes.length} bytes)`);

  type("xy", "-0.0038");
  await els.file.l.change({ target: { files: [fileOf(arcfit)] } });
  got = await saved();
  want = cli(arcfit, "-0.0038");
  eq("arcfit via file picker: bytes same as CLI", got && got.bytes.equals(want.bytes), true);
  eq("arcfit: summary same as CLI", els.fixout.innerHTML.match(/<pre>([^<]*)<\/pre>/)[1].replace(/&#62;/g, ">"), want.summary);
  console.log("     ", want.summary, `(${want.bytes.length} bytes)`);

  // feeding the corrected file back in must be refused, as the CLI does
  const again = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "u1skew-")), "again.gcode");
  fs.writeFileSync(again, got.bytes);
  await dropFile(again);
  eq("already corrected: refused", /refusing to apply twice/.test(els.fixout.innerHTML), true);
  eq("already corrected: CLI exit 2", cli(again, "-0.0038").status, 2);

  type("xy", "0.2");
  await dropFile(square);
  eq("angle typed as factor: refused", /takes the factor, not the angle/.test(els.fixout.innerHTML), true);

  // X5 at Y260 lands at X-2.8 with this factor; both must refuse
  const edge = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "u1skew-")), "edge.gcode");
  fs.writeFileSync(edge, ["G28", "G90", "G1 X5 Y260 Z0.2", ""].join("\n"));
  type("xy", "0.03");
  await dropFile(edge);
  eq("off the bed: page refuses", /1 moves would leave the bed/.test(els.fixout.innerHTML), true);
  eq("off the bed: CLI exit 3", cli(edge, "0.03").status, 3);

  const bad = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "u1skew-")), "latin1.gcode");
  fs.writeFileSync(bad, Buffer.from([0x47, 0x31, 0x20, 0x58, 0x31, 0x20, 0x3b, 0xe9, 0x0a]));
  type("xy", "0.005");
  await dropFile(bad);
  eq("not UTF-8: refused", /not UTF-8 text/.test(els.fixout.innerHTML), true);

  const pack = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "u1skew-")), "plate.gcode.3mf");
  fs.writeFileSync(pack, Buffer.from([0x50, 0x4b, 3, 4, 20, 0, 0, 0, 8, 0]));
  await dropFile(pack);
  eq("3mf package: told to export G-code", /use Export G-code/.test(els.fixout.innerHTML), true);

  // a Save link made with one factor must go when the factor changes
  await dropFile(square);
  eq("link shown", /download=/.test(els.fixout.innerHTML), true);
  type("xy", "-0.005");
  eq("factor changed: old link gone", els.fixout.innerHTML, "");
  await dropFile(square);
  type("ad", "99.6");
  eq("reading changed: old link gone", els.fixout.innerHTML, "");

  // new readings replace a factor typed earlier
  type("ac", "140.4"); type("bd", "142.5"); type("ad", "99.8");
  eq("readings win over typed factor", els.xy.value, "-0.01484720");
  type("xy", "0.005");

  els.demo.l.click();
  eq("typed factor survives the demo button", els.xy.value, "0.005");
})();
