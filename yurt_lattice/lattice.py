"""Lattice wall calculator. Planning aid only. All lengths are in mm."""
import math
from decimal import Decimal, ROUND_HALF_UP

MM_PER_IN = 25.4
TOL = 1e-6
DEG = math.pi / 180

DISCLAIMER = (
    "Planning aid only. This is not a structural design. Test a short drilled section "
    "before you drill all laths. Loads, anchors, fire, and local rules are for the builder to decide."
)


class LatticeError(Exception):
    """An input error. The attribute `id` holds the rule ID."""

    def __init__(self, rule_id, message):
        super().__init__(message)
        self.id = rule_id


def js_round(x):
    """Round half up, as the original does."""
    return math.floor(x + 0.5)


def to_fixed(x, digits):
    """Fixed decimals with round half up on the exact value."""
    q = Decimal(1).scaleb(-digits)
    return str(Decimal(x).quantize(q, rounding=ROUND_HALF_UP))


def num_text(x):
    """Show a number without a useless '.0'."""
    if isinstance(x, float) and x.is_integer():
        return str(int(x))
    return str(x)


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def normalize(inp):
    """Check inputs, fill defaults, and return a clean copy."""
    if not isinstance(inp, dict):
        raise LatticeError("LAT001", "Input is missing.")
    o = {
        "diameterMm": inp.get("diameterMm"),
        "wallHeightMm": inp.get("wallHeightMm"),
        "doorWidthMm": inp.get("doorWidthMm", 900),
        "holePitchMm": inp.get("holePitchMm", 200),
        "endMarginMm": inp.get("endMarginMm", 40),
        "nominalAngleDeg": inp.get("nominalAngleDeg", 90),
        "lathWidthMm": inp.get("lathWidthMm", 40),
        "lathThickMm": inp.get("lathThickMm", 20),
        "sections": inp.get("sections", 4),
        "minPieceMm": inp.get("minPieceMm"),
    }
    for k in ("diameterMm", "wallHeightMm", "holePitchMm", "endMarginMm",
              "lathWidthMm", "lathThickMm", "sections"):
        if not _is_num(o[k]) or o[k] <= 0:
            raise LatticeError("LAT001", k + " must be a number above 0.")
    if math.floor(o["sections"]) != o["sections"]:
        raise LatticeError("LAT001", "sections must be a whole number.")
    o["sections"] = int(o["sections"])
    if not _is_num(o["doorWidthMm"]) or o["doorWidthMm"] < 0:
        raise LatticeError("LAT001", "doorWidthMm must be a number of 0 or more.")
    a = o["nominalAngleDeg"]
    if not _is_num(a) or a <= 0 or a >= 180:
        raise LatticeError("LAT001", "nominalAngleDeg must be above 0 and below 180.")
    mp = o["minPieceMm"]
    if mp is not None and (not _is_num(mp) or mp < 0):
        raise LatticeError("LAT001", "minPieceMm must be null or a number of 0 or more.")
    if o["doorWidthMm"] >= math.pi * o["diameterMm"]:
        raise LatticeError("LAT001", "The door is as wide as the wall circumference.")
    if mp is None:
        o["minPieceMm"] = 2 * o["holePitchMm"]
    return o


def normalize_stock(stock):
    stock = stock or {}
    s = {"stockLengthMm": stock.get("stockLengthMm", 2440), "kerfMm": stock.get("kerfMm", 3)}
    if (not _is_num(s["stockLengthMm"]) or s["stockLengthMm"] <= 0
            or not _is_num(s["kerfMm"]) or s["kerfMm"] < 0):
        raise LatticeError("LAT001", "Stock length must be above 0 and kerf must be 0 or more.")
    return s


def fit(inp):
    """Rules 1 and 2: fit the hole count per lath to the target height."""
    o = normalize(inp)
    height, pitch, margin = o["wallHeightMm"], o["holePitchMm"], o["endMarginMm"]
    target = height / math.cos(o["nominalAngleDeg"] * DEG / 2)
    holes = math.ceil((target - 2 * margin) / pitch) + 1
    length = (holes - 1) * pitch + 2 * margin
    half = math.acos(min(1.0, height / length))
    return {
        "holes": holes,
        "lathLengthMm": length,
        "crossAngleDeg": 2 * half / DEG,
        "halfAngleRad": half,
        "spacingMm": 2 * pitch * math.sin(half),
        "heightMm": height,
    }


def height_from_lath(lath_mm, alpha_deg):
    return lath_mm * math.cos(alpha_deg * DEG / 2)


def spacing_from_pitch(pitch_mm, alpha_deg):
    return 2 * pitch_mm * math.sin(alpha_deg * DEG / 2)


def _clip(family, i, p):
    """Clip one lath to [0, section length]. Return None when it only touches the range."""
    xb = i * p["w"] if family == "A" else i * p["w"] + 2 * p["e"] * p["sh"]
    a, b = (xb, xb + p["lean"]) if family == "A" else (xb - p["lean"], xb)
    lo, hi = max(0, a), min(p["Ls"], b)
    if hi - lo <= TOL:
        return None
    length = (hi - lo) / p["sh"]
    if abs(length - p["L"]) < TOL:
        length = p["L"]

    def y_at(x):
        return (x - xb) / p["th"] if family == "A" else (xb - x) / p["th"]

    return {"family": family, "index": i, "lengthMm": length,
            "full": abs(length - p["L"]) <= 0.5,
            "x0": lo, "y0": y_at(lo), "x1": hi, "y1": y_at(hi)}


def wall(f, inp):
    """Rules 3 to 7: build one section."""
    o = normalize(inp)
    length, half, w, holes = f["lathLengthMm"], f["halfAngleRad"], f["spacingMm"], f["holes"]
    pitch, margin = o["holePitchMm"], o["endMarginMm"]
    sh = math.sin(half)
    lean = length * sh
    strip = math.pi * o["diameterMm"] - o["doorWidthMm"]
    ls = strip / o["sections"]
    p = {"w": w, "e": margin, "sh": sh, "th": math.tan(half), "lean": lean, "Ls": ls, "L": length}

    first = math.floor(-(lean + 2 * margin * sh) / w) - 2
    last = math.ceil((ls + lean) / w) + 2
    allp = []
    for i in range(first, last + 1):
        for fam in ("A", "B"):
            piece = _clip(fam, i, p)
            if piece:
                allp.append(piece)

    kept = [q for q in allp if q["lengthMm"] >= o["minPieceMm"]]
    dropped = len(allp) - len(kept)
    kept_b = {q["index"] for q in kept if q["family"] == "B"}

    # A(i) and B(i+k) cross at hole k of both laths.
    pins, top = [], 0
    for q in kept:
        if q["family"] != "A":
            continue
        for k in range(holes):
            x = q["index"] * w + (margin + k * pitch) * sh
            if x < -TOL or x > ls + TOL or (q["index"] + k) not in kept_b:
                continue
            pins.append({"x": x, "y": (margin + k * pitch) * math.cos(half), "k": k})
            if k == holes - 1:
                top += 1
    n = o["sections"]
    return {
        "stripLengthMm": strip,
        "sectionLengthMm": ls,
        "sections": n,
        "heightMm": f["heightMm"],
        "lathLengthMm": length,
        "pieces": kept,
        "droppedCount": dropped,
        "pins": pins,
        "pinsPerSection": len(pins),
        "pinsTotal": len(pins) * n,
        "topCrotches": top * n,
    }


def cut_list(wr, stock):
    """Rule 8: cut list and first-fit-decreasing stock purchase.

    A board holds pieces whose length plus kerf fit in the stock length plus one kerf.
    """
    s = normalize_stock(stock)
    n = wr["sections"]
    groups, lens, total, oversize = {}, [], 0.0, 0
    for q in wr["pieces"]:
        key = js_round(q["lengthMm"])
        g = groups.setdefault(key, {"lengthMm": key, "qty": 0, "kind": "end"})
        g["qty"] += n
        if q["full"]:
            g["kind"] = "full"
        lens.extend([q["lengthMm"]] * n)
        total += q["lengthMm"] * n
    items = sorted(groups.values(), key=lambda g: -g["lengthMm"])
    cap = s["stockLengthMm"] + s["kerfMm"]
    boards = []
    for length in sorted(lens, reverse=True):
        if length > s["stockLengthMm"]:
            oversize += 1
            boards.append(cap)
            continue
        need = length + s["kerfMm"]
        for b, room in enumerate(boards):
            if room + TOL >= need:
                boards[b] = room - need
                break
        else:
            boards.append(cap - need)
    return {
        "items": items,
        "stockBoards": len(boards),
        "stockLengthMm": s["stockLengthMm"],
        "kerfMm": s["kerfMm"],
        "totalLengthMm": total,
        "wasteMm": len(boards) * s["stockLengthMm"] - total,
        "oversizeCount": oversize,
    }


def folded(f, wr, inp):
    """Rule 9: folded size of one section."""
    o = normalize(inp)
    pitch = o["holePitchMm"]
    n = math.ceil(wr["sectionLengthMm"] / f["spacingMm"])
    r = {"sectionLathPairs": n, "depthMm": 2 * o["lathThickMm"],
         "alphaMinDeg": None, "heightMm": None, "lengthMm": None}
    if o["lathWidthMm"] >= pitch:
        return r
    a_min = math.asin(o["lathWidthMm"] / pitch)
    half = a_min / 2
    r["alphaMinDeg"] = a_min / DEG
    r["heightMm"] = f["lathLengthMm"] * math.cos(half)
    r["lengthMm"] = n * 2 * pitch * math.sin(half) + f["lathLengthMm"] * math.sin(half)
    return r


def _chk(rule_id, severity, message):
    return {"id": rule_id, "severity": severity, "message": message}


def checks(all_):
    """Run the checks on {input, fit, wall, stock}. Bad input gives one LAT001 error."""
    try:
        o = normalize(all_.get("input"))
    except LatticeError as err:
        return [_chk(err.id, "error", str(err))]
    s = normalize_stock(all_.get("stock"))
    f, wr = all_["fit"], all_.get("wall")
    out = []
    if f["holes"] < 3:
        out.append(_chk("LAT002", "error", "Only %d holes per lath; use a smaller pitch." % f["holes"]))
    if f["crossAngleDeg"] < 60 or f["crossAngleDeg"] > 110:
        out.append(_chk("LAT003", "warning", "Crossing angle %s deg is outside 60 to 110 deg."
                        % to_fixed(f["crossAngleDeg"], 1)))
    longest = f["lathLengthMm"]
    if wr:
        longest = max([longest] + [q["lengthMm"] for q in wr["pieces"]])
    if longest > s["stockLengthMm"]:
        out.append(_chk("LAT004", "error", "Lath length %d mm is longer than the %s mm stock."
                        % (js_round(longest), num_text(s["stockLengthMm"]))))
    if f["spacingMm"] < 200 or f["spacingMm"] > 350:
        out.append(_chk("LAT005", "warning", "Lath spacing %d mm is outside the common 200 to 350 mm range."
                        % js_round(f["spacingMm"])))
    if o["lathWidthMm"] >= o["holePitchMm"]:
        out.append(_chk("LAT006", "error", "Lath width is not less than the hole pitch."))
    if o["endMarginMm"] < o["lathWidthMm"] / 2:
        out.append(_chk("LAT007", "warning", "End margin is less than half the lath width."))
    if wr and wr["sectionLengthMm"] < f["lathLengthMm"] * math.sin(f["halfAngleRad"]):
        out.append(_chk("LAT008", "warning", "A section is narrower than one lath lean."))
    if wr and wr["droppedCount"] > 0:
        out.append(_chk("LAT010", "info", "%d short pieces dropped per section." % wr["droppedCount"]))
    return out


def analyze(inp, stock=None):
    """Run everything for one input. Bad input gives only the check list."""
    r = {"input": inp, "stock": stock or {}, "fit": None, "wall": None, "cut": None, "folded": None}
    try:
        r["fit"] = fit(inp)
        r["wall"] = wall(r["fit"], inp)
        r["cut"] = cut_list(r["wall"], stock)
        r["folded"] = folded(r["fit"], r["wall"], inp)
    except LatticeError:
        pass
    r["checks"] = checks(r) if r["fit"] else checks({"input": inp, "stock": stock})
    return r


def areas(inp):
    """Rule 10: floor and wall areas in m2."""
    o = normalize(inp)
    strip = math.pi * o["diameterMm"] - o["doorWidthMm"]
    return {"floorM2": math.pi * o["diameterMm"] ** 2 / 4 / 1e6,
            "wallM2": strip * o["wallHeightMm"] / 1e6}


def to_units(mm, units):
    if units == "mm":
        return mm
    if units == "in":
        return mm / MM_PER_IN
    raise LatticeError("ARG", "Units must be mm or in.")


def from_units(v, units):
    if units == "mm":
        return v
    if units == "in":
        return v * MM_PER_IN
    raise LatticeError("ARG", "Units must be mm or in.")


def fmt_length(mm, units):
    """Display text: 1 mm or 0.01 in."""
    if units == "in":
        return to_fixed(to_units(mm, "in"), 2) + " in"
    return "%d mm" % js_round(mm)
