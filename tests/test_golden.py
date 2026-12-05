"""Golden tests: the port output must equal the output of the original."""
import json
import math
import os
import unittest

from yurt_lattice import cli

GOLDEN = os.path.join(os.path.dirname(__file__), "..", "golden")


def read(name):
    with open(os.path.join(GOLDEN, name), encoding="utf-8", newline=None) as fh:
        return fh.read()


def same(a, b, path="root"):
    """Compare parsed JSON. Numbers match within 1e-9 relative."""
    if isinstance(a, dict) and isinstance(b, dict):
        if list(a) != list(b):
            raise AssertionError("keys differ at %s: %s vs %s" % (path, list(a), list(b)))
        for k in a:
            same(a[k], b[k], path + "." + k)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            raise AssertionError("length differs at %s: %d vs %d" % (path, len(a), len(b)))
        for i, (x, y) in enumerate(zip(a, b)):
            same(x, y, "%s[%d]" % (path, i))
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        if not math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9):
            raise AssertionError("number differs at %s: %r vs %r" % (path, a, b))
    elif a != b:
        raise AssertionError("value differs at %s: %r vs %r" % (path, a, b))


MANIFEST = json.loads(read("manifest.json"))


class GoldenTests(unittest.TestCase):
    def check_case(self, name):
        meta = MANIFEST[name]
        inp = os.path.join(GOLDEN, name + ".input.json")
        code, out, _ = cli.run(["--input", inp] + meta["args"])
        self.assertEqual(code, meta["exit"])
        self.assertEqual(out, read(name + ".expected.txt"))
        code, out, _ = cli.run(["--input", inp, "--json"] + meta["args"])
        self.assertEqual(code, meta["jsonExit"])
        same(json.loads(out), json.loads(read(name + ".expected.json")))


def _add(name):
    setattr(GoldenTests, "test_golden_" + name.replace("-", "_"), lambda self: self.check_case(name))


for _n in MANIFEST:
    _add(_n)


class GoldenCoverage(unittest.TestCase):
    def test_at_least_three_cases(self):
        self.assertGreaterEqual(len(MANIFEST), 3)

    def test_clean_defect_edge_present(self):
        self.assertEqual(MANIFEST["d5000"]["exit"], 0)
        self.assertEqual(MANIFEST["bad-stock"]["exit"], 1)
        self.assertEqual(MANIFEST["bad-door"]["exit"], 1)


if __name__ == "__main__":
    unittest.main()
