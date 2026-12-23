# DUCT_DX recovery checkpoint

## Integration in progress

- Starting branch: `integration/engineering-review-20261223`
- Starting HEAD: `0b2f6785a64332d6923a02130bfc0761d1fd3082`
- Initial local and remote main: `9dbe037cfb8d12411cd8786886d92a189b6ea94d`
- Verified copies and binary patches of the five modified files, index,
  refs and stash inventory are in `.git/ductdx-recovery/20261223T011748Z/`.
- Existing stash `0696204` and recovery refs remain untouched. `books/` is
  excluded locally and must never be staged.
- Integration commits: `87257d5`, `63f2b4f`, `2d4839a`, `fb59fe7`, `0b2f678`.
  The branch audit is in `docs/audits/DUCT_DX_BRANCH_INTEGRATION_AUDIT.md`.
- Uncommitted changes cover the approved Al-Andalosia source policy, tests
  and documentation. Original source values and historical verification
  records remain unchanged.
- Earlier baseline on original main had two deferred owner-policy failures.
  The latest owner decision resolves that policy. Full validation must run
  against the integrated tree before pushing.

## Next action

Fetch and confirm remote main has not changed, switch to main without
overwriting the preserved work, fast-forward from origin, and merge the
existing integration branch. Run focused and full tests, Ruff and diff checks
before committing and pushing. Verify the remote SHA after pushing.

## Integration validation

- Switched to main, ran `git pull --ff-only origin main`, and merged
  `integration/engineering-review-20261223` with `--no-ff --no-commit`.
  No conflicts. Remote main remained at the initial SHA.
- Focused diffuser suite under Python 3.12.8 passed 121 tests. An earlier
  focused run found a warning-text regression in
  `test_dynamic_catalog_can_be_added_and_disabled_without_engine_change`.
  The warning now distinguishes verified endpoints from pending catalog data.
- `QT_QPA_PLATFORM=offscreen PYENV_VERSION=VERSION python -m pytest -q -rs`
  passed under 3.11.9 and 3.12.8. Each reported 2199 passed, 5 skipped,
  1 warning, exit 0. Pytest durations were 131.14 s and 128.28 s.
  Logs are `/tmp/ductdx-main-3.11.9.log` and
  `/tmp/ductdx-main-3.12.8.log`. Five symbol tests require unavailable
  reference scripts. The warning is the PyMuPDF fitz deprecation.
- `ruff check .`, `git diff --check`, and
  `git diff --cached --check` passed.
- Original owner-policy failures were reproduced on original main. The
  approved policy now permits eligible records while preserving physical
  constraints and historical verification metadata.

Next action is to commit the validated merge and policy changes on main,
push normally, verify the remote SHA, then continue the original UI and
engineering tasks.
