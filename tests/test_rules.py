"""Rule, helper, and input tests."""
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest

from yurt_lattice import cli
from yurt_lattice import lattice as L

ROOT = os.path.join(os.path.dirname(__file__), "..")
BASE = {"diameterMm": 5000, "wallHeightMm": 1500, "sections": 4}


def ids(inp, stock=None):
    return [c["id"] for c in L.analyze(inp, stock)["checks"]]


class RuleTests(unittest.TestCase):
    def test_clean_input_has_no_error(self):
        self.assertFalse([c for c in L.analyze(BASE)["checks"] if c["severity"] != "info"])

    def test_lat001_zero_height(self):
        self.assertEqual(ids(dict(BASE, wallHeightMm=0)), ["LAT001"])

    def test_lat001_fraction_sections(self):
        c = L.analyze(dict(BASE, sections=2.5))["checks"][0]
        self.assertEqual((c["id"], c["message"]), ("LAT001", "sections must be a whole number."))

    def test_lat001_door_too_wide(self):
        self.assertEqual(ids(dict(BASE, doorWidthMm=20000)), ["LAT001"])

    def test_lat001_text_value(self):
        self.assertEqual(ids(dict(BASE, diameterMm="5000")), ["LAT001"])

    def test_lat001_bad_stock_value(self):
        with self.assertRaises(L.LatticeError):
            L.analyze(BASE, {"stockLengthMm": 0})

    def test_lat001_not_fires_on_default_door(self):
        self.assertNotIn("LAT001", ids(BASE))

    def test_lat002_fires(self):
        r = L.analyze(dict(BASE, wallHeightMm=300, holePitchMm=1000, endMarginMm=20))
        self.assertIn("LAT002", [c["id"] for c in r["checks"]])

    def test_lat002_not_fires(self):
        self.assertNotIn("LAT002", ids(BASE))

    def test_lat003_fires(self):
        self.assertIn("LAT003", ids(dict(BASE, nominalAngleDeg=130)))

    def test_lat003_not_fires(self):
        self.assertNotIn("LAT003", ids(BASE))

    def test_lat004_fires_with_message(self):
        r = L.analyze(BASE, {"stockLengthMm": 2000})
        c = [c for c in r["checks"] if c["id"] == "LAT004"][0]
        self.assertEqual(c["message"], "Lath length 2280 mm is longer than the 2000 mm stock.")

    def test_lat004_not_fires(self):
        self.assertNotIn("LAT004", ids(BASE))

    def test_lat005_fires(self):
        self.assertIn("LAT005", ids(dict(BASE, wallHeightMm=2000, holePitchMm=400)))

    def test_lat005_not_fires(self):
        self.assertNotIn("LAT005", ids(BASE))

    def test_lat006_fires(self):
        self.assertIn("LAT006", ids(dict(BASE, holePitchMm=35)))

    def test_lat006_not_fires(self):
        self.assertNotIn("LAT006", ids(BASE))

    def test_lat007_fires(self):
        self.assertIn("LAT007", ids(dict(BASE, endMarginMm=10)))

    def test_lat007_not_fires(self):
        self.assertNotIn("LAT007", ids(BASE))

    def test_lat008_fires(self):
        self.assertIn("LAT008", ids(dict(BASE, diameterMm=1500, sections=6)))

    def test_lat008_not_fires(self):
        self.assertNotIn("LAT008", ids(BASE))

    def test_lat010_info(self):
        c = [c for c in L.analyze(BASE)["checks"] if c["id"] == "LAT010"][0]
        self.assertEqual((c["severity"], c["message"]), ("info", "4 short pieces dropped per section."))

    def test_lat010_not_fires_with_zero_min_piece(self):
        self.assertNotIn("LAT010", ids(dict(BASE, minPieceMm=0)))


class MathTests(unittest.TestCase):
    def test_fit_values(self):
        f = L.fit(BASE)
        self.assertEqual(f["holes"], 12)
        self.assertEqual(f["lathLengthMm"], 2280)
        self.assertAlmostEqual(f["crossAngleDeg"], 97.72, places=2)

    def test_public_notes_90_deg(self):
        self.assertAlmostEqual(L.height_from_lath(2000, 90), 1414.2, places=1)

    def test_public_notes_83_deg(self):
        self.assertAlmostEqual(L.height_from_lath(2000, 83), 1500, delta=5)

    def test_square_pattern_12_in(self):
        self.assertAlmostEqual(L.spacing_from_pitch(12 * 25.4, 90) / 25.4, 16.97, places=2)

    def test_areas(self):
        a = L.areas(BASE)
        self.assertAlmostEqual(a["floorM2"], 19.635, places=3)

    def test_rounding_helpers(self):
        self.assertEqual(L.js_round(2.5), 3)
        self.assertEqual(L.js_round(-0.5), 0)
        self.assertEqual(L.to_fixed(0.125, 2), "0.13")

    def test_fmt_length(self):
        self.assertEqual(L.fmt_length(25.4, "in"), "1.00 in")
        self.assertEqual(L.fmt_length(100.5, "mm"), "101 mm")

    def test_units_error(self):
        with self.assertRaises(L.LatticeError):
            L.to_units(1, "ft")

    def test_cut_list_totals(self):
        r = L.analyze(BASE)
        self.assertEqual(sum(i["qty"] for i in r["cut"]["items"]), 4 * len(r["wall"]["pieces"]))
        self.assertEqual(r["cut"]["stockBoards"], 96)

    def test_folded_na_when_lath_wide(self):
        r = L.analyze(dict(BASE, holePitchMm=35))
        self.assertIsNone(r["folded"]["heightMm"])


class InputTests(unittest.TestCase):
    def test_missing_file(self):
        code, _, err = cli.run(["--input", "no-such-file.json"])
        self.assertEqual(code, 2)
        self.assertIn("Cannot read input file", err)

    def test_empty_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "empty.json")
            open(p, "w").close()
            self.assertEqual(cli.run(["--input", p])[0], 2)

    def test_bad_number(self):
        self.assertEqual(cli.run(["--diameter", "abc"])[0], 2)
        self.assertEqual(cli.run(["--diameter", " "])[0], 2)
        self.assertEqual(cli.run(["--diameter", "inf"])[0], 2)

    def test_wrong_option(self):
        self.assertEqual(cli.run(["--bogus"])[0], 2)

    def test_missing_value(self):
        self.assertEqual(cli.run(["--height"])[0], 2)

    def test_bad_units(self):
        self.assertEqual(cli.run(["--units", "ft"])[0], 2)

    def test_error_check_gives_exit_1(self):
        self.assertEqual(cli.run(["--diameter", "-5"])[0], 1)

    def test_bad_stock_file_exit_1(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "s.json")
            with open(p, "w") as fh:
                json.dump(dict(BASE, stock={"kerfMm": -1}), fh)
            self.assertEqual(cli.run(["--input", p])[0], 1)

    def test_json_has_no_pins_and_has_disclaimer(self):
        rep = json.loads(cli.run(["--json"])[1])
        self.assertNotIn("pins", rep["wall"])
        self.assertTrue(rep["disclaimer"].startswith("Planning aid only."))


class DemoTests(unittest.TestCase):
    def test_demo_in_process(self):
        code, out, _ = cli.run(["demo"])
        self.assertEqual(code, 0)
        self.assertIn("Checks: none", out)

    def test_demo_subprocess(self):
        p = subprocess.run([sys.executable, "-m", "yurt_lattice", "demo"], cwd=ROOT,
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0)
        self.assertIn("Lattice wall: diameter 5000 mm", p.stdout)
        self.assertIn("planning aid", p.stdout)


if __name__ == "__main__":
    unittest.main()
