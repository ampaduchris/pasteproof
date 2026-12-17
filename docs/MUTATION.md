# Mutation testing result (REQ-153)

- Date: 2026-12-17, session 2.10
- Tool: mutmut 3.10.0, Python 3.13, run from the lockfile
- Command: `uv run mutmut run --max-children 6` (configuration in `pyproject.toml`, `[tool.mutmut]`)
- Core mutated: `deckkit/charts.py`, `deckkit/annot.py`, `deckkit/fit.py`, `deckkit/deck.py`
- Tests run against each mutant: the suite without the geometry search (`tests/test_geometry_properties.py`); render tests skip, because LibreOffice is not installed on the machine that ran this
- Floor (REQ-153): 70%

Score: **72.2%** (3368 killed of 4663 mutants). Survived 1292, timed out 1, suspicious 2.

| File | Killed | Survived | Other | Score |
| --- | --- | --- | --- | --- |
| `charts.py` | 1586 | 469 | 1 | 77.1% |
| `annot.py` | 879 | 693 | 1 | 55.9% |
| `fit.py` | 121 | 70 | 1 | 63.0% |
| `deck.py` | 782 | 60 | 0 | 92.9% |

Reading the result:
- The floor is met in total and not in two files. `annot.py` (annotation drawing) is the weakest: many survivors change a position or size by a small amount that no test pins. Review finding F-06 was the first sign of this.
- Survivors were counted, not read one by one. The 1292 were not reviewed.
- Render tests did not run, so a mutant that only a rendered comparison would catch counts as survived. The score is a lower bound for that reason.
- The run is by hand, not part of the pull request checks (DEV-029). `test_mutation_record` checks this record, not the tool.
