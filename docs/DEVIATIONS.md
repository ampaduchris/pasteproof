# Deviations

Every departure from `docs/spec.md`, numbered, with the reason. Any hand edit to code by the owner is logged here.

| # | Departure | Reason | Logged |
| --- | --- | --- | --- |
| DEV-001 | Gelasio, the substitute font for Georgia, is not imported. `skill/scripts/setup_fonts.py` still points at `assets/fonts/Gelasio-Variable.ttf` and will fail until a later session replaces it. The adopted spec (REQ-036) says test substitutes ship with their licences; `BUILD.md` and the 2.1 session text say no fonts are bundled. | Session 2.1 follows its own text: no font file enters the repo. Session 2.2 must decide between the two documents. Nothing was refactored here. | 2.1 |
| DEV-002 | `skill/examples/assets/sample-screenshot.png` is imported with no recorded origin. It is an abstract mock-up with no text. | The private source holds no provenance note for it. Session 2.2 or the owner should confirm it is the owner's own work, or replace it with a generated picture. | 2.1 |
