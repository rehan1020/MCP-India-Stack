# Contributing to MCP India Stack

Welcome! **MCP India Stack** is open to contributions through:

1. **Social Winter of Code (SWoC) 2027 (Season 7)** — official [`swoc.in`](https://www.swoc.in) participants contributing to assigned issues under Project Admin review (`rehan1020/mcp-india-stack`).
2. **Elite Coders Winter of Code (ECWoC) 2027** — accepted open-source contribution program participants submitting scoped, assigned PRs (`woc-2027`).
3. **Standard Community Pull Requests** — regular open-source contributions from anyone, welcomed alongside these programs and permanently going forward.

All contribution tracks follow the exact same engineering quality bar, offline-first invariants, security guarantees, and automated CI checks.

---

## Contribution Tracks

Each program issue carries one program tag. `SWoC27` issues are for SWoC 2027 participants and `woc-2027` issues are for ECWoC 2027 participants. Program tags are not swapped on request, and issues that duplicate or overlap a tagged issue are closed.

### 1. Social Winter of Code (SWoC) 2027

**Project Admin**: `@rehan1020` (Rehan Shashi) | **Official Portal**: [`https://www.swoc.in`](https://www.swoc.in)

Both contributors and maintainers/Project Admins must follow SWoC 2027 platform and audit rules so every valid PR counts cleanly toward the leaderboard:

#### Contributor Rules (SWoC 2027)
1. **Verify registration & exact GitHub handle case**: Register on [`https://www.swoc.in`](https://www.swoc.in) using your **exact GitHub username casing** (capitalization matters — case mismatches, unregistered accounts, bots, blacklisted users, and Mentor/Project Admin handles earn `0` contributor points). Check your eligibility status at [`https://www.swoc.in/check-status`](https://www.swoc.in/check-status).
2. **Official coding window**: Only pull requests **merged between 1 January 2027 and 30 March 2027** count toward SWoC 2027 leaderboard scores (live score updates begin 5 January 2027). Unmerged, draft, or closed PRs earn `0` points.
3. **Get assigned to an issue before opening a PR (required)**: Comment on an open `SWoC27` issue (or file one first using the issue templates) outlining your planned technical approach, and **wait for the Project Admin or a Mentor to assign the issue to you** before writing/submitting code. Unassigned or duplicate PRs will be closed without review. Keep concurrent assigned issues focused (`1–2` active issues at a time); stale claims without progress may be unassigned so others are not blocked.
4. **One issue = one focused PR**: Reference the assigned issue in your PR description (`Closes #<issue>` or `Fixes #<issue>`). Complete [.github/pull_request_template.md](.github/pull_request_template.md) and check the **SWoC 2027** track box.
5. **No spam, point-farming, plagiarism, or bulk PR bursts**:
   - Do **not** submit trivial whitespace/typo churn, split tiny edits across multiple PRs, copy another participant's PR, or create bulk single-day PR bursts (`5+` PRs/day triggers SWoC integrity flags).
   - AI coding assistants may only be used responsibly: you retain **100% accountability** for every submitted line, must test all changes locally, and must be able to explain your implementation during review. Unreviewed bulk AI-generated PRs are treated as spam and risk blacklisting.

#### Scoring Labels & Project Admin / Review Rules (SWoC 2027)
- **Required PR labels**: Project Admins / maintainers label every qualifying **PR** with the mandatory program tag **`SWoC27`** plus one difficulty label calibrated accurately to real engineering scope:
  - **`Easy` (`20` points)**: Straightforward documentation updates, isolated minor fixes, or small starter test additions.
  - **`Medium` (`30` points)**: Standard bug fixes, targeted test suites, or moderate feature enhancements.
  - **`Hard` (`40` points)**: Major features, new compliant MCP tools with full parity/tests, or complex security/architectural work.
- **No label inflation & no industry-tier labels**: Project Admins never inflate difficulty labels beyond true effort, and must **not** apply `Beginner`, `Intermediate`, or `Advanced` labels to PRs in this repository (under SWoC 2027 scoring rules for community repositories, those industry-project labels carry negative point deductions).
- **Mandatory human review (no self-merge or instant-merge)**: Every SWoC PR must pass all automated CI checks and undergo genuine human code review before merging. Self-merged PRs (`merged_by == author`) earn `0` points, and rapid merges (`< 10` minutes from PR creation) are flagged by SWoC integrity audits (`/pr-audit`).
- **Transparent assignments & PR validator**: Issues tagged `SWoC27` are open fairly to all registered SWoC participants, with no private reservations or selective issue drops. Verify PR scoring eligibility anytime with [`https://www.swoc.in/validator`](https://www.swoc.in/validator).

### 2. Elite Coders Winter of Code (ECWoC) 2027

If you are participating through **ECWoC 2027** (`woc-2027`), follow this workflow so your PR can be reviewed cleanly and credited without delays:

1. **Pick or propose an issue first (required)**: Browse open `woc-2027` issues or file one using [Bug report](.github/ISSUE_TEMPLATE/bug_report.md), [Tool request](.github/ISSUE_TEMPLATE/tool_request.md), or [Data update](.github/ISSUE_TEMPLATE/data_update.md). Comment on the issue with a concise plan and wait for a maintainer to **assign the issue to you** before opening a PR. Unassigned or duplicate program PRs may be closed without review.
2. **One issue = one focused PR**: Work on one assigned issue at a time unless a maintainer approves parallel scope. Reference the issue in your PR description (`Closes #<issue>` or `Fixes #<issue>`). If an assigned issue goes inactive without progress, maintainers may reassign it so others are not blocked.
3. **Zero low-effort or spam PRs**: Trivial typo/whitespace-only churn, speculative README edits, unrelated refactors bundled into a small fix, or unreviewed mass-generated AI submissions will be closed immediately. If you use AI coding tools, you are responsible for verifying, understanding, and locally testing every changed line.
4. **Select the ECWoC track in the PR template**: Fill out [.github/pull_request_template.md](.github/pull_request_template.md), check **ECWoC 2027**, and confirm issue assignment so maintainers can verify scope cleanly.

### 3. Standard Community Pull Requests (Ongoing)

General open-source PRs outside SWoC 2027 or ECWoC 2027 are always welcome now and going forward:

- **Small fixes, tests, docs & hygiene**: You may open a PR directly for clear bug fixes, test coverage improvements, dependency hygiene, or factual documentation fixes (link any related issue if one exists).
- **New tools, data refreshes & architecture changes**: Open a [Tool request](.github/ISSUE_TEMPLATE/tool_request.md) or [Data update](.github/ISSUE_TEMPLATE/data_update.md) issue first to align on input/output schemas, offline behavior, authenticity tier, and permission tier before writing implementation code.
- **Select the Standard Community PR track in the PR template**: Fill out [.github/pull_request_template.md](.github/pull_request_template.md) and explain what changed and how it was verified.

---

## Local Development Setup

### Prerequisites
- Python `>= 3.10` (CI runs Python `3.10`, `3.11`, and `3.12`)
- Git
- [`uv`](https://github.com/astral-sh/uv) (optional for daily work; required if modifying dependencies in `pyproject.toml`)

### Bootstrap from a Fork

1. **Fork** [`rehan1020/MCP-India-Stack`](https://github.com/rehan1020/MCP-India-Stack) on GitHub and clone your fork:

```bash
git clone https://github.com/<your-username>/MCP-India-Stack.git
cd MCP-India-Stack
git remote add upstream https://github.com/rehan1020/MCP-India-Stack.git
```

2. **Create a virtual environment and install dev + verification dependencies**:

macOS / Linux:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,verify]"
pre-commit install
```

Windows PowerShell:
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev,verify]"
pre-commit install
```

3. **Verify bundled dataset signatures** and initial environment health:

```bash
python -m mcp_india_stack.server --verify-data
```

See [SETUP.md](SETUP.md) for MCP client setup and additional maintainer bootstrap steps.

---

## Branching, Commits & Pull Request Workflow

1. **Never commit directly to `main`**: `main` is protected by an active GitHub ruleset requiring pull requests, at least `1` approving review (stale approvals are dismissed on new commits), resolution of review conversations, and passing CI status checks (`CI / test (3.10)`, `CI / test (3.11)`, `CI / test (3.12)`).
2. **Branch from an updated `upstream/main`**:

```bash
git fetch upstream
git checkout -b fix/issue-123-short-description upstream/main
```

*(Note for external contributors: work from your fork using clear topic branches such as `fix/...`, `feat/...`, `docs/...`, or `test/...`. Maintainers pushing branches directly to the upstream repository use `update-*` branch names per repository ruleset conventions.)*

3. **Write clear commits**: Follow [Conventional Commits](https://www.conventionalcommits.org/) subjects where possible (e.g., `fix(tools): validate hyphen across Jan-Mar fiscal years (#29)`, `feat(tax): add marginal relief breakdown`, `docs: clarify offline dataset setup`). Keep commits atomic and scoped to the task.
4. **Open a PR against `main`**:
   - Complete every section of [.github/pull_request_template.md](.github/pull_request_template.md).
   - Link issues with closing keywords (`Closes #123` / `Fixes #123`).
   - Do not modify unrelated files, lockfiles, or release artifacts unless your issue requires it.
   - Respond constructively to review feedback and wait until all CI checks pass green before requesting re-review.

---

## Quality Gates & Local Verification

All pull requests run full automated CI checks ([.github/workflows/ci.yml](.github/workflows/ci.yml)). Run these locally before pushing:

- **Lint & formatting**:
  - `ruff check .` (rules: `E`, `F`, `I`, `B`, `UP`, `C90`, `N`; line length `100`; max McCabe complexity `15`)
  - `ruff format --check .`
- **Documentation links**:
  - `python scripts/check_relative_links.py` — validates every relative Markdown link across the repository
- **Strict type checking**:
  - `mypy src` — `strict = true` across all modules in `src/`
- **Tests & coverage**:
  - `pytest --cov=mcp_india_stack --cov-branch --cov-report=term-missing --cov-fail-under=80`
  - All tests must pass with **zero skipped** (`@pytest.mark.skip`), **zero xfailed** (`@pytest.mark.xfail`), and `>= 80%` branch coverage (verified via `-rs` and Guard G20).
- **Architectural regression guards (G01–G21)**:
  - `pytest tests/test_regression_guards.py -v`
- **Security & supply-chain checks**:
  - `bandit -r src -ll -ii` — must pass with zero Medium/High findings
  - `python scripts/audit_allowlist.py` & `pip-audit -r requirements.txt` — dependency CVE scan (must pass cleanly with allowlist flags if any)
  - `python scripts/check_lock.py` — verifies `requirements.txt` matches `pyproject.toml` with zero drift
  - `python -m mcp_india_stack.server --verify-data` — verifies Ed25519 dataset manifests
- **Distribution smoke test**:
  - `python scripts/smoke_wheel.py --constants tests/constants.py` (when changing packaging, server startup, or tool registration)

---

## Architecture, Security & Design Rules

Review these project invariants before designing your PR:

1. **Offline-First & Zero Network Leaks**:
   - Tools marked `network="none"` must execute 100% offline with zero sockets or HTTP clients.
   - Do **not** import network libraries (`httpx`, `requests`, `urllib.request`, `aiohttp`, `yfinance`, etc.) inside `src/mcp_india_stack/utils/` (Guard G05).
   - Keep `yfinance` isolated inside `src/mcp_india_stack/tools/market_data/yfinance_provider.py` (Guard G12).
   - All unit/integration tests must run completely offline with sockets mocked or disabled.
2. **Privacy (DPDP Act Compliance) & Secrets Hygiene**:
   - Never log or return raw 12-digit Aadhaar numbers; always mask to the last 4 digits (`XXXXXXXX1234`).
   - Never commit API keys, bearer tokens, private keys, or synthetic "trusted" certificates to the repository or test fixtures (see [docs/trust_anchors.md](docs/trust_anchors.md)). Tests requiring keys or certificates must generate ephemeral keypairs dynamically in memory or `tmp_path`.
   - Never add bare `# nosec` comments; every suppression must follow `# nosec: BXXX - concise technical reason` (Guard G20).
   - Report suspected security vulnerabilities privately per [SECURITY.md](SECURITY.md) instead of opening public issues or PRs.
3. **Middleware, Server & Input Bounds**:
   - Do **not** register `@mcp.tool` decorators directly in `src/mcp_india_stack/server.py`, and keep `server.py` at or below `705` lines (Guard G10).
   - Keep telemetry opt-in/pseudonymized (G07), clamp bulk worker counts (G03), preserve strict SSRF and path-traversal guards on registry/fixture providers, and validate HTTP request bounds cleanly (G21).

---

## Adding or Modifying MCP Tools

When adding a new MCP tool, you must satisfy every parity and regression guard:

1. **Core module**: Implement business logic in a dedicated submodule under `src/mcp_india_stack/tools/`.
2. **Thin registration wrapper (G11)**: Register the tool in the matching domain module under `src/mcp_india_stack/registrations/*.py`. Wrappers must contain `<= 3` statements (ignoring docstrings), no loops, no `ThreadPoolExecutor`, and no large literals.
3. **Permission & Network classification (G08)**:
   - Map the tool in `TOOL_TIERS` in `src/mcp_india_stack/app.py` to a valid `PermissionTier` (`READ_ONLY`, `COMPUTE`, `VALIDATE`, `INITIATE`, `SUBMIT`). Tools in `INITIATE` or `SUBMIT` are gated behind `MCP_INDIA_STACK_ENABLE_ELEVATED_TOOLS=1`.
   - Map the tool in `TOOL_NETWORK` (`"none"`, `"optional"`, or `"required"`) in `src/mcp_india_stack/app.py`.
4. **Shared helpers (G09) & Authenticity envelope**:
   - Reuse helpers from `src/mcp_india_stack/normalization.py` and `build_response` in `src/mcp_india_stack/utils/responses.py`.
   - For verifying tools, attach the standard `authenticity` envelope using `src/mcp_india_stack/authenticity/` (see [docs/authenticity.md](docs/authenticity.md)).
5. **Test & README parity (G03, G19)**:
   - Update `EXPECTED_TOOL_COUNT_ELEVATED_OFF` / `EXPECTED_TOOL_COUNT_ELEVATED_ON` in `tests/constants.py` if adding/removing tools.
   - If the tool is part of the core schema parity suite, add it to `SCHEMA_TOOLS` in `tests/constants.py`.
   - Update the tool count and **Tool Catalog** in [README.md](README.md) so `tests/test_g03_readme_drift.py` passes.
   - Update golden manifest snapshots in `tests/golden/tool_manifest.json` when tool manifests change (`tests/test_golden_outputs.py`).

---

## Managing Dependencies & Lockfile Regeneration

We use `uv` for reproducible, universal dependency locking across platforms (`Python >= 3.10`).

Only touch dependencies if your assigned issue specifically requires it. If you add or bump dependencies in `pyproject.toml`, regenerate `requirements.txt`:

```bash
uv pip compile pyproject.toml --extra dev --python-version 3.10 --universal -o requirements.txt
```

Verify that the lockfile is clean and free of drift:

```bash
python scripts/check_lock.py
```

Commit both `pyproject.toml` and `requirements.txt` in your PR.

### Dependabot Configuration

Dependabot is configured for GitHub Actions (`.github/dependabot.yml` with `github-actions`), not `pip`. Python dependencies are locked universally via `uv`, audited via `pip-audit` against `.pip-audit-ignore.toml`, and verified for lock drift on every PR.

### Dependency Audit Allowlist

When an upstream transitive dependency has a known advisory with no patched release yet and no reachable exploit path in this package, it may be temporarily documented in `.pip-audit-ignore.toml` (only with maintainer approval). Every entry requires:

- `id`: Advisory identifier (e.g., `GHSA-...` or `PYSEC-...`)
- `package`: Package name
- `reason`: Technical justification explaining why the risk is mitigated or unreachable
- `review_by`: Expiration date (`YYYY-MM-DD`); expired entries fail CI gates automatically

Validated by `scripts/audit_allowlist.py` and `tests/test_audit_allowlist.py`.

---

## Versioning & Release Policy

`mcp-india-stack` follows [Semantic Versioning (`MAJOR.MINOR.PATCH`)](https://semver.org/):

- **`PATCH` (`0.8.x`)**: Backwards-compatible bug fixes, security patches, dataset signature/checksum refreshes, and documentation updates.
- **`MINOR` (`0.x.0`)**: New backwards-compatible MCP tools, resources, or authenticity capabilities.
- **`MAJOR` (`x.0.0`)**: Breaking changes to MCP tool names, parameters, or response contracts.

Contributors should **not** bump package version numbers in feature or bugfix PRs unless explicitly cutting a release. Version bumps must stay synchronized across `pyproject.toml`, `src/mcp_india_stack/__init__.py`, [README.md](README.md), [CHANGELOG.md](CHANGELOG.md), `src/mcp_india_stack/utils/changelog.py`, [docs/deployment.md](docs/deployment.md), `tests/test_server.py`, and `tests/golden/*.json`. Releases are published automatically to PyPI via `.github/workflows/publish.yml` when maintainers push a matching `v*` git tag verified by `scripts/check_tag_version.py`.

---

## Community Conduct & Review Etiquette

- Keep discussions technical, polite, and welcoming to newcomers and experienced maintainers alike.
- Do not ask maintainers for instant or unreviewed merges — all PRs require CI checks to pass and thorough human review (SWoC flags rapid merges `< 10` minutes and disqualifies self-merges).
- After submitting a PR, monitor review comments, resolve requested changes clearly, and keep CI green.
- If a PR has passed all CI checks and been waiting for review, mention `@rehan1020` (default [CODEOWNERS](.github/CODEOWNERS)) politely on the PR thread.
