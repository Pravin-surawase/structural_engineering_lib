---
owner: Main Agent
status: active
last_updated: 2026-12-20
doc_type: guide
complexity: intermediate
tags: []
---

# Release Ledger

**Type:** Reference
**Audience:** Maintainers
**Status:** Approved
**Importance:** Critical
**Version:** 1.0.0
**Created:** 2025-12-01
**Last Updated:** 2026-12-20

---

This document serves as the **immutable source of truth** for project releases.
Entries here represent "locked" versions that have been verified and approved.
**Rule:** Agents may ONLY append to this file. Never edit or delete past entries.

---

## Release Process

Use the [current release process](#current-release-process-29-october-2026)
and the selected [S5/S6 candidate plan](../planning/library-usability-improvement.md#s5-s6-efficient-artifact-and-release-plan--29-october-2026).
The older Alpha-only procedures below are retained historical instructions;
they do not select the current version or override the current normal/Alpha
policy and exact-target publication authorization.

### Historical Alpha publication policy

`v0.23.1a2` is the currently published Alpha development preview. It is a
historical release identifier and remains case-qualified; it does not imply
complete IS 456 coverage or professional design approval.

All future public Alpha publications use PEP 440 Alpha identifiers:

- Package version: `X.Y.ZaN` (for example, `0.24.0a1`).
- Git tag: `vX.Y.ZaN` (for example, `v0.24.0a1`).
- Evaluation install: pin the exact identifier, for example
  `pip install structural-lib-is456==0.24.0a1`. Pip does not select
  prereleases by default from a range; use an exact pin (or `--pre` only when
  that behaviour is intentional).

The current `0.23.0` metadata is not bumped merely to adopt this policy. The
release tooling rejects a future bare `X.Y.Z` production publication so the
Alpha status cannot be obscured by a stable-looking version.

GitHub Pages is not configured for this repository as of this policy update.
The documentation workflow therefore validates a strict local MkDocs build; it
does not claim to deploy a public site. The owner must enable Pages, choose the
deployment source, and verify the resulting URL before a Pages URL is added to
public metadata.

### Owner authorization holds

Only the owner may authorize Pages settings, a tag, TestPyPI or PyPI
publication, or GitHub Release creation. PR integration follows the repository
Git workflow and still requires the exact reviewed head, required green checks,
and no unresolved blocker. Alpha publication evidence does not grant qualified
structural-engineering approval; that review remains a separate owner and
qualified-engineer decision.

### Historical Alpha maintainer procedure

1. **Run preflight checks:**
   ```bash
   .venv/bin/python scripts/release.py preflight 0.X.YaN
   ```
   Validates the Alpha identifier, checks pyproject.toml/package.json/CITATION.cff
   consistency, runs pytest, and ensures no uncommitted changes.

2. **Have Codex create the release task branch and connected GitHub PR.**

3. **Bump version (automated):**
   ```bash
   .venv/bin/python scripts/release.py run 0.X.YaN --no-open
   ```
   This updates `pyproject.toml`, `package.json`, `CITATION.cff`, and all docs
   with the new version. Includes semver validation, rollback on failure, and
   pattern warnings for stale references.

4. **Edit CHANGELOG.md** with release notes

5. **Edit docs/getting-started/releases.md** with release entry

6. **Have Codex review and commit the scoped release changes** with
   `chore: release v0.X.YaN`.

7. **Have Codex push and update the connected PR.** Merge is permitted only for
   the unchanged reviewed head after required checks pass and no blocker remains.

8. **After explicit user approval, have Codex tag and push** (triggers
   `publish.yml` → validate → build → publish to PyPI):
   ```bash
   git tag v0.X.YaN && git push origin v0.X.YaN
   ```
   The CI pipeline runs a `validate` job (tests + tag-version check) before
   building and publishing.

9. **Verify published package:**
   ```bash
   .venv/bin/python scripts/release.py verify --version 0.X.YaN --source pypi --skip-cli
   ```

### Historical Alpha TestPyPI procedure

Use workflow_dispatch for a candidate version in `X.Y.ZaN` format:
1. Go to Actions → Publish Release → Run workflow.
2. Enter the exact Alpha version from package metadata; this path publishes to
   TestPyPI only.
3. Test with an exact pin: `pip install -i https://test.pypi.org/simple/
   structural-lib-is456==X.Y.ZaN`.

---

## v0.23.0 — Supported IS 456 RC Core (2026-08-10)

**Status:** ✅ Alpha development preview published to PyPI and GitHub Releases on 2026-08-10
**Source basis:** IS 456:2000 consolidated through Amendment 5, reaffirmed
2021, with Amendment 6 (June 2024) reviewed by route
**Scope:** Case-qualified beam, rectangular-column, isolated-footing, and solid
slab workflows; not complete IS 456 coverage or professional approval

Qualified structural-engineering review is deliberately cumulative and deferred
until the owner declares the stable/engineering-use scope complete. It is not a
per-packet or Alpha publication gate; this release remains a case-qualified
development preview without a professional-approval claim.

**Highlights:**
- Correct two-axis column slenderness and minimum-eccentricity enforcement.
- Explicit isolated-footing bearing and dowel load transfer.
- Simply supported one-way slab design/detailing and one accepted-coefficient
  interior two-way slab flexure case.
- 116-symbol public service manifest and 62 FastAPI HTTP endpoints.
- Metadata-only public clause registry with protected sources excluded.
- Exact-artifact hashes, inventories, clean-install UAT, SBOM, and Trusted
  Publishing gates in the release workflow.
- Native Codex Git/GitHub workflow with unsafe custom lifecycle wrappers and
  enforcement hooks retired.

**Verification:** Production run `31332420554` built from tag `v0.23.0` at
`3f880d5b`; public PyPI UAT passed 5,406 tests, 51 skipped, 6 deselected plus
installed CLI workflows. React 147 tests/lint/build and canonical gate 29/29
passed before release.

**Full changelog:** See [CHANGELOG.md](../../CHANGELOG.md#0230--2026-08-10)

---

## v0.21.6 — API Quality & Introspection (2026-04-07)

**Highlights:**
- `check_code("IS456")` self-validation function
- `show_versions()` diagnostic utility
- OpenAPI baseline drift check in CI
- 8 external audit fixes (ETABS import, SmartDesigner CLI, packaging)
- Function limitation docs added to 22 IS 456 functions
- 5143 tests, 69 golden vectors, 18 contract tests

**Full changelog:** See [CHANGELOG.md](../../CHANGELOG.md#0216--2026-04-07)

---

## v0.21.5
**Date:** 2026-04-06
**Status:** ✅ Released
**Mindset:** Test Coverage & Regression Prevention

### v0.21.5 — 2026-04-06 (Test Coverage & Regression Prevention)
- **42+ golden vector baselines** — beam (9), column (20), footing (13) with `@pytest.mark.golden`
- **18 contract tests** — API surface stability for column, footing, torsion APIs
- **conftest.py golden_vectors fixture** — session-scoped SP:16 reference data
- **CI golden gate** — dedicated `pytest -m golden` step in GitHub Actions
- **71 report/3D edge case tests** — XSS escaping, fallback HTML, minimum dimensions, dense rebar
- **99% branch coverage** on `codes/is456/` (19 targeted tests)
- **Response envelope fix** — `unwrapResponse()` across 16 React API calls
- **@clause("34.1")** added to `size_footing()`

---

## v0.21.4
**Date:** 2026-04-05
**Status:** ✅ Released
**Mindset:** P0/P1 Sprint + External Audit Fixes

### v0.21.4 — 2026-04-05 (P0/P1 Sprint + External Audit Fixes)
- **49 bare except blocks fixed** — replaced with specific exception types across 11 routers
- **18 @clause decorators** added to footing + serviceability functions for IS 456 traceability
- **62 FastAPI tests** added across 6 new test files covering 7 routers
- **God module split** — services/api.py split into beam_api.py (1895L), column_api.py (1387L), common_api.py (230L)
- **WCAG AA** — form accessibility: aria-required, aria-invalid, aria-describedby, fieldset+legend across 4 components
- **API response standardization** — all endpoints return `{"success": true, "data": {...}}` via success_response()/error_response() wrappers (9 routers)
- **Column exports** — 6 column functions + EndCondition enum now at top-level package
- **Clause DB completion** — 7 missing clause/annex/figure entries added, clause_refs field on result dataclasses
- **17 MagicMock replacements** — real dataclass fixtures in test_calculation_report, test_testing_strategies
- 4758 tests passing, zero import warnings, 17/17 CI checks green

---

## v0.21.3
**Date:** 2026-04-05
**Status:** ✅ Locked & Verified
**Mindset:** External Audit Fixes — Security, Testing, API Ergonomics

### v0.21.3 — 2026-04-05 (External Audit Fixes)
- **23 external audit findings resolved** — security hardening, API ergonomics, testing infrastructure
- Security: global rate limiter, error sanitization (28 str(e)), WebSocket validation, CORS from settings
- Testing: API stability tests, import silence test, e2e pipeline test, repo_only marker
- IS 456: torsion D_mm parameter (Cl 14.3), bearing stress enhancement (Cl 34.4), SCWB check (IS 13920 Cl 7.2.1)
- New: `build_detailing_input()` factory, `.to_dict()` on core dataclasses, lazy module loading
- Docs: "Which API?" decision doc, task-oriented README, e2e example script
- Fix: CI publish workflow test imports

---

## v0.21.2
**Date:** 2026-04-05
**Status:** ✅ Locked & Verified
**Mindset:** Packaging Quality + External Audit Fixes

**Key Changes:**

Packaging quality release addressing external audit findings. All design calculations are unchanged — fixes are distribution and documentation only.

**Fixed - PyPI Wheel:**
- Missing `clauses.json` in wheel — IS 456 clause traceability now works from pip-installed package (was silently degrading to empty results)
- Silent exception swallowing in traceability.py — bare `except Exception` narrowed to specific exceptions with `warnings.warn()` on fallback
- Over-broad package discovery — `tests/`, `examples/`, `scripts/` excluded from wheel via explicit `include`/`exclude` patterns in pyproject.toml

**Fixed - Documentation:**
- Inaccurate README claims — replaced `optimize_pareto_front()` reference (not in public API) with accurate `optimize_beam_cost()` entry
- Duplicate README heading — merged two `## New in v0.21.0` sections

**Added:**
- Packaging verification tests (`test_packaging.py`) — validates `clauses.json` accessibility, clause lookup, and package scope
- Python version guidance — README now notes Python 3.11+ requirement
- MANIFEST.in update — `clauses.json` included for sdist builds

---

## v0.21.1
**Date:** 2026-04-05
**Status:** ✅ Locked & Verified
**Mindset:** Audit Hardening + Accessibility + CI Reliability

**Key Changes:**

**Fixed - Column Design Bug:**
- Column uniaxial `is_safe` rounding consistency — flag now computed from the same rounded `utilization_ratio` displayed to users, preventing edge-case inconsistency at utilization ≈ 1.0

**Fixed - CI Hardening:**
- Closed remaining escape hatches in `finish_task_pr.sh` that could allow merging with failing CI checks
- Fixed React Validation CI (added hook mocks) and Docker Build CI (JWT_SECRET_KEY env var)

**Improved - Audit Grade B- → B+:**
- Resolved all 5 P0 findings, all 20 P1 findings, and 38/52 P2 findings
- Input validation hardening with enhanced boundary checks across structural modules
- Accessibility improvements: ARIA labels, skip-to-content link, keyboard navigation
- P2 batch fixes (Batches 1-5) covering error handling, documentation, test coverage

---

## v0.21.0
**Date:** 2026-04-04
**Status:** ✅ Locked & Verified
**Mindset:** Complete Column Design + Footing Foundation + Security Hardening

**Key Changes:**

**Added - Complete Column Design (IS 456 Cl 25-39, IS 13920 Cl 7):**
- 14 column design functions covering short, long, uniaxial, biaxial, helical, and ductile detailing
- IS 13920 Cl 7 seismic ductile detailing for columns
- P-M interaction curve generation, effective length, classification, and eccentricity
- 515+ column-specific tests passing

**Added - Footing Design Foundation (IS 456 Cl 31.6, 34):**
- 4 footing design modules for isolated footing analysis
- One-way shear, two-way punching shear, and bearing pressure checks
- 61 footing-specific tests passing

**Added - IS 456 Beam Restructure (Phase 1.5):**
- Modular beam code organization for maintainability
- Enhanced Shear design per Cl 40.3
- Steel stress-strain model per IS 456 Fig 23

**Added - Agent Evolver Infrastructure:**
- 16 custom VS Code agents with role-based permissions
- 10 agent skills (session management, safe file ops, API discovery, etc.)
- NLP-based prompt router for task → agent routing
- Parity dashboard for IS 456 clause/endpoint/test coverage

**Changed - Security Hardening:**
- CWE-209 error message sanitization across all endpoints
- PyJWT migration replacing deprecated JWT dependencies
- Input validation audit across system boundaries

**Changed - Git Workflow Hardening (13/14 Phases):**
- Comprehensive commit hook enforcement
- Safe push/pull with conflict detection
- PR requirement enforcement with bypass prevention

**Changed - Variable Naming Standardization:**
- 21 field names standardized across Python core, FastAPI models, and React types
- Consistent naming: `b_mm`, `d_mm`, `fck`, `fy` across all layers

**Stats:**
- 3,401+ tests passing
- 59 API endpoints across 13 routers
- 68 public API functions + 15 internal helpers

---

## v0.17.0
**Date:** 2026-01-13
**Status:** ✅ Locked & Verified
**Mindset:** Professional API Features + Debug Infrastructure + Documentation Excellence
**Commits:** `a2587da` (Phase 1+2), `70da224` (IMP-02/03), `87c137f` (fixes), `234ac4b` (release), `d1610ff` (docs)

**Key Changes:**

**Added - Professional API Features:**
- `BeamInput` dataclasses for flexible input handling (TASK-276)
- Professional calculation report generation module (TASK-277)
- Verification and audit trail module for compliance tracking (TASK-278)
- Engineering testing strategies module with benchmark framework (TASK-279)

**Added - Debug & Diagnostics Infrastructure:**
- `scripts/collect_diagnostics.py` - Creates timestamped diagnostic bundles (5 min → 10 sec)
- `scripts/generate_api_manifest.py` - Generates/validates API manifest with 38 public symbols
- `scripts/check_scripts_index.py` - Validates canonical control/context coverage for every top-level script
- `docs/reference/api-manifest.json` - Complete API surface documentation
- Diagnostics reminders in `agent_start.sh` and `end_session.py`
- Debug snapshot checklist in handoff documentation

**Added - Documentation Metadata System (TASK-458):**
- Added metadata headers to 50+ documentation files
- `scripts/create_doc.py` - Creates new docs with proper metadata
- `scripts/check_doc_metadata.py` - Validates metadata in pre-commit
- Standardized Type, Audience, Status, Importance, Version fields

**Added - Documentation Consolidation (TASK-457):**
- Archived 91 session/task docs from streamlit_app/docs (98% reduction: 93 → 2 files)
- Archived 26 completed research files with 180 link fixes
- `scripts/consolidate_docs.py` - Improved consolidation workflow
- Reduced documentation sprawl significantly

**Changed - Git Workflow Automation:**
- Added enforcement hook blocking manual git commands
- Improved error clarity with 'why' and recovery guidance
- Policy-aware merge with `--force` mode for batched commits
- Removed manual git examples from active documentation

**Changed - Pre-commit Hooks:**
- Added API manifest validation hook
- Added scripts index validation hook
- Added doc metadata check (warning mode)
- Skip research folder in filename validation

**Fixed:**
- Streamlit import checker: added `--skip-known` flag to reduce false positives
- CI: skip research folder in filename validation for legacy naming
- Fixed invalid 'local' keyword in `finish_task_pr.sh`
- Pre-commit whitespace and line ending fixes across 15 files
- Ruff UP038 fixes in test files (use `X | Y` in isinstance)

**Impact Metrics:**
- Diagnostics collection: 5 min → 10 sec (96% faster)
- API breakage detection: Post-CI → Pre-commit (earlier)
- Documentation: 50+ files with metadata, 91 files archived
- All 2598 tests passing
- 128 automation scripts indexed
- 38 public API symbols tracked

---

## v0.16.6
**Date:** 2026-01-12
**Status:** ✅ Locked & Verified
**Mindset:** Python 3.11 Baseline - Modern Python, faster CI, cleaner codebase
**Key Changes:**
- **Python 3.11 Baseline:** Minimum Python version raised from 3.9 to 3.11
- **CI Optimization:** Test matrix reduced from 4 versions to 2 (50% faster CI)
- **Type Hint Modernization:** PEP 604 syntax (`X | None` instead of `Optional[X]`)
- **Pre-commit Updates:** All local hooks use `.venv/bin/python` for 3.11 compatibility

**Developer Requirements:**
- Python 3.11+ required locally (`brew install python@3.11` on macOS)
- Virtual environment should be recreated with Python 3.11

**New Scripts:**
- `scripts/check_python_version.py` - Validates Python version consistency across project
- `scripts/add_future_annotations.py` - Helper to add `from __future__ import annotations`

**Tests:** 2430 passing on Python 3.11

---

## v0.17.5
**Date:** 2026-01-14
**Status:** ✅ Locked & Verified
**Mindset:** Multi-Objective Optimization + API Validation
**Tag:** v0.17.5

**Key Changes:**
- NSGA-II multi-objective optimizer for Pareto-optimal beam designs
- Cost optimizer UI enhancements with Pareto scatter + best-by-objective views
- API signature validation in pre-commit + CI
- Added optimizer tests for non-dominated sorting + crowding distance

**Tests:** 1317 passing (per tag notes)

---

## v0.16.5
**Date:** 2026-01-11
**Status:** ✅ Locked & Verified
**Mindset:** Developer Experience & Automation - Workflow efficiency and multi-code foundation
**Key Changes:**
- **Unified Agent Onboarding:** Single `./scripts/agent_start.sh` command replaces 4-command workflow (90% faster)
- **Folder Structure Governance:** 115 validation errors → 0, CI-enforced folder limits, comprehensive V2.0 spec
- **Git Workflow Automation:** 90-95% faster commits (45-60s → 5s), parallel fetch, incremental whitespace checks
- **Multi-Code Foundation:** New `core/` and `codes/` architecture ready for ACI 318/EC2 support
- **IS 456 Module Migration:** All 7 modules reorganized under `codes/is456/` (3,048 lines, zero breaking changes)
- **Documentation Quality:** 789 internal links validated, zero orphan files, semantic READMEs in all folders
- **103 Automation Scripts:** Safe file operations, link validation, governance compliance, migration tools

**New Infrastructure:**
- `scripts/agent_start.sh` (164 lines) - Unified onboarding replacing 4 commands
- `docs/guidelines/folder-structure-governance.md` (272 lines) - V2.0 governance spec
- `scripts/safe_file_move.py` (200+ lines) - Automated link-safe file operations
- `scripts/check_governance.py` - CI-enforced folder validation
- `Python/structural_lib/core/` - Code-agnostic base modules (geometry, materials)
- `Python/structural_lib/codes/is456/` - IS 456 module namespace (7 modules)

**Tests:** 2392 passed (all categories), maintained 86% coverage
**Commits:** ~25 commits across 7 session parts
**PRs:** #323, #326, #327, #328, #329, #330

**Impact:**
- Agent onboarding: 4 commands → 1, ~30s → ~3s (90% faster)
- Commit speed: 45-60s → 5s (90-95% improvement)
- Documentation: Zero broken links (789 validated)
- Folder hygiene: Root files 14 → 9 (below CI limit of 10)
- Multi-code ready: Foundation for ACI 318/EC2 support
- Repository health: 115 governance issues → 0

---

## v0.16.0
**Date:** 2026-01-08
**Status:** ✅ Locked & Verified
**Mindset:** Streamlit UI Excellence + API Convenience
**Key Changes:**
- **Streamlit UI Phase 2 Complete:** Dark mode (theme_manager.py), loading states (loading_states.py), chart enhancements (plotly_enhancements.py)
- **API Convenience Layer:** `design_and_detail_beam_is456()`, `generate_summary_table()`, `quick_dxf()`, `quick_dxf_bytes()`
- **UI Component Testing:** 70+ new tests for theme management, loading states, and visualizations
- **Developer Experience:** One-liner functions for common Streamlit integration patterns
- **Serialization Support:** `to_dict()`, `from_dict()`, `to_json()` methods on `DesignAndDetailResult`
- **Repository Hygiene:** Cleaned up 3 merged worktrees and remote branches

**New Files:**
- `streamlit_app/utils/theme_manager.py` (325 lines) - Dark mode with session persistence
- `streamlit_app/utils/loading_states.py` (494 lines) - Professional loading animations
- `streamlit_app/utils/plotly_enhancements.py` (383 lines) - Chart theme integration
- `streamlit_app/tests/test_theme_manager.py` (278 lines, 20+ tests)
- `streamlit_app/tests/test_loading_states.py` (407 lines, 40+ tests)
- `streamlit_app/tests/test_plotly_enhancements.py` (350 lines, 30+ tests)

**Tests:** 2370+ passed (includes 70+ new UI tests, 16 API convenience tests)
**PRs:** #286 (API convenience), #287 (UI-003/004/005)

**Impact:**
- Professional dark mode UX with accessibility compliance (WCAG 2.1 AA)
- Enhanced developer productivity with convenience API functions
- Improved Streamlit integration patterns (one-liners for common tasks)
- Complete UI modernization foundation (UI-001 through UI-005 done)
- Ready for Phase 3 feature expansion

---

## v0.15.0
**Date:** 2026-01-07
**Status:** ✅ Locked & Verified
**Mindset:** Code Quality Excellence — Enterprise-grade standards with comprehensive tooling
**Key Changes:**
- **License Compliance:** SPDX headers on all 73 files (100% coverage)
- **Type Safety:** PEP 585/604 modernization (398 issues resolved), `disallow_untyped_defs` enabled
- **Code Quality:** Zero ruff errors (down from 91), 9 linting rule categories
- **Test Organization:** 5-category structure (unit/integration/regression/property/performance), 2270 tests
- **Performance Tracking:** 13 benchmarks baseline established with pytest-benchmark
- **Documentation:** Complete docstrings for api.py + core modules, architecture diagrams, 450+ page automation catalog
- **Smart Features:** SmartDesigner unified dashboard, multi-design comparison, cost-aware sensitivity
- **Git Workflow:** PR-first enforcement, audit logging, comprehensive testing suite
- **TypedDicts Phase 1:** BarDict and StirrupDict for type-safe reinforcement data

**Tests:** 2270 passed (all categories), 13 benchmarks
**Coverage:** 86% (6 modules >90%, 8 modules 80-90%)
**PRs:** #256-#276, #263-#273

**Impact:**
- Industry-leading code quality (0 lint errors, modern type hints, 100% license compliance)
- Professional test infrastructure (organized, benchmarked, comprehensive)
- Enhanced developer experience (complete docs, automated workflows, clear standards)
- Advanced design intelligence (smart analysis, comparison tools)
- v1.0-ready foundation (deprecation policy, type safety, contract testing)

---

## v0.14.0
**Date:** 2026-01-06
**Status:** ✅ Locked & Verified
**Mindset:** Foundation Hardening — Professional-grade engineering practices
**Key Changes:**
- **Contract testing:** Prevents accidental API breaking changes (6 tests protecting API surface)
- **Validation utilities:** 8 reusable validators reducing code duplication by ~30%
- **Deprecation policy:** Safe evolution with `@deprecated` decorator following NumPy/pandas patterns
- **Error handling:** 5-layer architecture documented in CONTRIBUTING.md, 17 silent failures eliminated
- **Type safety:** Stricter mypy checks (`warn_return_any`, `strict_optional`, `warn_redundant_casts`)
- **Research documentation:** 5 comprehensive reports (5,800+ lines) covering CS best practices, backward compatibility, modern tooling, implementation roadmap, and VBA deprecation strategy
- **Git workflow:** Pull-first workflow and pre-commit hooks prevent merge conflicts
- **Test improvements:** 2200 tests (+160), 86% coverage (+2%), 10 modules at 100% coverage

**Tests:** 2269 passed (up from 2200)
**Coverage:** 86% (up from 84%)
**PRs:** #247, #248, #249, #250

**Impact:**
- Eliminates fear of AI agents breaking existing code (contract tests)
- Professional-grade error handling and validation patterns
- Foundation now ready for v1.0 with safe deprecation path
- Addresses CS knowledge gaps with comprehensive research

---

## v0.13.0
**Date:** 2025-12-31
**Status:** ✅ Locked & Verified
**Mindset:** Insights Foundation — Advisory intelligence for beam design
**Key Changes:**
- **Insights module:** Complete `structural_lib.insights` package with three advisory features:
  - `quick_precheck()` — Heuristic validation before full design (~1ms)
  - `sensitivity_analysis()` — Identify critical parameters and robustness scoring
  - `calculate_constructability_score()` — Ease of construction assessment (0-100 scale)
- **CLI integration:** New `--insights` flag for `design` command exports insights to JSON
- **Verification pack:** 10 benchmark cases with JSON-driven parametrized tests
- **Documentation:** User guide, API reference, and Colab examples for all insights features
- **Side-face reinforcement:** IS 456 Cl 26.5.1.3 check for beams with D > 750mm

**Tests:** 2200 passed
**PRs:** #224, #226, #230, #233, #234, #235, #236

---

## v0.12.0
**Date:** 2025-12-30
**Status:** ✅ Locked & Verified
**Mindset:** Library-First API Expansion + DXF/BBS Quality
**Key Changes:**
- **Library-first APIs:** `validate_*`, `compute_detailing`, `compute_bbs`, `export_bbs`, `compute_dxf`, `compute_report`, `compute_critical`.
- **New CLI helpers:** `validate` and `detail` subcommands for schema checks and detailing JSON export.
- **DXF/BBS quality:** bar mark consistency checks, DXF content tests, title block context, render workflow.
- **Docs & examples:** README + Colab workflow refreshed for report/critical/detail usage.

**Tests:** 1958 passed, 91 skipped
**PRs:** #193, #194, #195, #196

## v0.11.0
**Date:** 2025-12-29
**Status:** ✅ Locked & Verified
**Mindset:** Visual v0.11 Complete (Reports + Packaging)
**Key Changes:**
- **V04–V07 HTML report visuals:** Cross-section SVG, input sanity heatmap, stability scorecard, units sentinel.
- **V08 batch packaging:** `report` supports `design_results.json` and `--batch-threshold` for folder output.
- **V09 golden fixtures:** Deterministic HTML outputs locked by golden-file tests.
- **Docs:** README, Colab workflow, and API reference updated for report/critical usage.

**Tests:** 1958 passed, 91 skipped
**PRs:** #151, #153, #154, #155, #156

---

## v0.10.7
**Date:** 2025-12-29
**Status:** ✅ Locked & Verified
**Mindset:** Visual Layer Phase 1 (Critical Set)
**Key Changes:**
- **Critical Set CLI (V03):** New `critical` subcommand exports sorted utilization tables (CSV/HTML) with `--top` filter and `data-source` traces for auditability.
- **Report foundations:** `report.py` skeleton + `load_job_spec()` helper underpin report pipelines.
- **CLI discoverability:** `report` subcommand scaffold added ahead of SVG/report deliverables.
- **Docs:** AI context, TASKS, next-session brief refreshed for v0.10.7.

**PRs:** #147

---

## v0.10.6
**Date:** 2025-12-28
**Status:** ✅ Locked & Verified
**Mindset:** Complete Structured Validation
**Key Changes:**
- **W5 Structured Validation:**
  - New error codes: `E_INPUT_010-016` for d_dash, min_long_bar_dia, and flanged beam inputs
  - New `E_FLEXURE_004` for d' too large in doubly reinforced design
  - Structured validation in `design_doubly_reinforced()` and `design_flanged_beam()`
  - Validation in `check_beam_ductility()` for d, fck, fy, min_long_bar_dia
- **Docs:** Solo maintainer guide, beginner learning path, improved error schema docs
- **CLI:** Improved error messages

**Note:** v0.10.5 was not published to PyPI. This release includes all v0.10.5 changes.

**PRs:** #81, #94, #112, #113, #114, #115

---

## v0.10.5
**Date:** 2025-12-28
**Status:** ✅ Locked & Verified
**Mindset:** Structured Error Schema
**Key Changes:**
- **New errors.py module:** `DesignError` dataclass with code/severity/message/field/hint/clause
- **Core integration:** Structured errors in `design_singly_reinforced()`, `design_shear()`, `check_beam_ductility()`
- **FlexureResult/ShearResult/DuctileBeamResult:** Added `errors: List[DesignError]` field
- **29 new tests:** Comprehensive error schema validation
- **Error catalog:** 20+ error codes with hints and IS 456 clause references

**Breaking Changes:**
- `ductile.check_geometry()` now returns 3 values: `(valid, message, errors)`

**PRs:** #106, #107, #108, #109, #110, #111, #112

---

## v0.10.4
**Date:** 2025-12-28
**Status:** ✅ Locked & Verified
**Mindset:** Developer Automation & Nightly QA
**Key Changes:**
- **Session Automation:**
  - `start_session.py` — Shows status, adds SESSION_LOG entry, lists active tasks
  - `end_session.py` — Pre-handoff checks (uncommitted files, doc freshness, log completeness)
  - `check_handoff_ready.py` — Deep doc freshness validation
- **Nightly QA Workflow:**
  - Full test suite + CLI smoke test (design → bbs → dxf → job)
  - Artifact upload + auto-issue on failure
  - Scheduled 11:30pm IST daily
- **Docs & Tasks:**
  - Updated copilot-instructions with session workflow
  - Added TASK-090/091/092 to backlog
  - Private `/docs/learning/` gitignored
**Tests:** 1958 passed, 91 skipped
**Coverage:** 92% branch

---

## v0.10.3
**Date:** 2025-12-28
**Status:** ✅ Locked & Verified
**Mindset:** Multi-Agent Review Phase 1+2 + CI Improvements
**Key Changes:**
- **Multi-Agent Repository Review:**
  - Branch coverage gate (`--cov-branch --cov-fail-under=85`)
  - Pytest timeout (15 min)
  - CODEOWNERS file added
  - IS 456 Cl. 38.1 clause comment for Mu_lim formula
  - `design_shear()` docstring complete
  - `__all__` export list in api.py
  - Golden vector source documentation
  - Shear section complete in api.md
  - Review document at `docs/_internal/multi-agent-review-2025-12-28.md`
- **CLI Warning:** Warns when `--crack-width-params` used with multiple beams
- **CI Standardization:** GitHub Actions versions unified to @v6
- **Documentation Polish:** TASKS.md, SESSION_LOG.md, ai-context-pack.md cleaned and reformatted

**Test Results:** 1958 passed, 91 skipped
**PyPI:** `pip install structural-lib-is456==0.10.3`

---

## v0.10.2
**Date:** 2025-12-28
**Status:** ✅ Locked & Verified
**Mindset:** CLI Serviceability + DXF Title Block + Documentation Polish
**Key Changes:**
- **CLI Serviceability Flags (PR #70):**
  - `--deflection` — Level A deflection check (span/depth)
  - `--support-condition` — Support condition option
  - `--crack-width-params` — JSON file for crack width parameters
  - `--summary` — Compact CSV summary output
- **Schema Improvements:**
  - `deflection_status` and `crack_width_status` fields (`not_run` | `ok` | `fail`)
- **DXF Title Block Documentation:**
  - `--title-block` usage documented in CLI reference
- **Getting-Started Simplification:**
  - beginners-guide.md reduced from 631 to 137 lines
  - Python/README.md with dev preview wording
- **New Tests:** 8 CLI tests for serviceability and error paths
- **CI:** Coverage threshold lowered to 90%

**Test Results:** 1760+ passed, 91 skipped
**PyPI:** `pip install structural-lib-is456==0.10.2`

---

## v0.10.1
**Date:** 2025-12-27
**Status:** ✅ Locked & Verified
**Mindset:** Documentation improvements and version sync
**Key Changes:**
- Bumped version references across 19 files
- Fixed README.md PyPI pin example

---

## v0.10.0
**Date:** 2025-12-27
**Status:** ✅ Locked & Verified
**Mindset:** Level B Serviceability + AI/CLI Discoverability + Release Automation
**Key Changes:**
- **Level B Serviceability (TASK-055):** Full curvature-based deflection per IS 456 Cl 23.2 / Annex C
  - 7 new functions: cracking moment, gross/cracked/effective MOI, long-term factor, short-term deflection
  - `DeflectionLevelBResult` dataclass for structured outputs
- **CLI/AI Discoverability (TASK-069-072):**
  - `llms.txt` — AI-friendly summary for LLM tools
  - Enhanced CLI help text with examples
  - CLI reference synced to canonical schema v1
- **Release Automation (TASK-065-068):**
  - `scripts/release.py` — One-command release helper
  - `scripts/check_doc_versions.py` — Doc version drift detector
  - CI doc drift check step
- **Tests:** 1958 passed, 95 skipped

---

## v0.9.6
**Date:** 2025-12-27
**Status:** ✅ Locked & Verified
**Mindset:** Verification examples + API docs UX + Pre-release checklist

---

## v0.9.5
**Date:** 2025-12-27
**Status:** ✅ Locked & Verified
**Mindset:** PyPI launch + docs restructure + release automation
**Key Changes:**
- **Published to PyPI:** Trusted Publishing (OIDC) with GitHub Release auto-creation.
- **Docs restructure:** 7 folders (getting-started, reference, verification, contributing, architecture, planning, cookbook).
- **Project metadata:** `project.urls` added to `pyproject.toml`.

---

## v0.9.4
**Date:** 2025-12-27
**Status:** ✅ Locked & Verified
**Mindset:** Unified CLI + VBA parity + Cutting-stock optimizer
**Key Changes:**
- **Unified CLI:** `python -m structural_lib design|bbs|dxf|job`
- **Cutting-Stock Optimizer:** First-fit-decreasing bin packing for rebar nesting
- **VBA BBS Module:** `M18_BBS.bas` — bar weights, cut lengths, stirrup lengths
- **VBA Compliance Module:** `M19_Compliance.bas` — multi-check orchestration
- **Tests:** 1680+ passed, 9 VBA test suites
- **Docs:** Professional README with pipeline diagram, trust section

---

## v0.9.3
**Date:** 2025-12-26
**Status:** ✅ Locked & Verified
**Mindset:** Code quality hardening before feature expansion.
**Key Changes:**
- **Code Quality Sweep:** 14 targeted fixes across 5 phases:
  - Phase 1: Input validation guards (ZeroDivisionError prevention)
  - Phase 2: Logging for stack trace preservation
  - Phase 3: VBA/Python parity verified + VBA guards added
  - Phase 4: API/doc drift fixed
  - Phase 5: Edge case tests for job_runner and dxf_export
- **Tests:** 1958 passed, 93 skipped
- **VBA:** Guards added to M05_Materials.bas and M10_Ductile.bas

---

## v0.7.0
**Date:** 2025-12-11
**Status:** ✅ Locked & Verified
**Commit Hash:** 8f64d93
**Mindset:** Transitioning from "Usability" (v0.6) to "Deliverables" (v0.7).
*   **Detailing:** Pure-function calculations for IS 456 reinforcement detailing (Ld, lap, spacing).
*   **DXF Export:** CAD-ready drawing generation for shop drawings.
*   **Integration:** CSV/JSON batch processing with CLI for automation.
*   **Strategy:** Python-first implementation with optional ezdxf dependency for DXF generation.
**Key Features:**
- Reinforcement Detailing (`detailing.py`)
  - Development length (Ld) per IS 456 Cl 26.2.1
  - Lap length with zone multipliers (1.5× tension)
  - Bar spacing validation per IS 456 Cl 26.3.2
  - Automatic bar arrangement selection
- DXF Export (`dxf_export.py`)
  - DXF R2010 format with standard layers
  - Beam elevation and section views
  - Automatic dimensioning and callouts
- Excel Integration (`excel_integration.py`)
  - CSV/JSON parsing with flexible key mapping
  - Batch DXF generation with progress tracking
  - Detailing schedule export
  - CLI: `python -m structural_lib.excel_integration`
- Documentation:
  - `docs/specs/v0.7-data-mapping.md`
  - `docs/_archive/planning-completed-2026-03/research-detailing.md`
  - `docs/agent-workflow.md`
- Tests: 1958 passing (31 detailing + 15 integration + 21 original)

## v0.6.0
**Date:** 2025-12-11
**Status:** ✅ Locked & Verified
**Commit Hash:** 48c4c88
**Mindset:** Transitioning from "Core Logic" (v0.5) to "Usability" (v0.6).
*   **Integration:** Bridging the gap between analysis software (ETABS) and our design engine.
*   **Reporting:** Converting raw design data into professional deliverables (Beam Schedules).
*   **Strategy:** We are using a consolidated feature branch because these features are tightly coupled (Import -> Design -> Schedule) and represent a single "Usability" milestone.
**Key Features:**
- ETABS CSV Import (`M13_Integration.bas`)
- Beam Schedule Generation (`M14_Reporting.bas`)
- Robustness Refactoring (Dynamic Columns, Sorting)
- Governance Docs (`git-governance.md`, `mission-and-principles.md`)

## v0.5.0
**Date:** 2025-12-11
**Status:** ✅ Locked & Verified
**Commit Hash:** be04b12b65a0e2c147ec018ea3ba7b826ac5abdc
**Key Features:**
- Excel Workbook Integration (`StructEng_BeamDesign_v0.5.xlsm`)
- Application Layer (`M11_AppLayer.bas`) for Table-to-Library orchestration
- UI Layer (`M12_UI.bas`) with "Run Design" and "Clear" controls
- Setup Script (`M99_Setup.bas`) for automated workbook scaffolding
- Governance: Added DOCS, INTEGRATION, and SUPPORT agents
- Verification: Sample run (B1, 230x450, Mu=150 kN·m, Vu=100 kN, M25/Fe500) returned Ast ≈ 1026 mm², Status OK, shear reinforcement required, stirrups "2L-8mm @ 300 mm", remarks "Doubly Reinforced" as expected.

## v0.4.0
**Date:** 2025-12-11
**Status:** ✅ Locked & Verified
**Commit Hash:** 1e1d3ce45be5e003f7d233ff7c94f9cfc7c9011a
**Key Features:**
- IS 13920 Ductile Detailing (Geometry, Min/Max Steel, Confinement)
- Python Packaging (`pyproject.toml`)
- Excel Add-in (`StructEngLib.xlam`)
- Full Test Coverage (Python + VBA)

## v0.3.0
**Date:** 2025-12-11
**Status:** ✅ Locked
**Key Features:**
- Flanged Beam Design (T/L Sections)
- Neutral Axis analysis (Flange vs Web)
- `Test_Flanged.bas`

## v0.2.1
**Date:** 2025-12-11
**Status:** ✅ Locked
**Key Fixes (Mac VBA Compatibility):**
- Stack corruption fixes for boolean pass-by-value cases.
- Wrapped dimension multiplications in `CDbl()` to avoid overflow.
- Safer test harness assertions in `Test_Structural.bas`.

## v0.2.0
**Date:** 2025-12-11
**Status:** ✅ Locked
**Key Features:**
- Doubly Reinforced Beam Design
- Non-linear stress-strain curve (IS 456 Fig 23)
- Mac VBA Overflow Fixes

## v0.1.0
**Date:** 2025-12-10
**Status:** ✅ Locked
**Key Features:**
- Core Flexure (Singly Reinforced)
- Shear Design (Table 19/20)
- Dual Python/VBA Architecture

---

## v0.7.1
**Date:** 2025-12-15
**Status:** ✅ Locked & Verified
**Commit Hash:** eef6c7d3212b2cc00bccee7cb8a574148157698a
**Mindset:** Hardening the v0.7 deliverables with stronger CI/testing and DXF parity.
**Key Features:**
- CI/test hardening:
  - Expanded Python edge-case coverage and DXF smoke testing.
  - Coverage floor enforced at `--cov-fail-under=92`.
- Packaging:
  - Ensured `structural_lib/py.typed` is included in built distributions.
- VBA DXF:
  - Native DXF R12 export module (`M16_DXF.bas`) + UDF entrypoints + VBA test suite.

## v0.8.0
**Date:** 2025-12-15
**Status:** ✅ Locked & Verified
**Commit Hash:** 8319bc487ad8fab445b19dab00bdd169b4759ec7
**Mindset:** Moving toward production readiness: add serviceability and an Excel-friendly compliance verdict.
**Key Features:**
- Serviceability (Level A):
  - Deflection span/depth check with explicit modifiers and auditable assumptions.
  - Crack width estimate (Annex-F-style) with exposure-driven limits.
  - Python + VBA parity.
- Compliance checker:
  - Multi-case orchestration across flexure + shear (+ optional serviceability) with deterministic governing-case selection.
  - Excel-friendly summary row output.
- Verification:
  - Python tests: 158 collected/passing.

---

## Chronological Index (read in order)

Note: This ledger is **append-only**, so entries may not appear in chronological order above.
Use this index as the canonical “timeline view”.

- v0.1.0 (2025-12-10)
- v0.2.0 (2025-12-11)
- v0.3.0 (2025-12-11)
- v0.4.0 (2025-12-11)
- v0.5.0 (2025-12-11)
- v0.6.0 (2025-12-11)
- v0.7.0 (2025-12-11)
- v0.7.1 (2025-12-15)
- v0.8.0 (2025-12-15)

---

## Append-Only Clarification (2025-12-15)

The `v0.7.1` and `v0.8.0` entries were **finalized later** and therefore **appended after** the earlier `v0.1.0`–`v0.7.0` block.
To preserve the “immutable / append-only” rule, older entries were not reordered; use the **Chronological Index** section as the intended reading order.

---

## v0.8.1
**Date:** 2025-12-16
**Status:** ✅ Locked & Verified
**Commit Hash:** (tag: v0.8.1)
**Mindset:** Tooling-only hardening patch after v0.8.0.
**Key Changes (no engineering behavior changes):**
- Packaging:
  - `pyproject.toml` is the single source of truth (remove duplicated metadata from `setup.cfg`).
  - Standardize license inclusion via `project.license-files`.
- CI quality gates:
  - Run `ruff check` alongside black + mypy.
  - Packaging smoke check now installs the built wheel and imports `structural_lib`.
- Local workflow:
  - Add `Python/scripts/pre_release_check.sh` to run the full gate locally.

## Chronological Index Addendum (2025-12-16)

- v0.8.1 (2025-12-16)

---

## v0.8.2
**Date:** 2025-12-16
**Status:** ✅ Locked & Verified
**Commit Hash:** (tag: v0.8.2)
**Mindset:** Robustness + CI patch after v0.8.1.
**Key Changes:**
- Compliance robustness:
  - Hardened serviceability parameter handling and made failure-mode utilization deterministic.
- DXF export robustness:
  - Improved optional `ezdxf` surface handling for tests and type checking.
- CI:
  - Addressed coverage-gate failures by adding targeted regression tests to keep total coverage ≥ 92%.

## Chronological Index Addendum (2025-12-16, patch)

- v0.8.2 (2025-12-16)

---

## v0.9.0
**Date:** 2025-12-19
**Status:** ✅ Locked & Verified
**Commit Hash:** (tag: v0.9.0)
**Mindset:** Move from library usage to automation usage: stable entrypoints + deterministic file-in/file-out runs.
**Key Changes:**
- Stable IS456 public entrypoints (future-proof for additional design codes).
- Golden-vector regression tests to lock down key outputs and determinism.
- Deterministic job schema + batch runner + CLI (JSON/CSV outputs with a fixed folder layout).

## Chronological Index Addendum (2025-12-19)

- v0.9.0 (2025-12-19)

---

## v0.9.1
**Date:** 2025-12-25
**Status:** ✅ Locked & Verified
**Commit Hash:** (tag: v0.9.1)
**Mindset:** Patch release tagging the latest green `main` state.
**Key Changes:**
- CI: enforce `--cov-fail-under=92` (reduced friction while iterating).
- Robustness fixes + regression tests (findings audit across flexure/detailing/compliance/serviceability).
- Docs: README + quickstart pins updated; batch runner + DXF usage clarified.

## Chronological Index Addendum (2025-12-25)

- v0.9.1 (2025-12-25)

---

## Release Notes Addendum (2025-12-25)

This section **adds depth** to the existing locked entries for recent releases.
It exists because this ledger is **append-only**.

### v0.7.1 — Expanded Notes

**Why it existed:** v0.7 shipped big deliverables (detailing + DXF + integration). v0.7.1 focused on making them safer to use via CI hardening and better edge coverage.

**Engineering behavior:** no intentional algorithm changes; focused on robustness.

**Python test/CI hardening:**
- Added targeted regression and edge-case tests, including a DXF smoke test, so DXF behavior is exercised in CI when optional dependencies are present.
- Introduced/raised the Python coverage gate to keep long-term safety against accidental numerical drift.

**Packaging correctness:**
- Ensured `structural_lib/py.typed` is shipped so type checkers can consume the package as typed (PEP 561).

**Integration fixes:**
- Made schedule generation resilient when a beam has only one valid bar arrangement.
- Made `BeamDesignData.from_dict()` deterministic when both `d` and `D` keys exist (legacy lowercase `d` won’t override a provided `D`).

**VBA parity (DXF):**
- Added native VBA DXF export (`M16_DXF.bas`) and UDF/macro entrypoints so the Excel flow can generate drawings without Python.

### v0.8.0 — Expanded Notes

**Why it existed:** move toward “production readiness” by adding serviceability checks and an Excel-friendly compliance verdict.

**Serviceability (Python + VBA parity):**
- Deflection: span/depth check via `serviceability.check_deflection_span_depth(...)` with explicit assumptions recorded.
- Crack width: simplified Annex-F-style workflow via `serviceability.check_crack_width(...)` with exposure-driven limits.

**Compliance orchestration:**
- Added a deterministic multi-check orchestrator (`compliance.check_compliance_report(...)`) that selects a governing case and governing utilization in a stable, auditable manner.
- Structured outputs are designed to be consumed by Excel/reporting layers (summary payloads + clear remarks).

### v0.8.1 — Expanded Notes

**Why it existed:** tooling-only patch after v0.8.0 to reduce release friction and make CI “tell the truth”.

**No engineering behavior changes** (design calculations intended unchanged).

**Packaging / build hygiene:**
- Consolidated packaging metadata into `Python/pyproject.toml` to avoid split-brain configuration.
- Standardized license inclusion via `project.license-files`.

**CI quality gates:**
- Added `ruff check` alongside formatting/type checks.
- Strengthened packaging smoke testing by installing the built wheel and importing `structural_lib`.

**Local workflow:**
- Added `Python/scripts/pre_release_check.sh` as a single “run the release gate locally” entrypoint.

### v0.8.2 — Expanded Notes

**Why it existed:** robustness patch to keep behavior deterministic under slightly malformed inputs and to stabilize the DXF optional-dependency surface.

**Compliance robustness:**
- Hardened serviceability parameter handling so missing/malformed fields fail fast or normalize deterministically.
- Ensured governing-case utilization remains deterministic in failure modes (no accidental dependence on dict ordering or incidental iteration).

**DXF optional dependency surface:**
- Made `ezdxf`-optional code easier to monkeypatch/test and friendlier for type checking when DXF extras are not installed.

**CI reliability:**
- Added targeted regression tests to keep overall coverage at/above the configured threshold.

### v0.9.0 — Expanded Notes

**Why it existed:** “automation usage” milestone — stable entrypoints + deterministic file-in/file-out workflows.

**Stable public entrypoints (IS456):**
- `api.design_beam_is456(...)`: single-case design/check returning a structured `ComplianceCaseResult`.
- `api.check_beam_is456(...)`: multi-case report returning `ComplianceReport` with governing-case selection.
- `api.detail_beam_is456(...)`: wraps detailing to produce structured reinforcement outputs.

**Golden vectors (regression targets):**
- Introduced pinned numerical targets that lock key outputs and determinism across core modules.

**Deterministic job runner + CLI:**
- Job spec: [docs/specs/v0.9-job-schema.md](../specs/v0.9-job-schema.md).
- Runner: `structural_lib.services.job_runner.run_job(...)` writes stable outputs (JSON + CSV) in a fixed folder layout.
- CLI: `python -m structural_lib.job_cli run --job job.json --out <dir>`.

### v0.9.1 — Expanded Notes

**Why it existed:** patch release tagging a known-green state and capturing the “findings audit” fixes.

**CI policy (temporary):**
- Standardized the Python coverage floor at 92% to keep signal high while reducing friction during rapid iteration.

**Robustness fixes (findings audit):**
- Flexure: corrected flanged-beam max-steel behavior at edge cases.
- Detailing: tightened spacing validation so rule violations are reported deterministically.
- Compliance: clarified utilization semantics so summary/governing-case values are consistent.
- Serviceability: normalized inputs so equivalent values produce identical outputs.

**Docs updates:**
- Refreshed onboarding/version pins and clarified batch runner + DXF workflows so users can run the end-to-end pipeline without repo-specific tribal knowledge.

---

## Docs Layout Note (2025-12-25)

To keep `docs/` cleaner, several top-level redirect stubs were removed.

- Canonical governance docs:
  - `docs/_internal/git-governance.md`
  - `docs/_internal/agent-workflow.md`
- Archived research:
  - `docs/_archive/research-and-findings.md`

Older release notes may reference the historical stub paths that existed at the time; prefer the canonical locations above.

---

## v0.18.0
**Date:** 2026-01-20
**Status:** ✅ Locked & Verified
**Tag:** `v0.18.0`

**Key Changes:**
- AI Assistant v2 with dynamic workspace (9 states)
- Interactive rebar editor + cross-section views
- Material takeoff and cost estimation panel
- Model configuration defaulted to `gpt-4o-mini`

---

## v0.20.0
**Date:** 2026-03-30
**Status:** ✅ Released
**Tag:** `v0.20.0`

**Key Changes:**
- V3 Foundation release — full-stack maturity milestone
- Batch design React UI with SSE streaming progress
- Compliance checker and cost optimizer wired to React
- 86 API integration tests across 12 FastAPI routers (Vitest)
- React UX overhaul: BeamDetailPanel, CrossSectionView annotations, HomePage rewrite, code-split bundle
- Library expansion: PDF export, load calculator, project BOQ, torsion API
- Phase 1 foundation cleanup: `core/numerics.py`, `codes/is456/common/`, deprecation decorator, `clauses.json` (119 entries), 41 new tests
- Quality infrastructure: function-quality-pipeline, 14 agents, 8 skills, 15 prompts
- Developer tooling: release infrastructure overhaul, `ai_commit.sh` upgrades, `run.sh` unified CLI, `launch_stack.sh`, MkDocs Material
- Legacy Streamlit app removed, VBA/Excel extracted to separate repo
- 90+ commits across sessions 92–113

---

## v0.19.1
**Date:** 2026-03-24
**Status:** ✅ Locked & Verified
**Tag:** `v0.19.1`

**Key Changes:**
- React 19 frontend with R3F 3D visualization, live design, dual CSV import, export panel
- FastAPI backend: 35 endpoints across 12 routers (design, geometry, import, export, websocket, etc.)
- 4-layer architecture enforced: core/IS 456/services/UI with migration scripts and governance tests
- Scripts consolidated: 163 → 84 active, with shared `_lib/` utilities
- Developer tooling: AGENTS.md, automation-map (84 scripts), drift checker, sync_numbers
- 240 commits, 267 lint fixes, 280+ stale references repaired

---

## v0.19.0
**Date:** 2026-01-21
**Status:** ✅ Locked & Verified
**Tag:** `v0.19.0`

**Key Changes:**
- DXF schedule polish (column widths, text sizing, smart truncation)
- AI model name fix (`gpt-4o-mini`)
- Streamlit API index for component reuse

---

## v0.23.1a1 - Prepared candidate (unreleased; on hold)
**Status:** Prepared candidate; not tagged or published.
**Source:** `72d2d9b8ccc1350b46499dc5a5d08df6284fe10f`

This candidate is retained for exact-artifact evidence only. No owner authorization
for tagging, package publication, or a GitHub Release is recorded here.

---

## v0.23.1a1 — Authorized Alpha Release (2026-08-11)

**Status:** Release authorized; TestPyPI rehearsal and exact-head evidence must
pass before the production tag is pushed.
**Authorization:** Owner-approved TestPyPI, production PyPI, tag, and GitHub
prerelease sequence on 2026-08-11.
**Supersedes:** The prepared-candidate hold recorded immediately above.
**Scope:** Case-qualified beam, rectangular-column, concentric isolated-footing,
and bounded solid-slab workflows; not complete IS 456 coverage or professional
design approval.

Release evidence will be bound to the exact tag-triggered workflow run. The
production workflow must build its own wheel and sdist, verify their allowlists,
run clean-environment UAT, generate a CycloneDX SBOM, publish through trusted
OIDC, and create the GitHub prerelease only after PyPI succeeds.

**Full changelog:** See [CHANGELOG.md](../../CHANGELOG.md#0231a1--2026-08-11)

---

## v0.23.1a1 — Published Alpha Evidence (2026-08-11)

**Status:** Published to PyPI and GitHub Releases as an Alpha development
preview. This entry supersedes the authorization state above without rewriting
the retained release history.

**Current-state clarification:** Earlier statements calling `v0.23.0` the
current release describe the historical state when they were appended. The
current public Alpha is `v0.23.1a1`; an unqualified pip install continues to
select `0.23.0`, so evaluation of the current Alpha must use the exact command
below.

**Source:** Annotated tag `v0.23.1a1` at
`95bed5621c2ff6e5bbcf1a25b7ac476f92ae4307`; PR #732 merged the reviewed
`adb161b8` source with an identical tree.

**Publication evidence:** TestPyPI run `31467980119`; production run
`31468341946`. The production wheel is 529,982 bytes with SHA-256
`e586db493bbb80c56474a4855f162b9d647911648f68331c950f1ab2deafd622`;
the sdist is 438,007 bytes with SHA-256
`5cd0e1cefe486ed3188a6cca67e728d2df162578cc17eb135583852afd6f4bb4`.
The 61-component CycloneDX 1.6 SBOM has SHA-256
`29810e0e7e0e3e7e4380db635d9808797b6ddc241493616f0764991fa551c3b5`.

**Public verification:** The maintained verifier installed the exact Alpha with
package-scoped arbitrary equality, retained stable dependencies, passed 5,055
tests with 51 skipped and 2 deselected, and passed installed `job`, `critical`,
and `report` CLI workflows. Use:

```bash
pip install structural-lib-is456===0.23.1a1
```

This remains case-qualified software evidence, not complete IS 456 coverage,
professional validation, or engineering-use approval.

---

## v0.23.1a2 — Public Alpha release

**Published:** 2026-08-17 to PyPI and GitHub Releases.

**Source/tag:** annotated tag `v0.23.1a2`; target
`09861d3d5ef758abbe0f7c40b8b49b2f90510765`.

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `structural_lib_is456-0.23.1a2-py3-none-any.whl` | 665,658 | `279b827052e453db5cedc2664d8d3036ffd4d315d4067c34628356c2671843a9` |
| `structural_lib_is456-0.23.1a2.tar.gz` | 549,464 | `64eb3468e20b2dbaf576d0f3862bea6447c293aad330224efb166a6c02043422` |

The artifact digests match the PyPI files and GitHub Release assets. Gravity
Workflow V1 and E1 merged later and are not included in this immutable Alpha.
Any future package publication requires a new version and new exact-artifact
evidence; `0.23.1a2` must not be rebuilt or republished from current `main`.

Install the exact Alpha with:

```bash
pip install structural-lib-is456===0.23.1a2
```

This is case-qualified software evidence, not complete IS 456 coverage,
professional validation, or engineering-use approval.

---

## v0.23.1a2 — Prepared candidate (historical freeze record)

**Status at candidate freeze (2026-08-17):** Prepared candidate; not tagged or
published. A later append-only entry must record any exact authorization or
publication; this historical preparation state will not be rewritten.

**Candidate base:** `970a78c1931a3aa0439f487e6892a888bb113962`

**Scope:** Strict lossless project intake, fail-closed public CLI behavior,
versioned input/result provenance, expanded exact-wheel UAT, and bounded
case-qualified braced-wall, staircase, deep-beam, flat-slab, combined-footing,
and strap-footing workflows.

**Release boundary:** Component calculations and their evidence remain distinct
from a complete building model, qualified structural-engineering review,
professional approval, and construction use. Packet H whole-building
orchestration remains inactive.

**Publication gate:** One exact wheel, source-free installed-package
verification, required PR checks, exact-head Weekly Verification, independent
review, an exact candidate receipt, and separate owner authorization for each
target are required before TestPyPI, PyPI, a tag, or a GitHub Release.

**Full changelog:** See
[CHANGELOG.md](../../CHANGELOG.md#0231a2--released-alpha-2026-08-17)

---

## v0.24.0a1 — Prepared candidate (unreleased; on hold)

**Status at candidate preparation (2026-08-24):** Local candidate only; not
tagged, uploaded, or published.

**Review decision (2026-08-24):** The repository owner explicitly waived the
independent exact-candidate software-review step for this Alpha publication and
directed the release to finish. The publication record must state that no
independent software review occurred and must still bind the exact candidate,
required PR checks, exact-head Weekly Verification, and unchanged Python tree.
This one-release waiver does not waive qualified structural-engineering review,
professional approval, or any stable/engineering-use boundary.

**Preparation base:** `3495a37e95794295488502dbdb3987e9c56425fd`, after
the refreshed footing inclusion gate and inclusive column-ratio boundary repair.
The immutable candidate commit is assigned after content freeze. The locally
built artifacts are:

- wheel: `structural_lib_is456-0.24.0a1-py3-none-any.whl`, 774,739 bytes,
  SHA-256 `62118dd3ae3a84da2910ec3f97a8e3b6a197ec6c7a2284b1e180deb78773035b`;
- sdist: `structural_lib_is456-0.24.0a1.tar.gz`, 654,245 bytes, SHA-256
  `b939d0926aa4e9bb176dd5f3ef2226e88ef17429f36fc8cc190566de8b3641e3`.

The artifacts are generated local evidence and are not committed, uploaded, or
published.

**Scope:** The declared post-`v0.23.1a2` subset: bounded IS 456 component
workflows, Building Gravity Workflow V1, Routine Excel Workbench V1, read-only
ETABS snapshot intake, supplied beam reinforcement, supported footing end
anchorage, and bounded IS 13920 beam/rectangular-column/directional-joint checks.
The machine-readable candidate scope binds the maintained API, capability, UAT,
and limitation manifests.

**Release boundary:** This is Alpha candidate preparation, not a stable release,
engineering-use approval, complete code-compliant building design, INDIA-4
acceptance, qualified-engineer approval, or professional approval. IS 13920
walls/foundations, IS 875, IS 1893, dynamic/response-spectrum/FEM analysis,
geotechnical verification, and ETABS write-back remain excluded.

**Local artifact result:** Source-free installation passed 6,020 package tests
plus the sample-job/critical/report CLI flow. All 29 negative UAT cases and all
14 advertised entries are accounted for, and the 242-test bounded benchmark
replay passed. This is software/benchmark evidence, not an engineering check.

**Publication gate:** Immutable review, required hosted checks, qualified review
of the unchanged bounded candidate, and a separate exact owner decision remain
required before any tag, TestPyPI/PyPI upload, or GitHub Release.

**Full changelog:** See
[CHANGELOG.md](../../CHANGELOG.md#0240a1--prepared-candidate-unreleased-on-hold)

---

## v0.24.0a1 — Public Alpha publication receipt

**Published (2026-08-24 13:56:48 UTC):** The later owner-authorized release
cycle published Git tag `v0.24.0a1` at
`71b7065216d4266d63ad6b31bd39bba81fa16efc` to PyPI and as a GitHub
prerelease. This append-only receipt supersedes the preparation status above;
it does not rewrite that historical freeze record.

- wheel: `structural_lib_is456-0.24.0a1-py3-none-any.whl`, 774,739 bytes,
  SHA-256 `b5e0df7b561e8c715f37c602200eaae2c369ec5dc992eec87110a77c1026201a`;
- sdist: `structural_lib_is456-0.24.0a1.tar.gz`, 652,423 bytes, SHA-256
  `8c1d6b762a779686be5d17ed0dd9719f7155a5863a764e943a0e1ba9aeb0a53b`;
- current exact evaluation install:
  `pip install structural-lib-is456===0.24.0a1`.

Pip still reports stable `0.23.0` for an unconstrained install because it does
not select prereleases by default. Later `main` source is not the immutable
`v0.24.0a1` artifact and cannot be republished under the same version.

Publication remains an Alpha software claim only. It is not stable-API,
qualified-engineer, professional, engineering-use, construction-use, or
whole-standard approval.

---

## v0.24.0 — Normal software release decision and prepared candidate

**Status at preparation (2026-08-28):** Prepared candidate; not tagged or
published. The exact publication receipt must be appended after the immutable
candidate, hosted checks, authorization, tag, PyPI, and GitHub release all
complete.

**Superseding publication decision:** The repository owner selected `0.24.0` as
a normal PEP 440 final version rather than another Alpha. This decision
supersedes the earlier Alpha-only process for this and later separately
authorized normal software releases; it does not rewrite any historical release
entry. A normal version restores ordinary package-manager selection and creates
a non-prerelease GitHub Release. The package retains a Beta maturity classifier
because broader library development remains in progress.

**Preparation base:** accepted post-R0 cumulative audit merge
`e7956f78cc849f1c0cd26fed7c82e9f3cdce9e19`, tree
`7849482826f564023829bd9f9d71377654302dac`.

**Scope:** The cumulative audited supported scope from public `v0.24.0a1`
through accepted S0, B0, F0, R0, and the post-R0 audit: 13 maintained
engineering-family construction/facade journeys, their bounded contracts and
compatibility routes, exact-wheel recipes, and distinct evidence classes. The
audit reproduced no engineering-calculation, calculation-owner, supported-
family, facade-contract, or golden-outcome defect.

**Claim boundary:** “Normal release” is a software distribution status, not a
stable-API guarantee, complete IS 456 coverage, qualified structural-
engineering review, professional approval, engineering-use approval, or
construction-use approval. Broader library development and one cumulative
practicing-engineer review remain in progress; that review is deferred until
the owner declares the intended integrated library complete.

**Publication gate:** Build and retain one exact wheel/sdist pair, pass
source-free installed-package UAT and all focused/cumulative release gates,
freeze one immutable candidate, pass every required hosted changed-path check
and exact-head Weekly Verification, bind an independent exact-candidate
software review or the owner's bounded waiver, record exact-target publication
authorization, rehearse TestPyPI, merge unchanged, then tag and publish that
exact merged source. Until those steps pass, `v0.24.0a1` remains the current
public artifact.

**Owner decision:**
`docs/verification/release-0240-normal-software-owner-decision.json`.

**Full changelog:** See
[CHANGELOG.md](../../CHANGELOG.md#0240--prepared-candidate-unreleased-on-hold).

---

## v0.24.0 — Exact publication authorization receipt

**Authorized (2026-08-28 06:57:29 UTC):** The repository owner authorized the
exact normal software release targets TestPyPI, PyPI, Git tag `v0.24.0`, and a
non-prerelease GitHub Release after all required gates pass. This receipt does
not claim that the release has already been tagged or published.

The waived candidate is commit
`6d0d2c150e391695fc2be7d39cbf240a20dd5a68`, tree
`61a0dcf58566bb9c7117b6f6f62549ecfaed5c00`, Python tree
`d4f1af4f9f7a78d069e641fba46e8bdf12cc4efa`. Required PR run
`33149305946` and exact-head Weekly Verification run `33149315082` both passed.
The authorization-only descendant may change only the maintained citation,
changelog, release ledger, and machine-readable publication authorization; the
reviewed Python tree must remain unchanged.

The owner continues to defer review until the intended integrated library is
declared complete. No independent software review or qualified structural-
engineering review was performed for this release candidate. Normal software
release status does not grant stable-API compatibility, complete IS 456
coverage, professional approval, engineering-use approval, or construction-use
approval.

---

## v0.24.0 — Public normal software release receipt

**Published (2026-08-28 07:09:50 UTC):** PR #886 preserved the reviewed
candidate and authorization descendant and merged as
`e66de6efa3bb80d3ebc54e6151b1d6c29275c502`, tree
`e583493eed9943b7216d0b19c6749383f06a33a3`. Annotated tag `v0.24.0` peels to
that exact merge. Production workflow `33150227524` completed successfully,
published PyPI `0.24.0`, and created a non-prerelease GitHub Release.

- wheel: `structural_lib_is456-0.24.0-py3-none-any.whl`, 822,111 bytes,
  SHA-256 `7b5bc0b6ca6721897ae9ccce9860b6aaaa3c5647ded9fefd0945872ed354a093`;
- sdist: `structural_lib_is456-0.24.0.tar.gz`, 685,836 bytes,
  SHA-256 `d530f10ca4f64655eade86b9beb8ca3d8b5eb10ddfcf0d7db097e9252d406640`;
- exact public install: `pip install structural-lib-is456===0.24.0`.

GitHub and PyPI artifact hashes match. The exact workflow wheel passed all 29
UAT cases across 28 advertised entries, including 15 CLI entries and 13 family
facades; a separate isolated PyPI install verified package origin and exact
version. The release is a normal package distribution with Beta maturity, not
a stable-API, complete-standard, professional, engineering-use, or
construction-use claim. Broader library development and one cumulative
practicing-engineer review remain in progress.

**Machine-readable receipt:**
`docs/verification/release-0240-publication-receipt.json`.


## [0.25.0] — Prepared candidate (unreleased; on hold)

The owner requested continuation and release of the next completed Library
version on 3 October 2026. This candidate is not tagged or published.
It selects LIB-2 member intent/input readiness and LIB-5 public delivery, plus
the cumulative accepted supported-scope fixes since v0.24.0. LIB-3 records the
complete torsion-profile evidence HOLD; LIB-4 and the separate installed LIB-6
pilot remain held. See the [profile decision and public example](../library/reference/wp11-baseline-design.md#next-version-admission-decision-lib-3-lnv-02).

The target is normal software version v0.25.0 with Beta maturity. Required PR
and Weekly checks, exact-wheel verification and immutable review precede the
final publication record. Existing engineering, physical/material and installed
application limits remain. No professional or construction-use approval follows.


## [0.25.0] — 2026-10-03 — Release authorized

This dated authorization supersedes the prepared candidate state above. The
owner requested completion and release of the next Library version. The selected
LIB-2 input/readiness and LIB-5 reproducible-delivery cohort is complete; the
LIB-3 concurrent-torsion evidence decision remains HOLD, and LIB-4 plus the
installed/native-host pilot remain outside this release.

The immutable reviewed candidate is
`e8c5ede3cba9f5adbaaa918c4da6ac1bae5acafe`, with Python tree
`d20dae457da0ab9e2fe30d1311e3c4871c94b7ef`. Independent software review accepted
it, the [required PR checks](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/37115725523)
and [Weekly verification](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/37115776772)
passed on that exact head, and the exact installed wheel passed its test and CLI
workflow. The [review receipt](../verification/library-0250-exact-candidate-review.json)
is bound by SHA-256 in the maintained publication authorization record.

Publication sequence: TestPyPI rehearsal, merge preserving reviewed-candidate
ancestry, immutable `v0.25.0` tag, production PyPI/GitHub release workflow, and
public artifact hash/installed-identity verification. GitHub Actions and the
release artifact manifest retain the actual publication outcomes.

Normal software version format retains Beta maturity. Existing supported-case,
engineering-review, physical/material, torsional-support/serviceability, and
installed-application limits remain in force. This software release does not
grant professional, engineering-use, construction-use, or installed-host approval.


## Current release process (29 October 2026)

This current process supersedes the older Alpha-only process at the top of this
append-only ledger. Past entries and their observations remain historical.
The source of the compatibility/maturity policy is [API Stability and
Classification](../reference/api-stability.md), and [AGENTS.md](../../AGENTS.md)
owns task execution and native Git delivery.

The release tooling accepts a selected normal PEP 440 `X.Y.Z` version or an
explicit Alpha `X.Y.ZaN` identifier. A normal final identifier does not promise
a stable API, complete IS 456 support, qualified engineering review or
professional/construction-use approval. The latest release entries above and
the registry/artifact evidence identify what was actually published; source
version metadata or an authorization record alone does not prove publication.
Current source can contain unreleased corrections under the same metadata.

Prepare and verify the exact selected candidate with the maintained
`./run.sh release` commands from the repository root. In particular,
`release preflight`, exact-wheel verification, required hosted checks,
independent candidate review, TestPyPI rehearsal, and publication-surface checks
retain their recorded release scope and order. Consult `./run.sh release --help`
and the selected candidate plan for real arguments; no placeholder command in
an old ledger entry authorizes publication.

Source/document version synchronization prepares references. It does not grant
an immutable tag, install availability, package upload, a GitHub Release or
Pages deployment. Each release requires its own owner authorization and exact
artifact/source/registry readback. Existing normalized IS-data source-use and
public-distribution permission is passed; do not reopen that completed gate.
GitHub Pages/native-host/professional claims need their separate evidence.


## v0.26.0 — Prepared candidate (unreleased; on hold)

The owner selected S5 preparation/qualification of the normal 0.26.0 candidate
following S4 PR #1039. It is **not tagged or published**. Public0.25.0 remains the
released package while S5 verifies the frozen wheel/sdist, installed profiles,
independent references and physical/report outputs. The selected plan and S5
execution receipt own candidate acceptance; S6 target-specific authorization,
TestPyPI/PyPI/GitHub publication and public hash readback remain separate.

This prepared entry does not authorize a publication target, change Beta
maturity, remove source/native HOLDs or imply professional approval.


## Retained-artifact publication procedure — 29 October 2026

For a version with a committed `library-<compact-version>-release-artifacts.json`
record, the selected S6 plan takes precedence over the historical build-based
commands. Preserve the qualified wheel/sdist; a draft release at the final
publication commit transports those two files to Actions. Verify their actual
uploaded bytes before dispatch. The following commands are templates: replace
`<draft-release-id>` with the observed numeric ID. Run them only after the final
metadata and exact-target authorization checks pass.

```bash
gh workflow run publish.yml --ref main -f version=0.26.0 -f publication_target=verify -f artifact_release_id=<draft-release-id>
gh workflow run publish.yml --ref main -f version=0.26.0 -f publication_target=testpypi -f artifact_release_id=<draft-release-id>
```

After TestPyPI's two files match the retained hashes, create/push the exact tag
at the verified publication commit if it does not already exist. Retained tag
pushes never publish by themselves. Explicit production dispatch is:

```bash
gh workflow run publish.yml --ref v0.26.0 -f version=0.26.0 -f publication_target=pypi -f artifact_release_id=<draft-release-id>
```

The retained path checks package/source identities and reuses S5 qualification;
it does not rebuild, run the source suite or repeat installed UAT. Production
requires the exact TestPyPI file identities. GitHub draft promotion requires
exact PyPI identities, rechecks attached assets, adds release evidence and then
publishes. The qualified-base SBOM records the tested base dependency resolution;
optional profiles remain separately qualified. Final registry and GitHub file
readback plus public identity-only installation complete the release.

## v0.26.0 — Release authorized (2026-10-29)

The owner selected S6 after S5 integration. Release authorized for TestPyPI,
exact tag `v0.26.0`, PyPI and GitHub Release after independent software review
and exact-head PR/Weekly checks passed at `92728bb1283555555d08d730df3d4641c17fd367`.
The tooling merge `641119b7452f1bb49fe345950a6c78124cfcfb4b` preserves that ancestry
and reviewed tree. This appended entry records authorization; the publication
workflow, release assets and subsequent registry byte readback establish delivery.

- Retained wheel SHA-256: `40d322304d59a96f583496f0946493ab34edd728f824dc1b223293f71424aa8b`.
- Retained sdist SHA-256: `62da876554191db59963b8bcf50a9c8b4d1321078b3ff5e50bfb50434716f7c7`.
- Frozen Python tree: `442d4abb561e7df482438229fde36ccf381f49e8`.
- [Exact review receipt](../verification/library-0260-exact-candidate-review.json),
  [target authorization](../verification/release-publication-authorization.json) and
  [S5 artifact record](../verification/library-0260-release-artifacts.json).

S5's 16 installed profiles, 29-case installed UAT and 106 independent metrics per
archive are reused only for these exact bytes. Maturity remains pre-1.0/Beta;
full-amendment, native-host, fabrication and professional acceptance retain their
explicit HOLDs/exclusions. No complete-standard or professional approval claim
follows from this normal software release.

## v0.26.0 published and verified

The normal release was published on 29 October 2026. GitHub reports the
[published release](https://github.com/Pravin-surawase/structural_engineering_lib/releases/tag/v0.26.0)
at 18:01:31 UTC. The [publication run](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/40926579980/attempts/1)
and [PyPI release files](https://pypi.org/project/structural-lib-is456/0.26.0/#files)
bind the released artifacts to publication commit
`9451748282929201c58bb1b643709524f8882a06`.

- Wheel SHA-256 `40d322304d59a96f583496f0946493ab34edd728f824dc1b223293f71424aa8b`.
- Source distribution SHA-256 `62da876554191db59963b8bcf50a9c8b4d1321078b3ff5e50bfb50434716f7c7`.
- [TestPyPI readback](https://github.com/Pravin-surawase/structural_engineering_lib/releases/download/v0.26.0/testpypi-readback.json)
  and [production readback](https://github.com/Pravin-surawase/structural_engineering_lib/releases/download/v0.26.0/pypi-readback.json).

The verified file identities agree across the release assets and PyPI. The
published engineering scope remains case-qualified and the package maturity
remains Beta.


## v0.27.0 — Prepared candidate (unreleased; on hold)

The owner selected Goal 5 preparation and qualification after merged Goals
1–4 and closure Packets A–E. Source metadata is 0.27.0; the current public
release remains [0.26.0](#v0260-published-and-verified). No tag, registry upload,
GitHub Release or publication authorization is granted by this entry.

Freeze one exact wheel/sdist pair and qualify both archives through the
maintained release owner. The 0.27 inventory adds copied beam/column consumer
drivers, frozen references, complete member exports and FAIL/HOLD controls
to the inherited base/extra/transport/export checks. Verification-tool extras
are recorded separately from base-only use. Required hosted checks and an
independent exact-candidate review must pass before readiness is claimed.
The qualified-artifact record binds the retained bytes and source tree;
publication subsequently follows the retained-artifact procedure and separate
version-specific owner authorization. No rebuild substitutes for that pair.

Scope remains selected IS 456 workflows, pre-1.0/Beta, with professional
approval unreviewed and unsupported engineering/native cases explicit.

The exact pair is now qualified in all18 installed profiles, including378
beam/column/consumer tests per archive and preserved FAIL/HOLD controls.
See the [qualified artifact record](../verification/library-0270-release-artifacts.json).
The original preflight's three source-gate failures were repaired without
changing packaged bytes; final PR/Weekly and merge facts are recorded in
GitHub. Eight exported PDFs (16pages) were rendered and reviewed. The pair
is retained for the later publication packet, which must bind the observed
final merge and owner authorization before any external release action.


---

## v0.27.0 — Release authorized (2026-11-08)

The owner authorized the exact 0.27.0 tag, TestPyPI rehearsal, PyPI and GitHub
Release after the L01 BBS repair, replacement qualification and software gates.
This entry records authorization; observed delivery, public downloaded hashes
and clean-install evidence are owned by the release workflows and attached receipts.

- Reviewed candidate: `8e827381ad4181046306403ccbc63a8b34d33722`; Python tree `c40b13515a01d54dc94559e3519e7c760a39e3ab`.
- Clean build: `a11e758aee6580a0ff2489fa740517a231d9f352`; 18 profiles and 451 consumer tests per archive PASS.
- Independent exact-candidate review and required PR/Weekly checks PASS; [PR #1065](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1065) owns reviewed integration.
- [Exact review receipt](../verification/library-0270-exact-candidate-review.json) and [target authorization](../verification/release-publication-authorization.json) bind the unchanged qualified pair.
- [Public release](https://github.com/Pravin-surawase/structural_engineering_lib/releases/tag/v0.27.0), [artifact manifest](https://github.com/Pravin-surawase/structural_engineering_lib/releases/download/v0.27.0/artifact-manifest.json) and [public installation receipt](https://github.com/Pravin-surawase/structural_engineering_lib/releases/download/v0.27.0/public-install-verification.json) carry the observed delivery/readback boundary. Do not infer completed publication merely from this authorization entry.

The original9a and superseded5c pairs remain rejected evidence; never deliver
them. Serializer optimization is deferred. Beta maturity, selected engineering
profiles, native-host HOLDs and professional approval=false remain explicit.


---

## v0.27.0 published and verified

**8 November 2026 (Asia/Kolkata).** [PyPI 0.27.0](https://pypi.org/project/structural-lib-is456/0.27.0/)
and [GitHub v0.27.0](https://github.com/Pravin-surawase/structural_engineering_lib/releases/tag/v0.27.0)
are public. Annotated tag `v0.27.0` targets
`a78dcc6a8aa1db79b78c0210bfc8c06c54ca9c26`, preserving reviewed
`8e827381ad4181046306403ccbc63a8b34d33722` and Python tree
`c40b13515a01d54dc94559e3519e7c760a39e3ab`.

The final BBS-repaired pair was built from clean `a11e758aee6580a0ff2489fa740517a231d9f352`:

| Artifact | SHA-256 | Bytes |
|---|---|---:|
| `structural_lib_is456-0.27.0-py3-none-any.whl` | `205acfde8500909aaf766e9cf263fc13bf76bfa680376527e29048b954cd2ea6` | 1232554 |
| `structural_lib_is456-0.27.0.tar.gz` | `942326fba6ee8c39ec81ac2bb341ee9d2926ebb1ae461d252804720e91953e6d` | 1051152 |

All 18 qualification profiles and 451 copied consumer tests per archive pass.
Independent installed review verifies the 342-file package and 43 BBS/quantity/cost
checks. Required source PR/Weekly and final metadata PR checks pass.
[TestPyPI](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/42404877417)
and [production](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/42405073660)
publication both pass without rebuilding.

Four anonymous public downloads (wheel/sdist from each service) match the
qualified bytes; a fresh no-cache PyPI install imports 0.27.0 from its isolated
venv. The [public verification receipt](https://github.com/Pravin-surawase/structural_engineering_lib/releases/download/v0.27.0/public-install-verification.json)
has SHA-256 `abb751247fa78648d89c0272a695458be91b15f564d5135179a997f9aea92e08`.
The [artifact manifest](https://github.com/Pravin-surawase/structural_engineering_lib/releases/download/v0.27.0/artifact-manifest.json)
and qualification/UAT/SBOM/readback assets retain full evidence.

R1–R5 and L01 repairs are included. The original 9a78 and superseded 5c79 pairs
remain rejected evidence; the 423 intermediate remains invalid. Serializer
optimization was not part of this release. Development work after the tag is
unreleased until separately qualified and authorized; the tag/public archives
remain immutable. Beta, supported-profile and professional/native boundaries
remain explicit.

## v0.28.0 — Prepared candidate (unreleased; on hold)

The owner approved [S0–S5 candidate preparation](../planning/library-usability-improvement.md#structlib-0280-candidate-preparation).
The selected scope covers one simply supported solid one-way slab, one square
concentric isolated footing, the one-way slab HTTP scope correction and the
four merged performance improvements. The software remains Beta and every
engineering result requires independent qualified review.

0.28.0 is not tagged or published. The published registry install stays at
[0.27.0](release-status.md). S5 retains the exact wheel, sdist, and evidence for
review. TestPyPI, tag creation, production PyPI, and a GitHub Release require a
future publication decision.


## v0.28.0 — Release authorized (2026-11-12)

The owner authorized the exact retained 0.28.0 pair after the final software
gates. The archives were built from merged main at
`7ee5d65dbe2053fca9c1ab9e8ee0beeeddada15c`, which includes #1071. The release
metadata preserves the Python tree `482c4860efe5aa2690a9e767ddda7202522b7dfd`.

- [Qualified artifact record](../verification/library-0280-release-artifacts.json)
  binds the wheel and source archive, 20 installed profiles, 29 installed-wheel
  UAT cases and 454 beam/column consumer tests per archive.
- [Independent review receipt](../verification/library-0280-exact-candidate-review.json)
  and [owner authorization](../verification/release-publication-authorization.json)
  bind the final software gates to the retained pair. [PR #1072](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1072)
  owns the publication metadata.

TestPyPI, production PyPI and the GitHub Release use those bytes. The public
delivery receipt follows registry and release readback. This release preserves
the supported engineering scope and requires qualified professional review.


## v0.28.0 published and verified

**2026-11-12 (Asia/Kolkata).** [PyPI 0.28.0](https://pypi.org/project/structural-lib-is456/0.28.0/)
and [GitHub v0.28.0](https://github.com/Pravin-surawase/structural_engineering_lib/releases/tag/v0.28.0) are public. The annotated tag
targets `d6ca9d2c646cf1b892c391e916427a2171eb89f6`. The retained files were built from merged main
`7ee5d65dbe2053fca9c1ab9e8ee0beeeddada15c` with the same Python tree `482c4860efe5aa2690a9e767ddda7202522b7dfd`.

| Artifact | SHA-256 | Bytes |
|---|---|---:|
| `structural_lib_is456-0.28.0-py3-none-any.whl` | `2830ac52acc95a370ebc3cd67c895801321f1662549b5db99d6864d52472e9c5` | 1233250 |
| `structural_lib_is456-0.28.0.tar.gz` | `28793fe7160f3be00560c657fec56c64067a21fb23a5229ec11324fa41501bcb` | 1045221 |

All 20 installed profiles, 29 exact-wheel UAT cases, 454 beam/column tests per
archive, and six slab/footing cases per archive passed. Required PR, Weekly
and exact retained-byte gates passed. [TestPyPI](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/43182250909)
and [production](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/43182467823) used the qualified
archives.

Four anonymous public archive downloads match the qualified bytes. A fresh
no-cache PyPI install imports 0.28.0 from its isolated environment. The
[public verification receipt](https://github.com/Pravin-surawase/structural_engineering_lib/releases/download/v0.28.0/public-install-verification.json)
has SHA-256 `00ddb6533c5be25a0282bdbfba4cb15f014a98dbefb8d3384235f22fd6b11fc9`. The
[artifact manifest](https://github.com/Pravin-surawase/structural_engineering_lib/releases/download/v0.28.0/artifact-manifest.json)
records the release and qualification identities.

The beam, column and slab parity work continues in draft
[PR #1064](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1064) for 0.29. Project-specific engineering and
professional approval remain outside software publication.

## v0.28.1 — Prepared candidate (unreleased; on hold)

This maintenance candidate carries the Coding Lab axial-load, beam input and
material-admission repairs (A13, A9 and A15). It also carries the independent
CLI diameter, report and combined BBS/DXF fixes identified in
[draft PR #1064](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1064).
The checked-layout workbench and project-export changes remain in that draft
with the 0.29 features.

The candidate is not tagged or published. The verified public installation
remains [0.28.0](#v0280-published-and-verified). The [release checklist](../planning/pre-release-checklist.md)
owns qualification of the exact candidate archives.

## v0.28.2 — Prepared candidate (unreleased; on hold)

This candidate includes the 0.28.1 maintenance changes from
[PR #1074](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1074)
and the checked-layout workbench repairs from draft
[PR #1064](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1064).
The workbench uses the current layout for inspection, report, BBS and DXF
exports. Project summaries preserve strength and layout status. Dashboard and
BOQ quantities use the checked bar bending schedule.

Coding Lab A20 and A22 add two fixes. Unsupported logging levels fall back to
WARNING during import and CLI startup. Clause lookup and beam traceability
identify effective flange width under 23.1.2 and material safety factors
under 36.4.2.

The candidate is not tagged or published. The verified public installation
remains [0.28.0](#v0280-published-and-verified).

## v0.28.2 — Release authorized (2026-11-13)

The owner authorized the qualified 0.28.2 wheel and source archive after
[maintenance PR #1075](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1075)
passed its required checks and Weekly Verification. The retained archives were
built at `a44f9c7493e7d104f8702980731aed05c488ecfd`. The OpenAPI schema audit
test correction was excluded from both archives, and all 20 installed profiles
passed again on the final maintenance candidate.

- [Qualified artifact record](../verification/library-0282-release-artifacts.json)
  records both SHA-256 hashes, 29 exact-wheel acceptance cases, and the installed
  beam, column, slab and footing verification.
- [Independent review receipt](../verification/library-0282-exact-candidate-review.json)
  and [owner authorization](../verification/release-publication-authorization.json)
  bind the qualified archives to the publication candidate in
  [PR #1076](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1076).

The retained archives go through TestPyPI before the production tag and upload.
Engineering use requires independent verification and qualified professional
review.

## v0.28.2 published and verified

**2026-11-13 (Asia/Kolkata).** [PyPI 0.28.2](https://pypi.org/project/structural-lib-is456/0.28.2/)
and [GitHub v0.28.2](https://github.com/Pravin-surawase/structural_engineering_lib/releases/tag/v0.28.2) are public. The annotated
tag targets `03405bd6229cece7b69d27db62fcedb3837cdf79`. The retained archives were built at
`a44f9c7493e7d104f8702980731aed05c488ecfd` and requalified against the final maintenance Python
tree `db8aaca06213d4ff2d5001561eee52716b2283bd`.

| Artifact | SHA-256 | Bytes |
|---|---|---:|
| `structural_lib_is456-0.28.2-py3-none-any.whl` | `089c4bda34f553a7909503c4022a453f2b42415ddc25db346da13d6e4cb04297` | 1240524 |
| `structural_lib_is456-0.28.2.tar.gz` | `f05479f6eb9944588fa6b74862804f13e717a7ae4360c764f482953942d478c9` | 1052067 |

The 20 installed profiles and 29 exact-wheel acceptance cases passed. Both
archives passed 454 beam and column tests and six slab and footing reference
cases. The [retained byte check](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/43409545509),
[TestPyPI](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/43409709959) and
[production publication](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/43409931448) used those archives.

Four anonymous public downloads from PyPI and GitHub match the qualified
hashes. A fresh PyPI install imports 0.28.2 from its isolated environment. The
[public verification receipt](https://github.com/Pravin-surawase/structural_engineering_lib/releases/download/v0.28.2/public-install-verification.json)
has SHA-256 `a7ec2136b8a40e88c22abd4adb69b8bec771546923b9fa220ff7dd5d2a62f503`. The
[artifact manifest](https://github.com/Pravin-surawase/structural_engineering_lib/releases/download/v0.28.2/artifact-manifest.json)
records the source and qualification identities.

The 0.28.1 maintenance fixes are included in 0.28.2. Draft
[PR #1064](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1064) continues to own the 0.29 beam, column and slab work.

## v0.29.0 — Prepared candidate (unreleased; on hold)

The selected scope is the implemented two-span beam check (BEAM01/FLOW01),
column checks and detailing (COL02–COL07), and the slab response-contract fix
from [draft PR #1064](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1064).
The [programme progress record](../planning/library-usability-improvement.md#029-progress-and-workbench-repair--2026-11-13)
lists the remaining beam, column, slab and project cases. Earlier installed
profiles are development evidence. Qualification requires a new exact wheel
and source archive from the integrated candidate.

The [verified public install](release-status.md) remains 0.28.2.


## v0.29.0 — Release authorized (2026-11-14)

The owner authorized publication of the qualified 0.29.0 wheel and source
archive. [PR #1064](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1064)
merged the qualified source after its required checks and
[Weekly Verification](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/43489456392)
passed. The merged tree matches the build candidate `6f07966043148ac0c05e209b8a2b8eb33e51d6a2`.

- The [qualified artifact record](../verification/library-0290-release-artifacts.json)
  records the archive hashes and installed evidence from all 20 profiles.
- The [independent review](../verification/library-0290-exact-candidate-review.json),
  [publication evidence Weekly Verification](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/43504133815/attempts/1)
  and [owner authorization](../verification/release-publication-authorization.json)
  bind those archives to the publication candidate in
  [PR #1078](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1078).

TestPyPI verifies the retained archives before the production tag and upload.
The [delivery plan](../planning/beam-column-programme-delivery.md) schedules
the remaining feature and reference-project work for 0.30.0.


## v0.29.0 published and verified

**2026-11-14 (Asia/Kolkata).** [PyPI 0.29.0](https://pypi.org/project/structural-lib-is456/0.29.0/)
and [GitHub v0.29.0](https://github.com/Pravin-surawase/structural_engineering_lib/releases/tag/v0.29.0) are public. The annotated
tag targets `6c567be27321e2bcce195604a5d02ccbf9763e56`. The retained archives were built at
`6f07966043148ac0c05e209b8a2b8eb33e51d6a2` and preserve Python tree
`adef6baf7ec43036fc010c2104c2e05f5ef8dbbd`.

| Artifact | SHA-256 | Bytes |
|---|---|---:|
| `structural_lib_is456-0.29.0-py3-none-any.whl` | `6a5f0671ab85bfd8b22b5fed87cbf5418ac8332806705cc46923c85c0ccb3142` | 1400151 |
| `structural_lib_is456-0.29.0.tar.gz` | `9c9c1f11511f0e779b2c8aa52b5b99a4fb8b89c0e8b78179ce6885bb8433591f` | 1189823 |

All 20 installed profiles and 29 exact-wheel acceptance cases passed.
Each archive passed 762 beam and column tests, 217 reference and example
commands, and 13 slab and footing cases. [Weekly Verification](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/43489456392)
passed on the source candidate. [TestPyPI](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/43510454486)
and [production publication](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/43510777554) used the
same qualified archives.

The six downloads from TestPyPI, PyPI and GitHub match the retained
hashes. A fresh public installation imports 0.29.0 from its isolated
environment. The [public verification receipt](https://github.com/Pravin-surawase/structural_engineering_lib/releases/download/v0.29.0/public-install-verification.json)
has SHA-256 `c9157c5706b4a72d4fce8651610e30cdd21f446a89950d087ccddda6f6ec9d4e`. The [artifact manifest](https://github.com/Pravin-surawase/structural_engineering_lib/releases/download/v0.29.0/artifact-manifest.json)
records the source and qualification identities.

This release includes the implemented cases from [PR #1064](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1064).
The remaining features and reference projects are scheduled for 0.30.0.


## v0.29.1 — Prepared candidate (unreleased; on hold)

[PR #1080](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1080)
rejects nonpositive support distances and reports the derived steel percentage
and its source when the ordinary beam shear check fails the 0.15–3.0% range.
It also updates the repository's locked Tornado dependency to 6.6.1.

Coding Lab's R02-A3 torsion findings still need paired replay and review.
The [delivery plan](../planning/beam-column-programme-delivery.md) tracks the
remaining feature work for 0.30.0. This candidate is not tagged or published.


## v0.29.1 — Release authorized (2026-11-14)

The owner authorized publication of the exact 0.29.1 wheel and source
archive. The release candidate includes both ordinary beam shear fixes
from [PR #1080](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1080)
and was integrated at `938629716fa786a51c034c9be0c21092422de70f`.

- The [qualified artifact record](../verification/library-0291-release-artifacts.json)
  binds the retained hashes, the paired shear replay, and 20 installed profiles.
- The [independent review](../verification/library-0291-exact-candidate-review.json),
  [Weekly Verification](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/43563339072/attempts/1) and
  [owner authorization](../verification/release-publication-authorization.json)
  bind the archives to the [publication candidate](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1082).

TestPyPI verifies the retained archives before the production tag and upload.
The [delivery plan](../planning/beam-column-programme-delivery.md) tracks the
remaining features for 0.30.0.


## v0.29.1 published and verified

**2026-11-14 (Asia/Kolkata).** [PyPI 0.29.1](https://pypi.org/project/structural-lib-is456/0.29.1/)
and [GitHub v0.29.1](https://github.com/Pravin-surawase/structural_engineering_lib/releases/tag/v0.29.1) are public. The annotated
tag targets `0ff69c4ca5d459ffaed2213388258fac548c65ad`. The retained archives were built at
`2d01eea5c7fae3004a2c4d0866d778ff8d6e4b4c` and preserve Python tree
`e8ef2da4f8fc09fcef5978b5ce55d7166d7f608d`.

| Artifact | SHA-256 | Bytes |
|---|---|---:|
| `structural_lib_is456-0.29.1-py3-none-any.whl` | `23db14e65a6050bea24bbcc69a468516578cf73ed4418f636fa23b4861c5006e` | 1400491 |
| `structural_lib_is456-0.29.1.tar.gz` | `4d02f32fa7d00d7b5c78e299c0adf09f5708a1afdcc81200b1cfacc83d9d34ef` | 1186124 |

All 20 installed profiles and 29 exact-wheel acceptance cases passed.
Each archive passed 762 beam and column tests and 13 slab
and footing cases. [Weekly Verification](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/43560894342)
passed on the source candidate. [TestPyPI](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/43566135198)
and [production publication](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/43566282214) used the
same qualified archives.

The six downloads from TestPyPI, PyPI and GitHub match the retained
hashes. A fresh public installation imports 0.29.1 from its isolated
environment. The [public verification receipt](https://github.com/Pravin-surawase/structural_engineering_lib/releases/download/v0.29.1/public-install-verification.json)
has SHA-256 `c2a2864744b30d1cf3f99bf66450d29a39bcdd0103cf32c6d08e974648fc1a00`. The [artifact manifest](https://github.com/Pravin-surawase/structural_engineering_lib/releases/download/v0.29.1/artifact-manifest.json)
records the source and qualification identities.

This patch includes both ordinary beam shear fixes from [PR #1080](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1080).
The remaining features and reference projects are scheduled for 0.30.0.

## v0.29.2 — Prepared candidate (unreleased)

The 0.29.2 candidate includes the Coding Lab input, engineering check,
reporting and compatibility repairs. The S5 verification scope includes
the exact wheel and source archive, affected installed-package cases,
and Weekly Verification. StructLib 0.29.1 remains the published release.


## v0.29.2 — Release authorized (2026-11-15)

The owner authorized publication of the retained 0.29.2 wheel and source
archive from [PR #1086](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1086), merged at
`0947a472a8b2972e0f30be02d123faeef0bbbb3f`. The publication commit preserves the
qualified Python tree and the archive hashes.

- The [qualified artifact record](../verification/library-0292-release-artifacts.json)
  binds the 20 installed profiles, 29 wheel acceptance cases and retained Coding Lab replays.
- The [independent review](../verification/library-0292-exact-candidate-review.json),
  [Weekly Verification](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/43719714511) and
  [owner authorization](../verification/release-publication-authorization.json)
  record the release gates in [PR #1087](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1087).

TestPyPI verifies the exact archives before the production tag and upload.


## v0.29.2 published and verified

**2026-11-15 (Asia/Kolkata).** The annotated tag targets `ce833894d3acb981551780f2876c42255665efc8`.
The two retained archives were built at `1d297e2dcde8cf29ae3ec1d4288e940cb521ef17` and
preserve Python tree `b79b71451e4f623f7c7075bc22e9240da8b5b19b`.
[PyPI 0.29.2](https://pypi.org/project/structural-lib-is456/0.29.2/) · [GitHub Release](https://github.com/Pravin-surawase/structural_engineering_lib/releases/tag/v0.29.2)

| Artifact | SHA-256 | Bytes |
|---|---|---:|
| `structural_lib_is456-0.29.2-py3-none-any.whl` | `0020714c9f69ce3d7d33b896b04de1d57c07ba63b766c47691f45a070d32bd7a` | 1407773 |
| `structural_lib_is456-0.29.2.tar.gz` | `cfd41e3d6a6b8817ccc18f35c24940b2e2987cd061515a60088e98ae7c31bbd3` | 1193894 |

All 20 installed profiles and 29 exact-wheel acceptance cases passed.
Both archives passed 762 beam and column tests, 13 slab
and footing cases, and the retained Coding Lab replays.
[TestPyPI](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/43722691414) · [Production workflow](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/43722883710)

All six public archive downloads match the qualified hashes. A fresh
PyPI installation imports 0.29.2 from its isolated environment.
The verification receipt SHA-256 is `69b4dece3916e923c1ee0b40b272417acea75cf41a98daab982c6b12bc821203`.
[Public verification receipt](https://github.com/Pravin-surawase/structural_engineering_lib/releases/download/v0.29.2/public-install-verification.json) · [Artifact manifest](https://github.com/Pravin-surawase/structural_engineering_lib/releases/download/v0.29.2/artifact-manifest.json)

The patch integrates the Coding Lab repairs in [PR #1086](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1086).


## v0.30.0 — Prepared candidate (unreleased; on hold)

The qualified software was integrated in [PR #1116](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1116).
The [delivery plan](../planning/beam-column-programme-delivery.md) and
[changelog](../../CHANGELOG.md)
describe the complete candidate scope.

- BEAM05 covers bounded rectangular, T and L multilayer cutoffs and laps,
  varied link pitch, an interior-support haunch and a physical T-flange
  cage. Checked reports, drawings and bar bending schedules share the
  same reinforcement. The original lap cages without compression-bar
  restraint evidence receive HOLD and withhold the checked drawing and
  schedule.
- COL07 covers mixed-bar, slender and circular laps, circular single-plane
  shear and rectangular two-plane shear. The ordinary tied cage checks
  corner bar positions, link engagement and clear spacing.
- SL06 checks supplied B02 and B04 actions through both coefficient routes.
  SERV02 and SERV03 extend direct beam and slab serviceability. The exact
  archive replays include the regular-interior flat slab and its refusals.
- FLOW03 rechecks an edited two-layer cage. DUCT01 and DUCT02 cover regular
  interior and exterior joints in the bounded PROJECT03 frame. PROJECT03
  provides design-review outputs and reconciles member and joint bar marks.

Both archives passed all 20 installed profiles, including 971 beam and column
tests, 25 slab and footing scenarios, and all 39 retained Coding Lab findings
per archive. The exact wheel passed all 29 installed acceptance cases.
The [retained artifact record](../verification/library-0300-release-artifacts.json)
binds those results to the archive hashes and reviewed source.

The imported PROJECT01 and PROJECT02 workflows remain on HOLD. The matched
ETABS source evidence is in [draft PR #1117](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1117).
Project qualification still requires carrying those actions through member
design and checked outputs. PROJECT03 site insertion, temporary supports
and boundary anchorage still require project evidence.
v0.29.2 remains the published release.


## v0.30.0 — Release authorized (2026-11-17)

The owner authorized publication of the retained wheel and source archive
after independent review, [PR Validation](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/43950860538/job/133593527644) and
[Weekly Verification](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/43951200197) passed on the same candidate.

The [exact-candidate review](../verification/library-0300-exact-candidate-review.json)
and [owner authorization](../verification/release-publication-authorization.json)
record the source and archive identities in
[PR #1118](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1118).
TestPyPI verifies both archives before the production tag and upload.


## v0.30.0 published and verified

**2026-11-17 (Asia/Kolkata).** The annotated tag targets `2176154ec5d78f146ebdd6a47af98bc738d7b514`.
Both archives were built at `24d657081027d69a058d3e1e0a321e3d3274349b` from Python tree
`ee48d10cdeaee161163fc4890afc05ffeb1d042c`.
[PyPI 0.30.0](https://pypi.org/project/structural-lib-is456/0.30.0/) · [GitHub Release](https://github.com/Pravin-surawase/structural_engineering_lib/releases/tag/v0.30.0)

| Artifact | SHA-256 | Bytes |
|---|---|---:|
| `structural_lib_is456-0.30.0-py3-none-any.whl` | `50779361e162f835ce86da79c3fbfbd33e794b0263d6dfd801de2c5ce9788611` | 1602804 |
| `structural_lib_is456-0.30.0.tar.gz` | `40aebdb2dc97b63776a4810ae2763114c4aa3ca046cb82ad1b430c844538216d` | 1366442 |

All 20 installed profiles and 29 exact-wheel acceptance cases passed. Each
archive passed 971 beam and column tests, 25 slab and footing scenarios, and
39 retained Coding Lab findings.
[TestPyPI workflow](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/43957482648) · [Production workflow](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/43957873781)

All six public archive downloads match the qualified hashes. A fresh PyPI
installation imports 0.30.0 from its isolated environment. The public
verification receipt SHA-256 is `de6c92b268fd4096bdc1308698b17d3ca95125c8746fd3e141ceb8d440208be9`.
[Public verification receipt](https://github.com/Pravin-surawase/structural_engineering_lib/releases/download/v0.30.0/public-install-verification.json) · [Artifact manifest](https://github.com/Pravin-surawase/structural_engineering_lib/releases/download/v0.30.0/artifact-manifest.json)

The matched FLOW04 source evidence remains in [draft PR #1117](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1117).
PROJECT01 and PROJECT02 remain on HOLD pending member design and checked-output
integration. PROJECT03 remains qualified for the bounded design-review workflow.

## v0.31.0 — Prepared candidate (unreleased; qualification pending)

This candidate combines the corrections prepared after v0.30.0 with strict
ETABS force-format/station/member identity safeguards and Generic span fixes.
Strict Generic input now requires explicit span instead of manufacturing 5 m
geometry, so the documented pre-1.0 compatibility change uses a minor version.
Existing CSVs must supply a finite positive span. No new eccentric-footing or
snapshot-to-section caller API is included. The public baseline at preparation
is v0.30.0; the earlier prepared 0.30.1 archives are retained historical evidence.

The owner authorized completion of the fixes and the sensible release on
18 November 2026. Publication remains conditional on exact replacement wheel
and source-archive qualification, required hosted/cross-platform checks and
review of the final results. The safeguarded A40 special replay remains NOT_RUN;
its source fix and ordinary transport evidence are recorded separately.

## v0.31.0 — Release authorized (2026-11-18)

The owner authorized the completed corrections and the appropriate release.
The required-span compatibility correction selects 0.31.0 under the pre-1.0
minor-version policy. Independent exact-candidate review and the required PR
and cross-platform Weekly checks passed on `07e1449aef93483c1da64e9b671c326019a48709`.

The retained wheel and source archive passed all 20 installed profiles, with
980 beam/column tests, 25 slab/footing scenarios and 56 focused intake controls
per archive, plus three offline broker return/error/timeout controls per archive.
Exact-wheel UAT passed 29 cases. The committed qualification and
review records bind the exact archive hashes and unchanged Python tree.
TestPyPI must verify this retained pair before production publication.

A40 has source and ordinary transport evidence; its safeguarded special replay
remains NOT_RUN. PROJECT01/02 remain HOLD, PROJECT03 retains site evidence
requirements, and FLOW04 stays excluded. No new footing or caller API is
included. Software qualification does not confer professional approval.


## v0.31.1 — Prepared candidate (unreleased; on hold)

This source candidate carries the continuous one-way slab strip-width correction. It is **not tagged or published**. The public package remains 0.31.0. S5 binds qualification to the reviewed source and exact wheel and sdist. Publication requires a separate owner decision. See the [slab rerun guide](../cookbook/python/slab-continuous-one-way.md#rerun-affected-0310-results) and [draft PR #1126](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1126).


## v0.31.1 — Release authorized (2026-11-22)

The owner authorized the exact 0.31.1 wheel and source distribution after installed qualification, independent review and exact-head PR and Weekly checks. Use the retained pair from the continuous one-way slab correction. TestPyPI must return both retained hashes before the production tag and upload. Registry readback and a fresh public install will establish the publication result. The linked evidence records preparation and authorization.

[Retained artifact record](../verification/library-0311-release-artifacts.json) · [Exact review](../verification/library-0311-exact-candidate-review.json) · [Owner authorization](../verification/release-publication-authorization.json)

## v0.31.1 published and verified

**22 November 2026 (Asia/Kolkata).** The annotated tag targets
`3e1ce096868f764d2b830d11b7c8a211c29407b2`. Both archives were built at
`29ee5e25c78c1eb8e80b0e253cbee072a2e9b08f` from Python tree
`c378d67bcce8e403ab9cef86a6c773e057bfbcb8` and
passed 20 installed profiles and 29 exact-wheel acceptance cases. The same
archives were promoted from TestPyPI to PyPI and GitHub without rebuilding.
[Retained artifact record](../verification/library-0311-release-artifacts.json) · [PyPI 0.31.1](https://pypi.org/project/structural-lib-is456/0.31.1/) · [GitHub Release](https://github.com/Pravin-surawase/structural_engineering_lib/releases/tag/v0.31.1)

| Artifact | SHA-256 | Bytes |
|---|---|---:|
| `structural_lib_is456-0.31.1-py3-none-any.whl` | `fbff4a613ece32270647089b4080754869fae45a98081e9edc7a81de42b60ea4` | 1606194 |
| `structural_lib_is456-0.31.1.tar.gz` | `dc4f57b4e7e23bc562634f94c7c2c8430fcf5bd335e7e5ccbc59ea341251c359` | 1366988 |

Both registries and the GitHub downloads returned the qualified archive
hashes. A fresh install from PyPI passed the slab replay at 500, 1,000 and
2,000 mm. The deficient built-in cases returned `FAIL`, the supplied-coefficient
steel-area checks were false, and all passing cookbook controls still returned
`PASS`. The public receipt SHA-256 is
`96867f5cb7a60973341e01ac79e41cf43e9d4284d93dff05975fa0d25b3256ed`.
[Public verification receipt](https://github.com/Pravin-surawase/structural_engineering_lib/releases/download/v0.31.1/public-install-verification.json) · [Slab rerun guide](../cookbook/python/slab-continuous-one-way.md#rerun-affected-0310-results)

TestPyPI finished at 16:17:50 UTC, both registry hashes matched at 16:17:56,
and the production workflow started at 16:18:14. The handoff took 24 seconds
from TestPyPI completion to production dispatch, compared with 4 minutes
57 seconds for 0.31.0. The first install attempt preceded visibility on the
PyPI install index. The retry passed, and verification finished at 16:21:45,
1 minute 27 seconds after the production workflow completed.
[TestPyPI workflow](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/45042932125) · [Production workflow](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/45043064772) · [0.31.0 timing baseline](../planning/structlib-0311-patch-plan.md#release-timing-baseline-and-targets)

## v0.32.0 — Prepared candidate (unreleased; on hold)

The candidate includes Excel setup and a clean-install floor-review guide,
isolated-footing rerun guidance, and safeguards for footing punching, torsion
link enclosure, slab corner coverage, and column restraint. The floor review
retains the governing ETABS row and separates the calculated link-pitch limit
from the practical selection.

The 0.32.0 candidate is not tagged or published. The public package remains
0.31.1. Qualification binds the exact wheel and source distribution to this
source candidate and retains all required checks, including the 85% combined
branch coverage gate. See the [prepared changelog](../../CHANGELOG.md#0320--prepared-candidate-unreleased-on-hold)
and [release qualification handoff](../planning/next-session-brief.md#next-work).

## v0.32.0 — Release authorized (2026-11-29)

The owner's authorization covers the frozen wheel and source distribution from
[#1140](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1140).
Installed qualification, independent software review, and hosted checks passed
before publication. Verify downloads of both archives from TestPyPI before
merging #1140.
After the merge, publish the same archives to PyPI and GitHub and verify the
public downloads against the frozen SHA-256 records.

[Retained artifact record](../verification/library-0320-release-artifacts.json) · [Exact review](../verification/library-0320-exact-candidate-review.json) · [Owner authorization](../verification/release-publication-authorization.json)

## v0.32.0 published and verified

**29 November 2026 (Asia/Kolkata).** The annotated `v0.32.0` tag targets
`2a5f1d81a2cb19d37fec6c0443ca5e7d8344462a` after [#1140](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1140)
merged. The wheel and source archive were built at
`673a1a19528a4d5f75193f5335e8d063e795a817` from Python tree
`2b60070174ad681e31eaa7ec27f1c328d505a3a1`. All 23 installed qualification
profiles passed, including floor review on both archives. Each archive passed
29 installed acceptance cases.

| Archive | SHA-256 | Bytes |
| --- | --- | ---: |
| `structural_lib_is456-0.32.0-py3-none-any.whl` | `380ac2609e1bb7e3eb1f892386668eeb6107728ddc09306d1b4c6c8044fce60b` | 1624541 |
| `structural_lib_is456-0.32.0.tar.gz` | `2c9e69e74d2716ef09bd6d2e44e01aee19bcf878c98ac6b0a04d022773379199` | 1385950 |

Both downloads from TestPyPI matched before the merge. The production
workflow published those same archives to PyPI and GitHub. Anonymous downloads
from both services matched the retained hashes, and a clean PyPI installation
imported 0.32.0. The SHA-256 of the public verification receipt is
`26e1db3e537d9c499cbf3588f115c2ac9bb51af19edea420ba7f5d61afecf485`.
Weekly Verification passed in 9m 49s with the full Python test inventory and
the 85% combined branch coverage gate.

[PyPI](https://pypi.org/project/structural-lib-is456/0.32.0/) · [GitHub release](https://github.com/Pravin-surawase/structural_engineering_lib/releases/tag/v0.32.0) · [Public verification receipt](https://github.com/Pravin-surawase/structural_engineering_lib/releases/download/v0.32.0/public-install-verification.json)
[Retained artifact record](../verification/library-0320-release-artifacts.json) · [TestPyPI workflow](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/46253817820) · [Production workflow](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/46254087196) · [Weekly Verification](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/46252560424)

## v0.32.1 — Prepared candidate (unreleased; on hold)

This corrective candidate carries the report and DXF fixes, local floor
review and status-only sharing changes, the revised package description,
and the post-0.32.0 release recovery checks. The floor evidence covers
prepared inputs and synthetic examples. The authorized real-floor ETABS
and Excel comparison remains separate.

The 0.32.1 candidate is not tagged or published. Public 0.32.0 remains the
current install. Qualification binds the exact archives to the prepared
source and retains the full installed matrix, required PR checks and
four-job Weekly Verification with the 85% combined branch coverage gate.
[Prepared changelog](../../CHANGELOG.md#0321--prepared-candidate-unreleased-on-hold) ·
[Qualification handoff](../planning/next-session-brief.md#next-package-verification)

## v0.32.1 — TestPyPI release authorized (2026-12-01)

The owner authorized a TestPyPI rehearsal of the retained wheel and source
archive from [draft PR #1155](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1155).
The rehearsal verifies both downloaded files against the qualified archives.
Public installation uses 0.32.0. The production package, release tag and
GitHub Release each require the separate production decision.

[Retained artifact record](../verification/library-0321-release-artifacts.json) · [Exact review](../verification/library-0321-exact-candidate-review.json) · [Owner authorization](../verification/release-publication-authorization.json)

## v0.32.1 — Production release authorized (2026-12-01)

The owner authorized the `v0.32.1` tag, production PyPI and the public
GitHub Release for the two retained archives qualified in
[#1155](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1155).
Both TestPyPI downloads matched the frozen SHA-256 hashes. A clean install
of the downloaded wheel reported 0.32.1. Publish the same pair and verify
both public registries before recording delivery.

[TestPyPI workflow](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/46659894637) · [Retained artifact record](../verification/library-0321-release-artifacts.json) · [Exact software review](../verification/library-0321-exact-candidate-review.json)

## v0.32.1 published and verified

**1 December 2026 (Asia/Kolkata).** The annotated `v0.32.1` tag targets
`2af76182b2fa7960c200627c16cfc6ecb4e3c104` after
[#1155](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1155)
merged. The merged tree matches the required PR Gate and retains the
qualified Python tree `fa6f0f6bdfd036ee086433249685c47f59b01aca`.

| Archive | SHA-256 | Bytes |
| --- | --- | ---: |
| `structural_lib_is456-0.32.1-py3-none-any.whl` | `1d2c4932010cbd32acb6535dd691c6ff2019b6d9d41c51e1308fe4643362686d` | 1625941 |
| `structural_lib_is456-0.32.1.tar.gz` | `6961b8579dd88bcfb73ccb089770678828e81801b0968b18f3cd4bd6105d0a28` | 1387584 |

Both TestPyPI downloads matched before the merge. Anonymous downloads
from PyPI and GitHub matched after publication, and a clean PyPI install
imported 0.32.1. The live PyPI page renders the first beam example from the
qualified wheel description. All 23 installed profiles and the 29-case
exact-wheel acceptance run passed. Weekly Verification passed with four
Python shards and 88.96% combined branch-enabled coverage.

[PyPI](https://pypi.org/project/structural-lib-is456/0.32.1/) · [GitHub Release](https://github.com/Pravin-surawase/structural_engineering_lib/releases/tag/v0.32.1) · [Public verification receipt](https://github.com/Pravin-surawase/structural_engineering_lib/releases/download/v0.32.1/public-install-verification.json)
[Artifact record](../verification/library-0321-release-artifacts.json) · [Production workflow](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/46665878422) · [Weekly Verification](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/46657050927)

## v0.33.0 — Prepared candidate (unreleased; on hold)

This candidate includes the work since `v0.32.1`. The published package
remains 0.32.1 during qualification. Recheck earlier beam layouts and
dependent outputs using the [migration guidance](../../CHANGELOG.md#0330--prepared-candidate-unreleased-on-hold).

| Work since the previous tag | Scope in this candidate |
|---|---|
| #1156–#1169 | Publication evidence, startup and development fixes, workbench and dependency updates, typed beam APIs, maintenance and examples |
| #1170–#1176 | Engineering audits through gravity workflows, including member checks and review status |
| #1177–#1181 | CSV and ETABS identity, reports, quantities, CLI, API and browser workflows |
| #1182 and the .NET audit | Workbook source checks and native detailing and selection controls |
| Python audit through `dc4a46a8` | Input contracts, analysis replay, job recovery, ranking, lengths, geometry, acceptance receipts and corresponding native checks |
| #1183–#1185 | Supplied and generated beam checks, gravity summaries, support paths and schedule holds |
| #1186–#1187 | [Synthetic building and selected independent reference cases](../../Python/examples/README.md#synthetic-g1-reference-building) |
| Release reconciliation | Keep both candidate identity and load comparability, refresh footing evidence and align shear metadata, validation tests and API inventories |

The Python wheel and source distribution cover the packaged library.
The source release also includes the application, Excel and .NET changes.
Native application acceptance, real-project checks and professional review
remain separate. The [qualification checklist](../planning/pre-release-checklist.md)
tracks the required stages.

## v0.33.0 — TestPyPI release authorized (2026-12-18)

The owner authorized a TestPyPI rehearsal using the exact wheel and source archive from [PR #1188](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1188). Verify both downloaded files before integration. Production publication, the public GitHub Release and the tag require a separate decision. The current public release is 0.32.1.

[Retained archive record](../verification/library-0330-release-artifacts.json) · [Independent software review](../verification/library-0330-exact-candidate-review.json) · [Owner decision](../verification/release-publication-authorization.json)

## v0.33.0 — Release authorized (2026-12-18)

Both TestPyPI downloads matched the reviewed archives. The owner authorized the v0.33.0 tag at the verified merge and publication of those same bytes to PyPI and GitHub. Public installation verification follows publication.

[Retained archive record](../verification/library-0330-release-artifacts.json) · [Independent software review](../verification/library-0330-exact-candidate-review.json) · [Owner decision](../verification/release-publication-authorization.json)

## v0.33.0 published and verified

**18 December 2026.** [PR #1188](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1188)
merged at [`89d7226a`](https://github.com/Pravin-surawase/structural_engineering_lib/commit/89d7226a101ae6645f2eab90b44eb7c765377598).
The annotated tag `v0.33.0` points to that merge. Its tree matches the
[final PR checks](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/50268674860)
on `8ef5f6f3`. Only the five publication records changed after independent
review of `446a7d83`. The Python source tree remained `56d4ecc3`.

| File | SHA-256 | Bytes |
|---|---|---:|
| `structural_lib_is456-0.33.0-py3-none-any.whl` | `a7ff26eb3ab892ac7b61722ece09ecff5465db31bd21ed1ef8690219a85d728b` | 1680050 |
| `structural_lib_is456-0.33.0.tar.gz` | `cf9323e91f52997a52c41efa54fa317deef07257ef895db7fcb13a655379afdf` | 1437465 |

The retained pair passed all 23 installed profiles and 29 wheel acceptance
cases. Anonymous TestPyPI, PyPI and GitHub downloads matched both retained
files. A clean PyPI install reported 0.33.0. The published example returned
`PASS` and 770 mm². Nine beam and gravity checks reproduced the qualified
outcomes, including failure and incomplete results. Eleven public sample
files matched their tagged sources.

[PyPI](https://pypi.org/project/structural-lib-is456/0.33.0/) · [GitHub Release](https://github.com/Pravin-surawase/structural_engineering_lib/releases/tag/v0.33.0) · [Production workflow](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/50269592133) · [Public verification receipt](https://github.com/Pravin-surawase/structural_engineering_lib/releases/download/v0.33.0/public-install-verification.json)

[Recheck saved beam results](release-status.md#recheck-saved-beam-results).
Software verification leaves the synthetic G+1 building on HOLD. Independent
verification and qualified professional review remain necessary for engineering use.

## v0.34.0 — Prepared candidate (unreleased; on hold)

Prepared from all 43 merged changes since `v0.33.0` through `771db22b`.
Version 0.34.0 is not tagged or published at this stage. The public
installation guide stays on the last verified distribution.

| Integrated changes | Candidate scope |
|---|---|
| #1189–#1197 | Public release readback, installed reference controls, column failures, signed member actions, slab load ownership, joint equilibrium and base reaction checks |
| #1198–#1205 | Footing checks, synthetic connection assumptions, floor and stair loads, candidate selection, connected beam trials and the pause before D13D |
| #1206–#1215 | Independent review of slabs and service response, beam links, concurrent actions, cracked sections, column restraints and joint details |
| #1216–#1223 | Strap faces and placement, landing design, maintenance, supplied slab and footing reinforcement, strain and dowel paths |
| #1224–#1231 | Python summaries, composition, supplied reinforcement and quantities, internal caller migration and saved input compatibility |

Review the [migration advice](../migration/python-compatibility-review.md#saved-input-and-result-compatibility)
before reusing inputs from older builds. Recompute prior passes from
the corresponding requests. Keep unresolved checks and failed layouts.
The wheel and source archive distribute the Python package. Repository
examples and application integrations have separate execution requirements.
No building approval follows from software verification. The synthetic
G+1 example remains on HOLD and D13D stays paused.

The [release checklist](../planning/pre-release-checklist.md) tracks
qualification, review and the separate publication decisions.

## v0.34.0 — TestPyPI release authorized (2026-12-20)

The owner authorized an unpublished draft and TestPyPI upload of the
reviewed wheel and source archive from [PR #1232](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1232).
Verify both downloads before integration. The public release remains
0.33.0. Record the separate production decision after verifying the
staged downloads, before the merge, tag, PyPI upload and public release.

[Retained archives](../verification/library-0340-release-artifacts.json) · [Independent review](../verification/library-0340-exact-candidate-review.json) · [Owner decision](../verification/release-publication-authorization.json)

## v0.34.0 — Production release authorized (2026-12-20)

The owner authorized merging [PR #1232](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1232),
tagging the verified merge and publishing the unchanged archives to
PyPI and GitHub. The [TestPyPI files](https://test.pypi.org/project/structural-lib-is456/0.34.0/)
from the [staging workflow](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/50667657694) matched the [reviewed pair](../verification/library-0340-release-artifacts.json)
on download. The clean installed wheel reported 0.34.0 and all 461
packaged files matched.

[Software review](../verification/library-0340-exact-candidate-review.json) · [Owner authorization](../verification/release-publication-authorization.json)

Public availability and installation still require separate verification.
D13D is paused and the building remains on HOLD.

## v0.34.0 published and verified

On 20 December 2026, [PR #1232](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1232) delivered the changes
through #1231. The [tagged source](https://github.com/Pravin-surawase/structural_engineering_lib/tree/v0.34.0) identifies
`7ecb422cce2ded9823eecaaec7d9322197153509`.

The two files downloaded from TestPyPI, [PyPI](https://pypi.org/project/structural-lib-is456/0.34.0/)
and [GitHub](https://github.com/Pravin-surawase/structural_engineering_lib/releases/tag/v0.34.0) matched the [qualified archives](../verification/library-0340-release-artifacts.json).
A clean install from PyPI reported 0.34.0.

[Independent software review](../verification/library-0340-exact-candidate-review.json) · [Publication run](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/50668287176) · [Public verification receipt](https://github.com/Pravin-surawase/structural_engineering_lib/releases/download/v0.34.0/public-install-verification.json) · [Migration advice](../migration/python-compatibility-review.md#saved-input-and-result-compatibility)

Software verification covers the named cases. Engineering review remains
required. The synthetic building stays on HOLD.

## v0.35.0 — Prepared candidate (unreleased; on hold)

This candidate includes all 23 changes merged after `v0.34.0` through
`b1d23153`. Version 0.35.0 is not tagged or published at this stage.
Public installation commands remain on the verified version.

| Merged PRs | Scope |
|---|---|
| #1233–#1236 | Verified installation guides, seismic beam and joint detailing, engineering review plan and professional practice |
| #1237–#1240 | Signed inputs, steel behaviour, section equilibrium, sizing and supplied flexural reinforcement |
| #1241–#1244 | Placed layers, assembled footing cages, development, anchorage, shear and torsion |
| #1245–#1246 | Staged service deflections, column interaction, lengths and confinement |
| #1247–#1251 | Supplied beam and column workflows, including slender and circular members, reports and schedules |
| #1252–#1255 | Supplied slabs, braced walls, straight stairs and deep beams |

Follow the [upgrade guide](../migration/python-compatibility-review.md#upgrading-from-0340-to-0350)
before reusing saved inputs. The [engineering record](../planning/engineering-verification.md)
describes individual case limits. G+1 remains on HOLD and D13D remains
paused. Software qualification does not confer professional approval.

## v0.35.0 — TestPyPI release authorized (2026-12-30)

The owner authorized an unpublished draft and TestPyPI upload for the
two [retained archives](../verification/library-0350-release-artifacts.json)
from [PR #1256](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1256).
The [independent review](../verification/library-0350-exact-candidate-review.json)
and both hosted checks cover `e5e80488`. The [Pillow decision](../verification/library-0350-pillow-risk.json)
applies only while the recorded conditions hold. The [owner authorization](../verification/release-publication-authorization.json)
covers staging. Verify both TestPyPI downloads before seeking approval to merge,
tag and publish. The current public version remains 0.34.0.

## v0.35.0 — Production release authorized (2026-12-30)

The owner authorized merging [PR #1256](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1256)
after final checks, tagging the verified merge and publishing the same two
archives to PyPI and GitHub. Both [TestPyPI downloads](https://test.pypi.org/project/structural-lib-is456/0.35.0/)
from the [staging run](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/52628998575)
matched the [reviewed archives](../verification/library-0350-release-artifacts.json)
byte for byte. The clean installed wheel reported 0.35.0. All 466 package
files matched the source archive and reviewed Python tree.

[Independent review](../verification/library-0350-exact-candidate-review.json) · [Dependency decision](../verification/library-0350-pillow-risk.json) · [Owner authorization](../verification/release-publication-authorization.json)

Verify the public downloads and installation after publication.
D13D stays paused and G+1 remains on HOLD.

## v0.35.0 published and verified

[PR #1256](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1256)
merged at [91d46a8d](https://github.com/Pravin-surawase/structural_engineering_lib/commit/91d46a8d69c2bc98a15a8be56c41a05c9ac6b417).
The [production workflow](https://github.com/Pravin-surawase/structural_engineering_lib/actions/runs/52634627077)
published the retained files from that tag without rebuilding them.
The [GitHub release](https://github.com/Pravin-surawase/structural_engineering_lib/releases/tag/v0.35.0)
went live on 29 December 2026 at 23:16 UTC (30 December in India).

The [public receipt](https://github.com/Pravin-surawase/structural_engineering_lib/releases/download/v0.35.0/public-install-verification.json)
records identical wheel and source archive downloads from TestPyPI,
[PyPI](https://pypi.org/project/structural-lib-is456/0.35.0/) and GitHub.
A clean installation reported 0.35.0. All 466 installed files matched the
reviewed package source. The examples reproduced the expected beam result,
the nine column cases and the deep beam PASS, FAIL and HOLD controls.
All 11 tagged sample downloads matched the Git tree.

The [Pillow decision](../verification/library-0350-pillow-risk.json) remains
limited to the recorded lock and four optional installations. It expires
on 5 January 2027 at 00:00 UTC and cannot carry forward. Use the
[upgrade guide](../migration/python-compatibility-review.md#upgrading-from-0340-to-0350)
before relying on saved designs. G+1 remains on HOLD and D13D stays paused.
