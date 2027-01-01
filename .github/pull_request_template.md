## Summary

<!-- Briefly explain what this PR changes and why. -->

## Contribution Track

- [ ] **Social Winter of Code (SWoC) 2027** — Registered on [swoc.in](https://www.swoc.in) (exact GitHub username casing) and assigned to this issue
- [ ] **Elite Coders Winter of Code (ECWoC) 2027** — Issue was assigned to me before opening this PR
- [ ] **Standard Community PR** — General open-source contribution
- [ ] **Maintainer / Release**

## Related Issue(s)

<!-- Link the issue resolved by this PR (required for SWoC 2027 and ECWoC 2027 PRs). -->
Closes #

## Type of Change

- [ ] Bug fix (non-breaking change fixing an issue)
- [ ] New tool or feature (aligned with an approved issue)
- [ ] Security or architectural hardening
- [ ] Dataset update (`python scripts/update_datasets.py`)
- [ ] Documentation update
- [ ] Tests, CI, or build/dependency update

## Verification Checklist

Please confirm you ran these checks locally before marking the PR ready for review:

- [ ] `ruff check .` passed with 0 errors
- [ ] `ruff format --check .` passed
- [ ] `python scripts/check_relative_links.py` passed (if any Markdown files changed)
- [ ] `mypy src` passed (`strict = true`)
- [ ] `pytest --cov=mcp_india_stack --cov-branch --cov-report=term-missing --cov-fail-under=80` passed with 0 skipped/xfailed tests
- [ ] `pytest tests/test_regression_guards.py -v` passed (Guards G01–G21)
- [ ] `bandit -r src -ll -ii` passed with 0 Medium/High issues
- [ ] Work is original, I understand and locally tested every changed line (including any AI-assisted code), and the issue was assigned to me if submitting under SWoC 2027 / ECWoC 2027
- [ ] Followed all offline-first, DPDP Aadhaar masking (`XXXXXXXX1234`), and no-secrets rules in [CONTRIBUTING.md](../CONTRIBUTING.md)
- [ ] Updated `tests/constants.py`, `README.md` Tool Catalog/count, and `tests/golden/tool_manifest.json` (only if registered tools changed)
