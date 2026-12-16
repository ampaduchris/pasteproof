# pasteproof: rules for an agent in this repo

- `docs/spec.md` is the sole authority. Prompts never override it. If the spec and a request disagree, stop and say so.
- Tag every test that proves a requirement with `@pytest.mark.req("REQ-###")`. Tests of the repo's own tooling (`tests/test_trace.py`, `tests/test_smoke.py`) carry no tag.
- Fonts are referenced by name and never bundled. Test substitutes (Gelasio, Liberation Sans) are installed in the pinned render image, never committed (REQ-036).
- Run `uv run python scripts/trace.py --report-only` after changing the spec or a test tag. It must print 0 errors. The flag goes once every MUST has a test (DEV-003).
- The deck spec is defined once, in `src/pasteproof/schema/`. After changing a model, run `uv run pasteproof schema > deck.schema.json` and commit the result; `test_schema_export_matches_committed` fails if you forget.
- Every example uses one fictional company and fictional figures. No real company, person or client enters the repo.
- No model calls. CI never calls a model.
- Run tests from the lockfile: `uv sync --locked`, then `uv run pytest -q --tb=line`.
- One session, one pull request. Open it as a draft. Never merge or approve.
- Append one row to `docs/BUILD-LOG.md` per session. Log every departure from the spec in `docs/DEVIATIONS.md`.
- British English. Short declarative sentences. No em dashes.
