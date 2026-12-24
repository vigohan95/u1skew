"""Python side of bench/js_parity.js: run core.py on the cases given on stdin."""

import dataclasses
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from u1skew.core import Bounds, Skew, SkewError, correct_text  # noqa: E402


def run(case):
    if "file" in case:
        # same open() as cli.py, so line endings and bytes arrive as they do there
        with open(case["file"], encoding="utf-8", errors="surrogateescape", newline="") as f:
            text = f.read()
    else:
        text = case["text"]
    kw = {"chord_tol": case.get("chord_tol", 0.005), "xyz_digits": case.get("xyz_digits", 3)}
    if case.get("bounds"):
        kw["bounds"] = Bounds()
    try:
        out, rep = correct_text(text, Skew(case["xy"], case["xz"], case["yz"]), **kw)
    except SkewError as e:
        return {"error": str(e)}
    except Exception as e:  # a crash is a result too; the JS side must not quietly succeed
        return {"crash": type(e).__name__}
    return {"out": out, "report": dataclasses.asdict(rep)}


def main():
    # stdin is the console code page on Windows, the cases are UTF-8
    cases = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    json.dump([run(c) for c in cases], sys.stdout)


if __name__ == "__main__":
    main()
