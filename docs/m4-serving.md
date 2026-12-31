# M4 D5 model artifact and prediction API — 11 October 2026

Implemented a repository-owned JSON model artifact and authenticated read-only prediction endpoints. The D6 prediction screen is now implemented; see [UI verification](m4-ui-verification.md). No database migration is required, no prediction run is persisted, and no source records or room mappings are changed.

## Artifact and trust boundary

`backend/app/artifacts/attendance-logistic-v1.json` contains the reviewed D3 median imputation, standardization, coefficients, intercept, threshold, feature order, policy, training-edition provenance, dependency versions and evaluation-report checksum. `registry.json` pins its SHA-256. Both ship as package data and must be controlled by the deployment owner. Requests cannot choose a file path, upload a model, or update the registry.

The loader checks the pinned checksum, 16 KiB size cap, schema/version, exact feature names, parameter dimensions, finite parameters and positive scales. Missing or invalid artifacts return a sanitized 503. Checksums detect mismatches, not malicious replacement of both trusted files; this is not a signed-model infrastructure. Serving uses Python arithmetic and does not import sklearn or deserialize pickle/joblib. Model scores are verified against scikit-learn calculations, including missing-trend imputation.

Reproduce the export from the reviewed D3 report:

```powershell
.\.venv\Scripts\python.exe scripts/export_m4_model.py
```

Re-exporting identical bytes is allowed. Changing an existing model version's bytes is rejected; a new version requires a deliberate code/artifact/registry review. Training dependencies remain in the separate ML lock. This step exports D3 parameters; it does not retrain or promote an automatically selected winner. The [D4 limitations](m4-robustness.md) remain applicable.

## API contract

Both routes use the existing session authentication and allow planner/viewer read access:

- `GET /api/v1/risk/model`: model version, checksum, availability date, policy and training edition/hash.
- `GET /api/v1/risk/prediction?edition_id=<uuid>&student_id=<uuid>&offering_id=<uuid>&cutoff=<aware ISO timestamp>`: score one student within one course offering from a frozen edition.

Use the authenticated `/api/docs` workflow/client session and real IDs from the edition. URL-encode timestamps, especially the `+` in timezone offsets. D6 provides a paginated student list and student-scoped course selection through authenticated GET /api/v1/risk/students and GET /api/v1/risk/offerings.

The prediction response includes model version/checksum and availability, training edition/hash, source edition/hash, student/offering, cutoff, 14-day horizon end, policy, feature values, observed/expected history counts and coverage. `status=eligible` supplies `risk_probability` and `at_risk` (probability >= 0.35). `status=insufficient_data` returns both as null. The policy's 0.75 attendance-label threshold is distinct from the classifier's 0.35 probability threshold. Every response is explicitly synthetic and says the forecast is not a confirmed outcome.

Checks enforce a frozen supported-generator edition, edition-scoped IDs, student/offering section agreement and cutoff inside the offering term. Cutoffs before **30 March 2026 00:00 IST** are rejected because the model/threshold used outcomes through the validation boundary; historical predictions must not silently use later training information. Naive timestamps are rejected. Forecast horizons may extend past the edition's final date because inference needs only historical observations, not future labels; no evaluation label is fabricated or returned.

The SQL query reads at most 1,001 historical sessions and rejects more than 1,000. It selects only sessions beginning within the trailing 28 days and ending by cutoff, with an edition/student-scoped outer join to attendance recorded by cutoff. Unknown attendance is retained as missing coverage. D1 also checks status-observation timing, so future cancellation/held outcomes cannot leak into features. Weekly labs generally remain insufficient under the five-observation policy.

These are read-only GETs and use the project's existing authentication/error/cache-control conventions. There is no public training/upload endpoint, prediction persistence, model-selection switch or claimed production performance benchmark.

## Verification

Real PostgreSQL/TestClient checks cover anonymous rejection, planner and viewer requests, exact feature/score agreement, artifact/source provenance, early/naive/out-of-term cutoffs, missing editions, wrong-section students, weekly-lab insufficiency and late attendance remaining unknown. Unit checks cover checksum tampering, invalid dimensions/schema/scales/nonfinite parameters, scikit-learn score parity and sanitized model failures.

The first complete suite had 167 passes and four fixture-setup errors caused by Windows sandbox temporary-directory permissions. Approved execution outside the sandbox passed **173 tests, zero skips**, including the final late-observation/error-response tests. Ruff, compilation and identical artifact re-export passed. No browser, production deployment or wheel-install claim is made. Existing Starlette/AnyIO/Alembic deprecation warnings remain.

D6 is implemented and verified; next is M5 integrated demo acceptance.
