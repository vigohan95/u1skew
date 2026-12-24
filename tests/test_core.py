import math
import re

import pytest

from u1skew.core import Bounds, Skew, SkewError, correct_text
from u1skew.measure import factor_from_angle, skew_factor


# --- an independent, minimal printer model used as the oracle -------------
def simulate(text):
    """Return the machine XYZ (and absolute E) after every motion line.

    Supports what the tests emit: G90/G91, M82/M83, G92, G0/G1 and G2/G3
    (arcs are recorded only by their end point).
    """
    absolute, abs_extrude = True, True  # two flags, as in Klipper's gcode_move.py
    pos = {"X": 0.0, "Y": 0.0, "Z": 0.0}
    off = {"X": 0.0, "Y": 0.0, "Z": 0.0}
    e = 0.0
    trace = []
    for raw in text.splitlines():
        line = raw.split(";")[0].strip()
        if not line:
            continue
        words = dict((w[0].upper(), float(w[1:])) for w in line.split()[1:])
        code = line.split()[0].upper()
        if code == "G90":
            absolute = True
        elif code == "G91":
            absolute = False
        elif code == "M82":
            abs_extrude = True
        elif code == "M83":
            abs_extrude = False
        elif code == "G92":
            for a in "XYZ":
                if a in words:
                    off[a] = pos[a] + off[a] - words[a]
                    pos[a] = words[a]
            if "E" in words:
                e = words["E"]
        elif code in ("G0", "G1", "G2", "G3"):
            for a in "XYZ":
                if a in words:
                    pos[a] = words[a] if absolute else pos[a] + words[a]
            if "E" in words:
                e = words["E"] if (absolute and abs_extrude) else e + words["E"]
            trace.append((pos["X"] + off["X"], pos["Y"] + off["Y"], pos["Z"] + off["Z"], e))
    return trace


def skewed(p, s):
    return s.apply(p[0], p[1], p[2])


SQUARE = """G90
M83
G1 X0 Y0 Z0.2 F3000
G1 X100 E5
G1 Y100 E5
G1 X0 E5
G1 Y0 E5
"""


def test_y_only_moves_get_x_written_and_square_closes():
    s = Skew(xy=0.01)
    out, rep = correct_text(SQUARE, s)
    before, after = simulate(SQUARE), simulate(out)
    assert len(before) == len(after)
    for b, a in zip(before, after):
        exp = skewed(b, s)
        assert a[0] == pytest.approx(exp[0], abs=1e-3)
        assert a[1] == pytest.approx(exp[1], abs=1e-3)
    # closes: last point equals first
    assert after[-1][:2] == pytest.approx(after[0][:2], abs=1e-9)
    # the "G1 Y100" line must now carry X99
    assert "G1 X99 Y100 E5" in out
    assert rep.moves_xy_added == 4  # every square side names only one axis


def test_extrusion_and_feedrate_preserved():
    out, _ = correct_text(SQUARE, Skew(xy=0.01))
    assert re.findall(r"E[-\d.]+", out) == re.findall(r"E[-\d.]+", SQUARE)
    assert "F3000" in out


def test_identity_is_noop_apart_from_marker():
    out, rep = correct_text(SQUARE, Skew())
    assert out.split("\n", 1)[1] == SQUARE
    assert rep.lines_changed == 0


def test_refuses_to_apply_twice():
    out, _ = correct_text(SQUARE, Skew(xy=0.01))
    with pytest.raises(SkewError):
        correct_text(out, Skew(xy=0.01))


def test_relative_xy_mode():
    src = "G90\nG1 X10 Y10\nG91\nG1 X20\nG1 Y30\nG1 X-5 Y-5\nG90\nG1 X50 Y50\n"
    s = Skew(xy=-0.02)
    out, _ = correct_text(src, s)
    for b, a in zip(simulate(src), simulate(out)):
        exp = skewed(b, s)
        assert a[:2] == pytest.approx(exp[:2], abs=2e-3)


def test_relative_mode_does_not_accumulate_rounding_drift():
    lines = ["G90", "G1 X10 Y10", "G91"] + ["G1 Y0.0333"] * 3000 + ["G90"]
    src = "\n".join(lines) + "\n"
    s = Skew(xy=0.0123)
    out, _ = correct_text(src, s)
    a, b = simulate(out)[-1], skewed(simulate(src)[-1], s)
    assert a[0] == pytest.approx(b[0], abs=1e-3)
    assert a[1] == pytest.approx(b[1], abs=1e-3)


def test_g92_offsets_are_tracked():
    src = "G90\nG1 X100 Y100\nG92 X0 Y0\nG1 X10 Y10\nG1 Y50\nG92 X100 Y100\nG1 X120\n"
    s = Skew(xy=0.01)
    out, _ = correct_text(src, s)
    for b, a in zip(simulate(src), simulate(out)):
        exp = skewed(b, s)
        assert a[:2] == pytest.approx(exp[:2], abs=1e-3)


def test_g10_and_g17_are_not_mistaken_for_moves():
    src = "G90\nG1 X10 Y10\nG10\nG17\nG11\nG1 Y20\n"
    out, _ = correct_text(src, Skew(xy=0.01))
    assert "\nG10\n" in out and "\nG17\n" in out and "\nG11\n" in out


def test_macros_and_comments_pass_through():
    src = ("G90\nG1 X10 Y10 ; travel\nSET_PRINT_STATS_INFO CURRENT_LAYER=2\n"
           "M117 hello X5\n;LAYER_CHANGE\nG1 Y20 E1.5 ; inner wall\n")
    out, _ = correct_text(src, Skew(xy=0.01))
    for keep in ["SET_PRINT_STATS_INFO CURRENT_LAYER=2", "M117 hello X5", ";LAYER_CHANGE"]:
        assert keep in out
    assert "G1 X9.8 Y20 E1.5 ; inner wall" in out


def _arc_points(out):
    pts = []
    for line in out.splitlines():
        m = re.match(r"G1 X([-\d.]+) Y([-\d.]+)", line)
        if m:
            pts.append((float(m.group(1)), float(m.group(2))))
    return pts


@pytest.mark.parametrize("code,ij,end", [
    ("G2", "I10 J0", "X120 Y100"),      # half circle, clockwise over the top
    ("G3", "I10 J0", "X120 Y100"),      # half circle underneath
    ("G3", "I10 J0", "X100 Y100"),      # full circle
    ("G2", "R10", "X110 Y110"),         # quarter, R form
])
def test_arcs_are_flattened_onto_the_skewed_curve(code, ij, end):
    s = Skew(xy=0.02)
    src = f"G90\nM83\nG1 X100 Y100 Z0.3\n{code} {end} {ij} E3\n"
    out, rep = correct_text(src, s, chord_tol=0.002)
    assert rep.arcs_flattened == 1
    assert not re.search(r"^G[23] ", out, re.M)
    pts = _arc_points(out)[1:]  # drop the lead-in move
    # every vertex lies on the skewed image of the circle
    # all four cases share the centre (110, 100); for the R case that is
    # the short clockwise arc from (100,100) to (110,110)
    cx, cy = 110.0, 100.0
    inv = lambda x, y: (x + y * s.xy, y)  # undo the shear
    for x, y in pts:
        ux, uy = inv(x, y)
        assert math.hypot(ux - cx, uy - cy) == pytest.approx(10.0, abs=2e-3)
    # end point is exact
    ex, ey = (float(v[1:]) for v in end.split())
    assert pts[-1] == pytest.approx(s.apply(ex, ey, 0.3)[:2], abs=1e-3)
    # extrusion is preserved in total
    es = [float(v) for v in re.findall(r"E([-\d.]+)", out)]
    assert sum(es) == pytest.approx(3.0, abs=1e-5)


def test_arc_direction_matters():
    s = Skew(xy=0.0)
    s2 = Skew(xy=1e-9)
    src_cw = "G90\nG1 X100 Y100\nG2 X120 Y100 I10 J0\n"
    src_ccw = "G90\nG1 X100 Y100\nG3 X120 Y100 I10 J0\n"
    up = [p[1] for p in _arc_points(correct_text(src_cw, s2)[0])[1:-1]]
    down = [p[1] for p in _arc_points(correct_text(src_ccw, s2)[0])[1:-1]]
    assert min(up) > 100 and max(down) < 100
    assert correct_text(src_cw, s)[1].arcs_flattened == 0  # identity leaves arcs alone


def test_arc_absolute_e():
    src = "G90\nM82\nG92 E10\nG1 X100 Y100\nG2 X120 Y100 I10 J0 E14\nG1 X130 E15\n"
    out, _ = correct_text(src, Skew(xy=0.01))
    trace = simulate(out)
    assert trace[-2][3] == pytest.approx(14.0, abs=1e-6)
    assert trace[-1][3] == pytest.approx(15.0, abs=1e-6)
    es = [float(v) for v in re.findall(r"E([-\d.]+)", out.split("flattened")[1])]
    assert es == sorted(es)  # monotonic, no back-extrusion


def test_xz_yz_like_klipper():
    s = Skew(xy=0.01, xz=0.002, yz=-0.003)
    src = "G90\nG1 X10 Y10 Z0.2\nG1 Z50\nG1 X100 Y100 Z100\n"
    out, _ = correct_text(src, s)
    for b, a in zip(simulate(src), simulate(out)):
        assert a[:3] == pytest.approx(skewed(b, s), abs=1e-3)


def test_bounds_violations_reported():
    src = "G90\nG1 X1 Y260\n"
    _, rep = correct_text(src, Skew(xy=0.01), bounds=Bounds())
    assert rep.out_of_bounds and rep.out_of_bounds[0][0] == 2


def test_unknown_position_after_home_is_left_alone():
    src = "G28\nG1 Z5\nG1 Y20\nG1 X10 Y20\nG1 Y30\n"
    out, rep = correct_text(src, Skew(xy=0.01))
    assert "\nG1 Y20\n" in out  # X unknown here: untouched, warned
    assert rep.warnings
    assert "G1 X9.8 Y20" in out and "G1 X9.7 Y30" in out


# --- measurement helpers ---------------------------------------------------
@pytest.mark.parametrize("f", [0.0, 0.004, -0.0075, 0.02])
def test_skew_factor_recovers_printed_parallelogram(f):
    # An uncorrected printer draws commanded (x, y) at (x + f*y, y).
    L = 100.0
    A, C = (0.0, 0.0), (L + f * L, L)
    B, D = (L, 0.0), (f * L, L)
    ac = math.dist(A, C)
    bd = math.dist(B, D)
    ad = math.dist(A, D)
    assert skew_factor(ac, bd, ad) == pytest.approx(f, abs=1e-9)
    # and correcting with that factor squares the part
    s = Skew(xy=f)
    cx, cy, _ = s.apply(L, L, 0)
    printed = (cx + f * cy, cy)
    assert printed == pytest.approx((L, L), abs=1e-9)


def test_factor_from_angle():
    assert factor_from_angle(0.5) == pytest.approx(math.tan(math.radians(0.5)))


# --- Snapmaker U1 macros / tool changes ------------------------------------
def test_toolchange_and_macros_forget_xy():
    # T1 docks/undocks the head; MOVE_TO_* parks it. A partial move after
    # either must not be "completed" with a stale Y.
    for macro in ("T1", "MOVE_TO_DISCARD_FILAMENT_POSITION", "TIMELAPSE_TAKE_FRAME"):
        src = f"G90\nG1 X10 Y20\n{macro}\nG1 X50\nG1 X60 Y20\n"
        out, rep = correct_text(src, Skew(xy=0.01))
        assert "\nG1 X50\n" in out, macro
        assert any("unknown" in w for w in rep.warnings)
        assert "G1 X59.8 Y20" in out


def test_non_motion_macros_keep_position():
    src = ("G90\nG1 X10 Y20\nSET_PRINT_STATS_INFO CURRENT_LAYER=1\n"
           "EXCLUDE_OBJECT_START NAME=a\nM106 S255\nM104 S200 T1\nG1 X50\n")
    out, rep = correct_text(src, Skew(xy=0.01))
    assert "\nG1 X49.8\n" in out  # Y unchanged, so only X is rewritten
    assert not rep.warnings


def test_relative_move_after_macro_passes_through():
    # Orca's by-object end G-code: G91 / G1 X2 Y2 Z1 right after a macro.
    src = "G90\nG1 X10 Y20 Z1\nT0\nG91\nG1 X2 Y2 Z1 F24000\nG90\nG1 X30 Y30\n"
    out, rep = correct_text(src, Skew(xy=0.01))
    assert "\nG1 X2 Y2 Z1 F24000\n" in out
    assert "G1 X29.7 Y30" in out


def test_orca_spiral_zhop_helix():
    # Orca's spiral lift: full-turn helix, I/J only, P1.
    src = "G90\nG1 X100 Y100 Z.45\nG3 Z.65 I-.219 J-1.197 P1  F30000\nG1 X120 Y100\n"
    out, rep = correct_text(src, Skew(xy=0.01))
    assert rep.arcs_flattened == 1 and not rep.warnings
    pts = [l for l in out.splitlines() if l.startswith("G1 X")]
    # helix returns to its start XY, at the new Z
    assert pts[-2].startswith("G1 X99 Y100 Z0.65")
    with pytest.raises(SkewError):
        correct_text(src.replace("P1", "P2"), Skew(xy=0.01))


def test_z_only_moves_need_no_xy():
    src = "G28\nG90\nG1 Z5 F600\nG1 Z.2\nG1 X10 Y10\n"
    out, rep = correct_text(src, Skew(xy=0.01))
    assert not rep.warnings
    assert "\nG1 Z5 F600\n" in out and "G1 X9.9 Y10" in out


def test_cli_dry_run_writes_nothing(tmp_path, capsys):
    from u1skew.cli import main

    src = "G90\nM83\nG1 X10 Y10 F3000\nG1 Y100 E1\n"
    f = tmp_path / "a.gcode"
    f.write_text(src, encoding="utf-8")
    assert main(["fix", "--xy", "0.01", "--dry-run", str(f)]) == 0
    assert f.read_text(encoding="utf-8") == src
    assert "dry run" in capsys.readouterr().err
    assert main(["fix", "--xy", "0.01", str(f)]) == 0
    assert f.read_text(encoding="utf-8") != src


def test_cli_dry_run_still_reports_out_of_bounds(tmp_path):
    from u1skew.cli import main

    src = "G90\nM83\nG1 X1 Y1 F3000\nG1 Y200 E1\n"
    f = tmp_path / "b.gcode"
    f.write_text(src, encoding="utf-8")
    assert main(["fix", "--xy", "0.01", "--dry-run", str(f)]) == 3
    assert f.read_text(encoding="utf-8") == src


def test_m83_survives_g90_on_arcs():
    # U1 start G-code sends M83 and later G90; Klipper keeps E relative.
    src = "M83\nG90\nG1 X100 Y100 Z0.3\nG3 X120 Y100 I10 J0 E3\nG1 X130 E1\n"
    out, _ = correct_text(src, Skew(xy=0.005))
    es = [float(w[1:]) for l in out.splitlines() if l.startswith("G1")
          for w in l.split(";")[0].split() if w.startswith("E")]
    assert abs(sum(es) - 4.0) < 1e-3
    assert max(es) < 3.0


def test_restore_gcode_state_brings_back_relative_e():
    src = ("M83\nG90\nG1 X100 Y100 Z0.3\nSAVE_GCODE_STATE NAME=s\nM82\nG92 E0\n"
           "RESTORE_GCODE_STATE NAME=s\nG1 X100 Y100\nG3 X120 Y100 I10 J0 E3\n")
    out, _ = correct_text(src, Skew(xy=0.005))
    es = [float(w[1:]) for l in out.splitlines() if l.startswith("G1")
          for w in l.split(";")[0].split() if w.startswith("E")]
    assert abs(sum(es) - 3.0) < 1e-3


def test_absolute_e_arc_after_tool_change_is_refused():
    src = "M82\nG90\nG92 E0\nG1 X100 Y100 Z0.3 E5\nT1\nG1 X100 Y100\nG3 X120 Y100 I10 J0 E8\n"
    with pytest.raises(SkewError):
        correct_text(src, Skew(xy=0.005))


@pytest.mark.parametrize("ac,bd,ad", [(100, 100, 300), (100, 300, 300)])
def test_skew_factor_rejects_impossible_readings(ac, bd, ad):
    with pytest.raises(ValueError, match="not a parallelogram"):
        skew_factor(ac, bd, ad)


def test_calc_reports_bad_readings_without_traceback(capsys):
    from u1skew.cli import main
    assert main(["calc", "--ac", "100", "--bd", "100", "--ad", "300"]) == 2
    assert "not a parallelogram" in capsys.readouterr().err


def test_skew_factor_rejects_collinear_readings():
    # AC = AB + AD: the "square" is a straight line
    with pytest.raises(ValueError, match="not a parallelogram"):
        skew_factor(150, 50, 100)


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
def test_skew_factor_rejects_non_finite(bad):
    with pytest.raises(ValueError, match="positive numbers"):
        skew_factor(bad, 141.4, 100)


@pytest.mark.parametrize("deg", ["nan", "inf", "-inf", "90", "-90", "135"])
def test_calc_rejects_bad_angle(deg, capsys):
    from u1skew.cli import main
    assert main(["calc", f"--angle={deg}"]) == 2
    out = capsys.readouterr()
    assert "angle must be between" in out.err
    assert out.out == ""


def test_calc_angle_still_works(capsys):
    from u1skew.cli import main
    assert main(["calc", "--angle", "0.2"]) == 0
    assert "factor 0.00349067" in capsys.readouterr().out


def test_calc_page_input_order():
    import shutil
    import subprocess
    from pathlib import Path

    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    root = Path(__file__).resolve().parent.parent
    r = subprocess.run([node, str(root / "tests" / "calc_page.js"), str(root / "docs" / "index.html")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


def test_factor_matches_klipper_run():
    # Values printed by Klipper's own calc_skew_factor (53acdfd) in bench/KLIPPER_CHECK.md.
    for (ac, bd, ad), want in [((141.18, 140.48, 99.58), 0.004970563),
                               ((141.15, 141.69, 100.00), -0.003818427),
                               ((143.87, 138.93, 100.00), 0.034947014),
                               ((147.46, 135.12, 100.00), 0.087504970)]:
        assert abs(skew_factor(ac, bd, ad) - want) < 1e-9


def test_cli_refuses_a_3mf_package(tmp_path):
    from u1skew.cli import main

    f = tmp_path / "plate.gcode.3mf"
    data = bytes([0x50, 0x4B, 3, 4, 20, 0, 0, 0, 8, 0, 0xFF, 0xFE])
    f.write_bytes(data)
    assert main(["fix", "--xy", "0.01", str(f)]) == 2
    assert f.read_bytes() == data
