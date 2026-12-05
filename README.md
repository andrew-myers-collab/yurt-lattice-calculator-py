# yurt-lattice-calculator-py

[![ci](https://github.com/andrew-myers-collab/yurt-lattice-calculator-py/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/yurt-lattice-calculator-py/actions/workflows/ci.yml)

> **Planning aid only.** This is not a structural design. Test a short drilled section before you drill all laths. Loads, anchors, fire, and local rules are for the builder to decide.

## Problem

People who build a portable lattice-wall shelter (yurt or ger) work out the lattice wall by trial sections, and errors in hole pitch or lath length show up only after the wood is drilled. This tool takes the floor diameter, wall height, door width, and hole pitch, and computes the lath length, crossing angle, lath count, cut list, pin count, and folded size of each wall section. It is the Python port of `yurt-lattice-calculator` (JavaScript), with the same rules and the same results on the same data.

## Quick start

```
python -m yurt_lattice demo                                   # demo: 5000 mm floor, 1500 mm wall
python -m yurt_lattice --diameter 5000 --height 1500 --units in
python -m yurt_lattice --input samples/d7000.json --json
python -m unittest discover -s tests -t .                     # tests
```

Python 3.12 or newer, standard library only. Options: `--diameter MM`, `--height MM`, `--sections N`, `--units mm|in`, `--input FILE` (a sample JSON; an optional `"stock"` key sets stock length and kerf), `--json`. Exit code: 0 no error check, 1 an error check fired, 2 bad arguments.

## Sample output

```
Lattice wall: diameter 5000 mm, wall height 1500 mm, door 900 mm, 4 sections
Lath: 2280 mm, 12 holes at 200 mm, crossing angle 97.7 deg, spacing 301 mm
Per section: 32 pieces (14 full, 18 end), 144 pins; folded 2268 x 752 x 40 mm
Cut list (all sections):
  2280 mm x 56 (full)
  2116 mm x 4 (end)
  2080 mm x 4 (end)
  1916 mm x 4 (end)
  1880 mm x 4 (end)
  1716 mm x 4 (end)
  1680 mm x 4 (end)
  1516 mm x 4 (end)
  1480 mm x 4 (end)
  1316 mm x 4 (end)
  1280 mm x 4 (end)
  1116 mm x 4 (end)
  1080 mm x 4 (end)
  916 mm x 4 (end)
  880 mm x 4 (end)
  716 mm x 4 (end)
  680 mm x 4 (end)
  516 mm x 4 (end)
  480 mm x 4 (end)
Stock: 96 boards of 2440 mm
Checks: none     Floor 19.63 m2
Info LAT010: 4 short pieces dropped per section.
Info: 40 top V-crotches in the ring (roof planning only).
This is a planning aid. Test a short section before you drill all laths.
```

## Rules

The geometry, formulas, and checks LAT001 to LAT008 and LAT010 are the same as in the original (rule IDs, conditions, and message text). Rounding happens only at display: 1 mm, 0.01 in, 0.1 deg, 0.01 m2. No public standard covers a yurt lattice wall; the formulas are plane geometry.

## Design notes

- `yurt_lattice/lattice.py` holds the calculation. Reports are plain dicts, so key order in the JSON report matches the original.
- `yurt_lattice/cli.py` parses options, prints the text or JSON report, and sets the exit code.
- JavaScript prints whole numbers without ".0" and rounds half up. The port does the same (`js_round`, `to_fixed`, whole floats written as integers).
- Stock: first-fit-decreasing. A board holds pieces whose length plus kerf fit in the stock length plus one kerf.
- Folded size is an estimate. It ignores pin heads.
- Tests: golden cases from the original in `golden/`, one test per rule outcome, input errors, and the demo.

## Differences from the original

- Not ported: `index.html` (the page), the SVG of one section (`sectionSvg`), the mm/in toggle page, and the Print button.
- The command is `python -m yurt_lattice [demo] [options]`. The word `demo` is optional.
- If a stock value in the input file is invalid (for example a negative kerf), the original stops with a stack trace (exit 1). The port prints one line to stderr and exits 1.
- Number options: the port also accepts `0x`, `0o`, and `0b` forms, but not octal with a leading zero. The port rejects underscores.
- A text value where a number is expected (for example `"5000"`) is a LAT001 error in the port. The original lets JavaScript convert some of these.

## Limits

Straight laths only. No roof or crown (only the count of top V-crotches is shown as info). No cover, door frame, strength, wind, snow, rain, tension band, wood grade, price, or building code. Pin heads are ignored. No network call.

All data is synthetic.

## License

MIT, Andrew Myers, 2026.
