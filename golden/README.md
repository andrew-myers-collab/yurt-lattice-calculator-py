# Golden files

Each case has an input (`<case>.input.json`), the text output (`<case>.expected.txt`), and the JSON output
(`<case>.expected.json`) of the original `yurt-lattice-calculator` demo, run on its synthetic samples.
`manifest.json` lists the extra options and the exit codes. The tests compare text exactly and JSON numbers
within a relative tolerance of 1e-9.

- Clean: `d5000`, `d7000`, `d3000-in` and `d5000-in` (inch display).
- Planted defects: `bad-angle` (LAT003), `bad-pitch` (LAT006), `bad-spacing` (LAT005), `bad-stock` (LAT004).
- Edge: `bad-door` (LAT001, no fit, empty `wall`).
