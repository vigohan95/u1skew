"""Render the plugin's template and load it with the U1 fork's skew_correction.py.

Klipper is GPLv3, so the module is fetched, not copied in:

    curl -o /tmp/skew_correction.py https://raw.githubusercontent.com/Snapmaker/u1-klipper/ec74215/klippy/extras/skew_correction.py
    python bespok3d/check_plugin.py /tmp/skew_correction.py
"""
import configparser, importlib.util, string, sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from u1skew.core import Skew

spec = importlib.util.spec_from_file_location('sk', sys.argv[1])
sk = importlib.util.module_from_spec(spec); spec.loader.exec_module(sk)

class Sec:
    def __init__(s, cp, name): s.cp, s.name = cp, name
    def get_name(s): return s.name
    def getfloat(s, k): return s.cp.getfloat(s.name, k)
    def get_printer(s): return P
    def get_prefix_sections(s, pre): return [Sec(s.cp, n) for n in s.cp.sections() if n.startswith(pre)]
class GM:
    resets = 0
    def reset_last_position(s): GM.resets += 1
class GC:
    cmds = {}
    def register_command(s, n, f, desc=None): GC.cmds[n] = f
class Printer:
    objs = {'gcode': GC(), 'gcode_move': GM()}
    def lookup_object(s, n): return s.objs[n]
    def register_event_handler(s, *a): pass
P = Printer()
class Cmd:
    def __init__(s, **kw): s.kw = kw; s.out = []
    def get(s, k, d=None): return s.kw.get(k, d)
    def respond_info(s, m): s.out.append(m)

tmpl = open(os.path.join(HERE, 'skew-correction', 'files', 'cfg', 'klipper', 'skew-correction.cfg.tmpl')).read()
pts = [(x, y, z) for x in (0, 50, 135, 270) for y in (0, 90, 270) for z in (0.2, 100)]
worst = 0.0; n = 0
for val in ['0', '0.00497056', '-0.016951', '0.003537']:
    cfg = string.Template(tmpl).substitute(SKEW_XY=val)
    cp = configparser.RawConfigParser(strict=True, inline_comment_prefixes=('#', ';'))
    cp.read_string(cfg)
    assert cp.get('delayed_gcode _SKEW_CORRECTION_LOAD', 'gcode').strip() == 'SKEW_PROFILE LOAD=plugin'
    obj = sk.PrinterSkew(Sec(cp, 'skew_correction'))
    before = GM.resets
    c = Cmd(LOAD='plugin'); GC.cmds['SKEW_PROFILE'](c)
    assert not c.out, c.out
    assert GM.resets == before + 1
    assert obj.xy_factor == float(val)
    ref = Skew(xy=float(val))
    for x, y, z in pts:
        kx, ky = obj.calc_skew([x, y, z, 0])[:2]
        ux, uy = ref.apply(x, y, z)[:2]
        worst = max(worst, abs(kx - ux), abs(ky - uy)); n += 1
print(f'values=4 points={n} worst_mm={worst:.2e} resets_ok profile_load_ok')
