// Port of u1skew/core.py, kept line for line so the two can be diffed by eye.
// bench/js_parity.js runs both on the same files and compares the output.
//
// Known difference: Python's \d and float() accept non-ASCII digits, this
// file only ASCII ones. A move written with such digits is left unchanged here.
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.u1skew = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  const AXES = ["X", "Y", "Z"];
  const MARKER = "; u1skew applied";

  // JS \s, trim() and \w are not Python's: \s has U+FEFF and lacks
  // U+001C-1F and U+0085, \w is ASCII only. Spelled out to match str/re.
  const WS = "\\t\\n\\v\\f\\r\\x1c-\\x1f \\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000";
  const W = "[\\p{L}\\p{N}_]";
  const END = "(?!" + W + ")";
  const WS_RUN = new RegExp("[" + WS + "]+", "g");
  const STRIP = new RegExp("^[" + WS + "]+|[" + WS + "]+$", "g");
  const EOL = /\r\n|[\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029]/g;

  const WORD = new RegExp("([A-Za-z])[" + WS + "]*([-+]?(?:[0-9]+\\.?[0-9]*|\\.[0-9]+))", "g");

  const NO_XY_MOTION = new RegExp(
    "^(?:M(?:73|82|83|84|104|105|106|107|109|117|118|140|190|191|201|202|203|204|205|220|221|400|900)" +
    "|G(?:4|17|18|19|21|90|91|92)|EXCLUDE_OBJECT" + W + "*|SET_" + W + "+|M486|RESPOND|SAVE_" + W + "+)" + END,
    "iu"
  );
  const GCODE_STATE = new RegExp("^(SAVE|RESTORE)_GCODE_STATE" + END + "(.*)", "iu");
  const STATE_NAME = new RegExp("NAME=([^" + WS + "]+)", "iu");

  class SkewError extends Error {}

  const strip = (s) => s.replace(STRIP, "");

  function splitLines(text) {
    const out = [];
    let i = 0;
    EOL.lastIndex = 0;
    while (EOL.exec(text)) {
      out.push(text.slice(i, EOL.lastIndex));
      i = EOL.lastIndex;
    }
    if (i < text.length) out.push(text.slice(i));
    return out;
  }

  // f"{v:.{d}f}". toFixed breaks an exact tie away from zero, Python goes to
  // even. v is a tie at d decimals exactly when v * 2^(d+1) is an odd integer.
  function pyFixed(v, d) {
    if (Object.is(v, -0)) return "-" + (0).toFixed(d);
    // toFixed switches to exponent form at 1e21; a double that large is an integer
    if (Math.abs(v) >= 1e21) return (v < 0 ? "-" : "") + BigInt(Math.abs(v)) + (d ? "." + "0".repeat(d) : "");
    const s = v.toFixed(d);
    const k = v * 2 ** (d + 1);
    if (!Number.isInteger(k) || k % 2 === 0) return s;
    const neg = s[0] === "-";
    const digits = (neg ? s.slice(1) : s).replace(".", "");
    if ((digits.charCodeAt(digits.length - 1) - 48) % 2 === 0) return s;
    const n = (BigInt(digits) - 1n).toString().padStart(d + 1, "0");
    return (neg ? "-" : "") + (d ? n.slice(0, -d) + "." + n.slice(-d) : n);
  }

  const pyRound = (v, d) => Number(pyFixed(v, d));

  // f"{v:.{p}g}"
  function pyG(v, p) {
    if (Number.isNaN(v)) return "nan";
    if (!Number.isFinite(v)) return v < 0 ? "-inf" : "inf";
    if (v === 0) return Object.is(v, -0) ? "-0" : "0";
    let [mant, exp] = Math.abs(v).toExponential(p - 1).split("e");
    let digits = mant.replace(".", "");
    // toExponential rounds an exact tie up, Python to even: when the digit
    // before the tie is even the answer is the plain truncation
    const [longMant, longExp] = Math.abs(v).toExponential(Math.min(100, p + 40)).split("e");
    const long = longMant.replace(".", "");
    if (/^50*$/.test(long.slice(p)) && (long.charCodeAt(p - 1) - 48) % 2 === 0) {
      digits = long.slice(0, p);
      exp = longExp;
    }
    const x = Number(exp);
    let s;
    if (x < -4 || x >= p) {
      const frac = digits.slice(1).replace(/0+$/, "");
      s = digits[0] + (frac ? "." + frac : "") + "e" + (x < 0 ? "-" : "+") + String(Math.abs(x)).padStart(2, "0");
    } else if (x >= 0) {
      const frac = digits.slice(x + 1).replace(/0+$/, "");
      s = digits.slice(0, x + 1) + (frac ? "." + frac : "");
    } else {
      s = "0." + "0".repeat(-x - 1) + digits.replace(/0+$/, "");
    }
    return (v < 0 ? "-" : "") + s;
  }

  class Skew {
    constructor(xy = 0.0, xz = 0.0, yz = 0.0) {
      this.xy = xy;
      this.xz = xz;
      this.yz = yz;
    }
    apply(x, y, z) {
      return [x - y * this.xy - z * (this.xz - this.xy * this.yz), y - z * this.yz, z];
    }
    get isIdentity() {
      return this.xy === 0 && this.xz === 0 && this.yz === 0;
    }
    get usesZ() {
      return this.xz !== 0 || this.yz !== 0;
    }
  }

  class Bounds {
    constructor(xMin = 0.0, xMax = 270.0, yMin = 0.0, yMax = 270.0) {
      this.xMin = xMin;
      this.xMax = xMax;
      this.yMin = yMin;
      this.yMax = yMax;
    }
    contains(x, y, tol = 1e-6) {
      return this.xMin - tol <= x && x <= this.xMax + tol && this.yMin - tol <= y && y <= this.yMax + tol;
    }
  }

  function newReport(linesIn) {
    return {
      lines_in: linesIn,
      lines_changed: 0,
      moves_xy_added: 0,
      arcs_flattened: 0,
      arc_segments: 0,
      max_shift: 0.0,
      out_of_bounds: [],
      warnings: [],
    };
  }

  class Cmd {
    constructor(letter, number, params, comment, raw) {
      this.letter = letter;
      this.number = number;
      this.params = params;
      this.comment = comment;
      this.raw = raw;
    }
    get code() {
      return this.number ? this.letter + Math.trunc(Number(this.number)) : "";
    }
    get(letter) {
      for (const [k, v] of this.params) if (k === letter) return Number(v);
      return null;
    }
  }

  function parse(line) {
    const semi = line.indexOf(";");
    const comment = semi < 0 ? "" : line.slice(semi);
    const body = strip(semi < 0 ? line : line.slice(0, semi));
    if (!body) return null;
    const words = [...body.matchAll(WORD)];
    if (!words.length) return null;
    let rebuilt = "";
    for (const w of words) rebuilt += w[1] + w[2];
    if (rebuilt.toUpperCase() !== body.replace(WS_RUN, "").toUpperCase()) return null;
    const params = words.slice(1).map((w) => [w[1].toUpperCase(), w[2]]);
    return new Cmd(words[0][1].toUpperCase(), words[0][2], params, comment, line);
  }

  function fmt(v, digits) {
    const s = pyFixed(v, digits).replace(/0+$/, "").replace(/\.+$/, "");
    return s === "-0" || s === "" ? "0" : s;
  }

  class Corrector {
    constructor(skew, { bounds = null, chordTol = 0.005, xyzDigits = 3, eDigits = 5 } = {}) {
      this.skew = skew;
      this.bounds = bounds;
      this.chordTol = chordTol;
      this.xyzDigits = xyzDigits;
      this.eDigits = eDigits;
    }

    run(lines) {
      for (const ln of lines.slice(0, 200)) {
        if (ln.startsWith(MARKER)) throw new SkewError("file already skew-corrected by u1skew; refusing to apply twice");
      }
      const rep = newReport(lines.length);
      this.resetState();
      const out = [`${MARKER}: xy=${pyG(this.skew.xy, 8)} xz=${pyG(this.skew.xz, 8)} yz=${pyG(this.skew.yz, 8)}\n`];
      for (let i = 0; i < lines.length; i++) {
        const line = lines[i];
        const made = this.line(line, i + 1, rep);
        if (made.length !== 1 || made[0] !== line) rep.lines_changed += 1;
        for (const m of made) out.push(m);
      }
      return [out, rep];
    }

    resetState() {
      this.absXyz = true;
      this.absExtrude = true;
      this.savedState = new Map();
      this.modeUnknown = false;
      this.pos = { X: null, Y: null, Z: null };
      this.e = 0.0;
      this.inOff = { X: 0.0, Y: 0.0, Z: 0.0 };
      this.outOff = { X: 0.0, Y: 0.0, Z: 0.0 };
      this.outPos = { X: null, Y: null, Z: null };
      this.plane = 17;
    }

    gcodeState(body) {
      const m = GCODE_STATE.exec(body);
      if (!m) return;
      const nm = STATE_NAME.exec(m[2]);
      const name = nm ? nm[1].toLowerCase() : "default";
      if (m[1].toUpperCase() === "SAVE") {
        this.savedState.set(name, [this.absXyz, this.absExtrude]);
      } else if (this.savedState.has(name)) {
        [this.absXyz, this.absExtrude] = this.savedState.get(name);
      } else {
        this.modeUnknown = true;
      }
    }

    nextE(e) {
      if (this.absE) return e;
      return this.e === null ? null : this.e + e;
    }

    get absE() {
      return this.absXyz && this.absExtrude;
    }

    forgetXY() {
      for (const a of ["X", "Y"]) {
        this.pos[a] = null;
        this.outPos[a] = null;
      }
    }

    machine(logical) {
      return { X: logical.X + this.inOff.X, Y: logical.Y + this.inOff.Y, Z: logical.Z + this.inOff.Z };
    }

    skewedOut(logical) {
      const m = this.machine(logical);
      const [sx, sy, sz] = this.skew.apply(m.X, m.Y, m.Z);
      return { X: sx - this.outOff.X, Y: sy - this.outOff.Y, Z: sz - this.outOff.Z };
    }

    line(line, no, rep) {
      const cmd = parse(line);
      if (cmd === null || (cmd.letter !== "G" && cmd.letter !== "M")) {
        const semi = line.indexOf(";");
        const body = strip(semi < 0 ? line : line.slice(0, semi));
        this.gcodeState(body);
        if (body && !NO_XY_MOTION.test(body)) {
          this.forgetXY();
          this.e = null;
        }
        return [line];
      }
      const code = cmd.code;
      // Python dies here on int(float("9" * 400)); don't write a file it would not
      if (code.endsWith("Infinity")) throw new SkewError(`line ${no}: command number out of range`);
      if (code === "G90") {
        this.absXyz = true;
        return [line];
      }
      if (code === "G91") {
        this.absXyz = false;
        return [line];
      }
      if (code === "M82") {
        this.absExtrude = true;
        this.modeUnknown = false;
        return [line];
      }
      if (code === "M83") {
        this.absExtrude = false;
        this.modeUnknown = false;
        return [line];
      }
      if (code === "G17" || code === "G18" || code === "G19") {
        this.plane = Number(code.slice(1));
        return [line];
      }
      if (code === "G28") {
        let homed = AXES.filter((a) => cmd.get(a) !== null);
        if (!homed.length) homed = AXES;
        for (const a of homed) {
          this.pos[a] = null;
          this.outPos[a] = null;
          this.inOff[a] = 0.0;
          this.outOff[a] = 0.0;
        }
        return [line];
      }
      if (code === "G92") return this.g92(cmd, line);
      if (code === "G0" || code === "G1") return this.g1(cmd, line, no, rep);
      if (code === "G2" || code === "G3") return this.arc(cmd, line, no, rep);
      return [line];
    }

    g92(cmd, line) {
      if (!cmd.params.length) {
        for (const a of AXES) cmd.params.push([a, "0"]);
        cmd.params.push(["E", "0"]);
      }
      for (const a of AXES) {
        const v = cmd.get(a);
        if (v === null) continue;
        if (this.pos[a] === null) throw new SkewError(`G92 ${a} with unknown position; cannot track offsets`);
        const machineIn = this.pos[a] + this.inOff[a];
        this.inOff[a] = machineIn - v;
        this.pos[a] = v;
        if (this.outPos[a] !== null) {
          const machineOut = this.outPos[a] + this.outOff[a];
          this.outOff[a] = machineOut - v;
          this.outPos[a] = v;
        }
      }
      if (cmd.get("E") !== null) this.e = cmd.get("E");
      return [line];
    }

    target(cmd) {
      const tgt = {};
      for (const a of AXES) {
        const v = cmd.get(a);
        if (v === null) {
          tgt[a] = this.pos[a];
        } else if (this.absXyz) {
          tgt[a] = v;
        } else {
          if (this.pos[a] === null) throw new SkewError(`relative ${a} move from unknown position`);
          tgt[a] = this.pos[a] + v;
        }
      }
      return tgt;
    }

    // params is a Map: like a Python dict, a repeated word keeps its first
    // position and its last value.
    emitMove(word, out, params, comment, forceXY, rep, no) {
      const written = new Map();
      for (const a of AXES) {
        if (out[a] === null || out[a] === undefined) continue;
        const rounded = pyRound(out[a], this.xyzDigits);
        const changed = this.outPos[a] === null || Math.abs(rounded - this.outPos[a]) > 0;
        if (params.has(a) || (forceXY && a !== "Z" && changed)) written.set(a, rounded);
      }
      const parts = [word];
      for (const a of AXES) {
        if (!written.has(a)) continue;
        const v = this.absXyz ? written.get(a) : written.get(a) - (this.outPos[a] || 0.0);
        parts.push(a + fmt(v, this.xyzDigits));
      }
      for (const [k, v] of params) {
        if (AXES.includes(k)) continue;
        parts.push(k + v);
      }
      for (const [a, v] of written) this.outPos[a] = v;
      if (this.bounds !== null && this.outPos.X !== null && this.outPos.Y !== null) {
        const mx = this.outPos.X + this.outOff.X;
        const my = this.outPos.Y + this.outOff.Y;
        if (!this.bounds.contains(mx, my)) rep.out_of_bounds.push([no, pyRound(mx, 3), pyRound(my, 3)]);
      }
      let text = parts.join(" ");
      if (comment) text += " " + strip(comment);
      return text + "\n";
    }

    g1(cmd, line, no, rep) {
      const hasXyz = AXES.some((a) => cmd.get(a) !== null);
      if (cmd.get("E") !== null) this.e = this.nextE(cmd.get("E"));
      if (!hasXyz) return [line];
      const d = this.xyzDigits;
      if (cmd.get("X") === null && cmd.get("Y") === null && !this.skew.usesZ) {
        const z = cmd.get("Z");
        if (this.absXyz) {
          this.pos.Z = z;
          this.outPos.Z = z === null ? null : pyRound(z + this.inOff.Z - this.outOff.Z, d);
        } else if (this.pos.Z !== null) {
          this.pos.Z += z;
          if (this.outPos.Z !== null) this.outPos.Z = pyRound(this.outPos.Z + z, d);
        }
        return [line];
      }
      if (!this.absXyz && AXES.some((a) => cmd.get(a) !== null && this.pos[a] === null)) {
        rep.warnings.push(`line ${no}: relative move from unknown position, line left unchanged`);
        for (const a of AXES) {
          const v = cmd.get(a);
          if (v !== null && this.pos[a] !== null) {
            this.pos[a] += v;
            if (this.outPos[a] !== null) this.outPos[a] = pyRound(this.outPos[a] + v, d);
          }
        }
        return [line];
      }
      const tgt = this.target(cmd);
      if (this.skew.isIdentity) {
        Object.assign(this.pos, tgt);
        for (const a of AXES) {
          if (tgt[a] !== null) this.outPos[a] = pyRound(tgt[a] - this.outOff[a] + this.inOff[a], d);
        }
        return [line];
      }
      const need = this.skew.usesZ ? ["X", "Y", "Z"] : ["X", "Y"];
      const missing = need.filter((a) => tgt[a] === null);
      if (missing.length) {
        rep.warnings.push(`line ${no}: position of ${missing.join("")} unknown, line left unchanged`);
        for (const a of AXES) if (tgt[a] !== null) this.pos[a] = tgt[a];
        for (const a of AXES) if (cmd.get(a) !== null) this.outPos[a] = null;
        return [line];
      }
      const calc = Object.assign({}, tgt);
      if (calc.Z === null) calc.Z = 0.0;
      const out = this.skewedOut(calc);
      const m = this.machine(calc);
      const shift = Math.hypot(out.X + this.outOff.X - m.X, out.Y + this.outOff.Y - m.Y);
      if (shift > rep.max_shift) rep.max_shift = shift;
      const params = new Map(cmd.params);
      if (!(params.has("X") && params.has("Y"))) rep.moves_xy_added += 1;
      if (tgt.Z === null) out.Z = null;
      for (const a of AXES) if (tgt[a] !== null) this.pos[a] = tgt[a];
      return [this.emitMove(cmd.letter + cmd.number, out, params, cmd.comment, true, rep, no)];
    }

    arc(cmd, line, no, rep) {
      if (this.skew.isIdentity) {
        const t = this.target(cmd);
        Object.assign(this.pos, t);
        if (cmd.get("E") !== null) this.e = this.nextE(cmd.get("E"));
        return [line];
      }
      if (this.plane !== 17) throw new SkewError(`line ${no}: arcs outside the XY plane (G${this.plane}) are not supported`);
      if (this.pos.X === null || this.pos.Y === null) throw new SkewError(`line ${no}: arc from unknown position`);
      const x0 = this.pos.X;
      const y0 = this.pos.Y;
      const z0 = this.pos.Z !== null ? this.pos.Z : 0.0;
      const tgt = this.target(cmd);
      const x1 = tgt.X;
      const y1 = tgt.Y;
      const z1 = tgt.Z !== null ? tgt.Z : z0;
      const cw = cmd.code === "G2";
      const turns = cmd.get("P");
      if (turns !== null && turns !== 1) {
        throw new SkewError(`line ${no}: arcs with P${pyG(turns, 6)} (multiple turns) are not supported`);
      }
      const i = cmd.get("I");
      const j = cmd.get("J");
      const r = cmd.get("R");
      let cx, cy;
      if (i !== null || j !== null) {
        cx = x0 + (i || 0.0);
        cy = y0 + (j || 0.0);
      } else if (r !== null) {
        [cx, cy] = centerFromR(x0, y0, x1, y1, r, cw);
      } else {
        throw new SkewError(`line ${no}: arc without I/J or R`);
      }
      const radius = Math.hypot(x0 - cx, y0 - cy);
      const a0 = Math.atan2(y0 - cy, x0 - cx);
      const a1 = Math.atan2(y1 - cy, x1 - cx);
      let sweep = a1 - a0;
      if (cw) {
        if (sweep >= -1e-12) sweep -= 2 * Math.PI;
      } else {
        if (sweep <= 1e-12) sweep += 2 * Math.PI;
      }
      if (Math.hypot(x1 - x0, y1 - y0) < 1e-9) sweep = cw ? -2 * Math.PI : 2 * Math.PI;
      const stretch = 1.0 + Math.abs(this.skew.xy);
      let n;
      if (radius * stretch <= this.chordTol) {
        n = 1;
      } else {
        const maxStep = 2 * Math.acos(Math.max(-1.0, 1 - this.chordTol / (radius * stretch)));
        n = Math.max(1, Math.ceil(Math.abs(sweep) / maxStep));
        // Python stops here with a ZeroDivisionError; a browser tab would spin forever
        if (!Number.isFinite(n)) throw new SkewError(`line ${no}: arc radius too large to flatten`);
      }
      const eWord = cmd.get("E");
      if (eWord !== null && this.modeUnknown) {
        throw new SkewError(`line ${no}: extruding arc after RESTORE_GCODE_STATE of a state saved outside this file`);
      }
      if (eWord !== null && this.absE && this.e === null) {
        throw new SkewError(
          `line ${no}: extruding arc in absolute E (M82) right after a tool change or macro; ` +
            "slice with relative E (M83) or turn arc fitting off"
        );
      }
      const eStart = this.e;
      const eTotal = eWord !== null ? (this.absE ? eWord - this.e : eWord) : 0.0;
      const skip = ["X", "Y", "Z", "I", "J", "R", "E", "P"];
      const params = new Map(cmd.params.filter(([k]) => !skip.includes(k)));
      rep.arcs_flattened += 1;
      rep.arc_segments += n;
      const lines = [`; u1skew: G${cw ? 2 : 3} flattened to ${n} segments\n`];
      let eEmitted = 0.0;
      for (let k = 1; k <= n; k++) {
        const t = k / n;
        let px, py, pz;
        if (k === n) {
          px = x1;
          py = y1;
          pz = z1;
        } else {
          const ang = a0 + sweep * t;
          px = cx + radius * Math.cos(ang);
          py = cy + radius * Math.sin(ang);
          pz = z0 + (z1 - z0) * t;
        }
        const segParams = k === 1 ? new Map(params) : new Map();
        if (eWord !== null) {
          if (this.absE) {
            segParams.set("E", fmt(eStart + eTotal * t, this.eDigits));
          } else {
            const target = pyRound(eTotal * t, this.eDigits);
            segParams.set("E", fmt(target - eEmitted, this.eDigits));
            eEmitted = target;
          }
        }
        const pt = { X: px, Y: py, Z: pz };
        const out = this.skewedOut(pt);
        const zKnown = this.pos.Z !== null || tgt.Z !== null;
        if (!zKnown) out.Z = null;
        this.pos.X = px;
        this.pos.Y = py;
        if (zKnown) this.pos.Z = pz;
        const seg = new Map([["X", ""], ["Y", ""]]);
        if (z1 !== z0) seg.set("Z", "");
        for (const [key, v] of segParams) seg.set(key, v);
        const m = this.machine(pt);
        const shift = Math.hypot(out.X + this.outOff.X - m.X, out.Y + this.outOff.Y - m.Y);
        if (shift > rep.max_shift) rep.max_shift = shift;
        lines.push(this.emitMove("G1", out, seg, k === n ? cmd.comment : "", true, rep, no));
      }
      if (eWord !== null) this.e = eStart === null ? null : eStart + eTotal;
      return lines;
    }
  }

  function centerFromR(x0, y0, x1, y1, r, cw) {
    const dx = x1 - x0;
    const dy = y1 - y0;
    const d = Math.hypot(dx, dy);
    if (d === 0 || d > 2 * Math.abs(r) + 1e-9) throw new SkewError("arc R form with impossible radius");
    const h = Math.sqrt(Math.max(0.0, r * r - (d / 2) ** 2));
    const mx = (x0 + x1) / 2;
    const my = (y0 + y1) / 2;
    const ux = -dy / d;
    const uy = dx / d;
    const sign = !cw === r > 0 ? 1.0 : -1.0;
    return [mx + sign * h * ux, my + sign * h * uy];
  }

  function correctText(text, skew, opts) {
    const [out, rep] = new Corrector(skew, opts).run(splitLines(text));
    return [out.join(""), rep];
  }

  // What `u1skew fix` does around correct_text: decode, refuse a file that
  // would leave the bed, build the one-line summary.
  function fixBytes(bytes, { xy = 0, xz = 0, yz = 0, bedX = 270, bedY = 270, chordTol = 0.005 } = {}) {
    if (bytes[0] === 0x50 && bytes[1] === 0x4b) {
      throw new SkewError("this looks like a .3mf or zip package, not plain G-code; use Export G-code in the slicer");
    }
    let text;
    try {
      // ignoreBOM keeps a leading U+FEFF in the text, as Python's utf-8 codec does
      text = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(bytes);
    } catch (e) {
      throw new SkewError("file is not UTF-8 text; if it is plain G-code in another encoding, use the Python command line");
    }
    const skew = new Skew(xy, xz, yz);
    const [out, rep] = correctText(text, skew, { bounds: new Bounds(0, bedX, 0, bedY), chordTol });
    if (rep.out_of_bounds.length) {
      const first = rep.out_of_bounds[0];
      throw new SkewError(
        `${rep.out_of_bounds.length} moves would leave the bed after correction ` +
          `(first: line ${first[0]} -> X${first[1]} Y${first[2]}); nothing written. ` +
          "Move the part toward the bed centre and slice again."
      );
    }
    const deg = Math.atan(skew.xy) * (180 / Math.PI);
    const degText = pyFixed(deg, 3);
    const summary =
      `u1skew: xy=${pyG(skew.xy, 6)} (${degText[0] === "-" ? "" : "+"}${degText} deg); ` +
      `${rep.lines_changed} lines changed, ${rep.moves_xy_added} moves got a missing X/Y, ` +
      `${rep.arcs_flattened} arcs -> ${rep.arc_segments} segments, max shift ${pyFixed(rep.max_shift, 3)} mm`;
    return { bytes: new TextEncoder().encode(out), report: rep, summary };
  }

  return { AXES, MARKER, SkewError, Skew, Bounds, Corrector, correctText, fixBytes, splitLines, pyFixed, pyRound, pyG };
});
