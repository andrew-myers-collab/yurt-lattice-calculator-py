"""Command line: the same options and exit codes as the original demo."""
import json
import math
import re
import sys

from . import lattice as L

USAGE = ("Usage: python -m yurt_lattice [demo] [--diameter MM] [--height MM] [--sections N] "
         "[--units mm|in] [--input FILE] [--json]")


class UsageError(Exception):
    pass


def _number(text):
    """Parse a number like the original: trim spaces, reject empty and non-finite."""
    if text.strip() == "" or "_" in text:
        raise ValueError
    try:
        n = float(text)
    except ValueError:
        n = float(int(text.strip(), 0))  # 0x, 0o, 0b forms
    if not math.isfinite(n):
        raise ValueError
    return n


def parse_args(argv):
    a = {"diameter": 5000.0, "height": 1500.0, "sections": 4.0, "units": "mm", "json": False, "input": None}
    i = 0
    while i < len(argv):
        k = argv[i]
        i += 1
        if k == "--json":
            a["json"] = True
            continue
        if k not in ("--diameter", "--height", "--sections", "--units", "--input"):
            raise UsageError("Unknown argument: " + k)
        if i >= len(argv):
            raise UsageError("Missing value for " + k)
        v = argv[i]
        i += 1
        if k == "--units":
            if v not in ("mm", "in"):
                raise UsageError("--units must be mm or in")
            a["units"] = v
        elif k == "--input":
            a["input"] = v
        else:
            try:
                a[k[2:]] = _number(v)
            except ValueError:
                raise UsageError("Bad number for %s: %s" % (k, v))
    return a


def _clean(x):
    """Prepare a value for JSON: whole floats become ints, as JavaScript prints them."""
    if isinstance(x, dict):
        return {k: _clean(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_clean(v) for v in x]
    if isinstance(x, float) and x.is_integer():
        return int(x)
    return x


def json_report(r, inp):
    wall = {k: v for k, v in (r["wall"] or {}).items() if k != "pins"}
    rep = {}
    if r["fit"]:
        rep["fit"] = r["fit"]
    rep["wall"] = wall
    if r["cut"]:
        rep["cut"] = r["cut"]
    if r["folded"]:
        rep["folded"] = r["folded"]
    rep["areas"] = L.areas(inp) if r["fit"] else None
    rep["checks"] = r["checks"]
    rep["disclaimer"] = L.DISCLAIMER
    return json.dumps(_clean(rep), indent=2)


def text_report(r, inp, units):
    f = lambda mm: L.fmt_length(mm, units)
    out = []
    if r["fit"]:
        o = L.normalize(inp)
        fit, w, fd = r["fit"], r["wall"], r["folded"]
        out.append("Lattice wall: diameter %s, wall height %s, door %s, %d sections"
                   % (f(o["diameterMm"]), f(o["wallHeightMm"]), f(o["doorWidthMm"]), o["sections"]))
        out.append("Lath: %s, %d holes at %s, crossing angle %s deg, spacing %s"
                   % (f(fit["lathLengthMm"]), fit["holes"], f(o["holePitchMm"]),
                      L.to_fixed(fit["crossAngleDeg"], 1), f(fit["spacingMm"])))
        full = sum(1 for p in w["pieces"] if p["full"])
        n = len(w["pieces"])
        if fd["heightMm"] is None:
            size = "n/a"
        else:
            size = re.sub(r" (mm|in)( x )", r"\2", "%s x %s x %s" % (f(fd["heightMm"]), f(fd["lengthMm"]), f(fd["depthMm"])))
        out.append("Per section: %d pieces (%d full, %d end), %d pins; folded %s"
                   % (n, full, n - full, w["pinsPerSection"], size))
        out.append("Cut list (all sections):")
        for it in r["cut"]["items"]:
            out.append("  %s x %d (%s)" % (f(it["lengthMm"]), it["qty"], it["kind"]))
        out.append("Stock: %d boards of %s" % (r["cut"]["stockBoards"], f(r["cut"]["stockLengthMm"])))
    shown = [c for c in r["checks"] if c["severity"] != "info"]
    line = "Checks: " + ("" if shown else "none")
    if r["fit"]:
        line += "     Floor %s m2" % L.to_fixed(L.areas(inp)["floorM2"], 2)
    out.append(line)
    for c in shown:
        out.append("  %s %s: %s" % (c["id"], c["severity"], c["message"]))
    for c in r["checks"]:
        if c["severity"] == "info":
            out.append("Info %s: %s" % (c["id"], c["message"]))
    if r["wall"]:
        out.append("Info: %d top V-crotches in the ring (roof planning only)." % r["wall"]["topCrotches"])
    out.append("This is a planning aid. Test a short section before you drill all laths.")
    return "\n".join(out)


def run(argv):
    """Return (exit code, stdout text, stderr text)."""
    try:
        if argv and argv[0] == "demo":
            argv = argv[1:]
        args = parse_args(argv)
        inp = {"diameterMm": args["diameter"], "wallHeightMm": args["height"], "sections": args["sections"]}
        stock = {}
        if args["input"]:
            try:
                with open(args["input"], encoding="utf-8") as fh:
                    raw = json.load(fh)
            except (OSError, ValueError) as e:
                raise UsageError("Cannot read input file: %s" % e)
            raw = raw if isinstance(raw, dict) else {}
            stock = raw.get("stock") or {}
            inp = {k: v for k, v in raw.items() if k != "stock"}
        try:
            r = L.analyze(inp, stock)
        except L.LatticeError as e:  # bad stock values: the original stops with a stack trace
            return 1, "", "LatticeError: %s\n" % e
        code = 1 if any(c["severity"] == "error" for c in r["checks"]) else 0
        text = json_report(r, inp) if args["json"] else text_report(r, inp, args["units"])
        return code, text + "\n", ""
    except UsageError as e:
        return 2, "", "%s\n%s\n" % (e, USAGE)


def main(argv=None):
    code, out, err = run(sys.argv[1:] if argv is None else argv)
    sys.stdout.write(out)
    sys.stderr.write(err)
    return code
