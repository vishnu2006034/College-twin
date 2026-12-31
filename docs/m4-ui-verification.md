# M4 D6 risk UI verification — 12 October 2026

D6 is implemented in the local working tree, building on the existing D5 API and unfinished risk screen. This record describes local verification, not deployment or teammate acceptance.

## Behavior

The authenticated workspace provides a paginated synthetic-student selector, section-scoped course offerings and a midnight IST cutoff date. Cutoffs respect model availability and the exclusive offering-term end. Forecasts show the 14-day window, history counts/coverage, classification threshold and synthetic-data limitations. Insufficient history displays no score. Model version, artifact checksum, source/training editions and student/offering IDs are available under Prediction provenance.

Changing inputs clears previous results and invalidates pending predictions. Source identity/cutoff mismatches and changed model identity/checksum are rejected. Failed reloads clear the previously loaded model. Room closures do not modify forecasts; campus mappings remain unconfirmed.

## Checks

| Check | Result |
| --- | --- |
| Frontend suite | PASS — 47 tests across 7 files, including 9 risk-screen cases |
| Full backend suite with real PostgreSQL | PASS — 173 tests, zero skips; isolated schemas in college_twin_test |
| Production build | PASS — TypeScript and Vite; existing large Three.js chunk warning remains |
| Ruff for prediction API/integration tests | PASS |
| Diff whitespace | PASS |
| Browser planner login and student/course selection | PASS — real endpoints, disposable seed-42 edition, 16 weeks and 2 students/section |
| Classroom forecast at 30 March 2026 midnight IST | PASS — 20.1% risk; 28/28 observed sessions, 100% coverage; provenance expanded and inspected |
| Weekly lab selected with keyboard | PASS — prior result cleared; 4/4 observations yields insufficient history and no probability |
| Browser visual inspection | PASS — forecast and expanded provenance readable at the default viewport |
| Narrow viewport, complete keyboard route, viewer browser flow | NOT TESTED in this task; part of M5 E2/E3 |
| Quantitative prediction/browser performance and teammate acceptance | NOT TESTED |

Initial sandbox runs encountered Windows dependency-file and PostgreSQL network access errors. The reported passing suites/build ran with approved access outside the sandbox. Backend warnings concern existing Starlette/AnyIO/Alembic deprecations. The browser showed the existing WebGL fallback, so this is not evidence of 3D rendering performance.

## Reproduce

Run `npm test` and `npm run build` from frontend. Run the backend suite with TEST_DATABASE_URL pointing to a dedicated database ending in `_test`, as described in the README. Base and ML dependency locks are required for the full suite.

For disposable browser verification, run `scripts/preview_m2.py --weeks 16 --origin <frontend-origin>` with the repository Python environment, then start the frontend. The script documents its test-only login and schema lifecycle. Select Attendance risk, calculate the first classroom offering at the default cutoff, inspect provenance, then select the weekly lab and calculate again.

Next: M5 E1 integrated demo verification. Human mapping approval, domain sign-off and presentation-machine acceptance remain open.
