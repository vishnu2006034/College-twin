# M4 D4 uncertainty and stress evaluation — 11 October 2026

Executed five offline scenarios using the D3 seed-42 training/validation splits, fixed logistic parameters and validation-selected threshold **0.35**. No stress/test data was used to refit, select thresholds or choose a new model. The original D3 test scores were reproduced. Raw counts, provenance, transformation manifests, all three methods' metrics and intervals are in [m4-robustness.json](m4-robustness.json).

## Uncertainty method

500 deterministic bootstrap draws (seed 20261011) sample students with replacement, keeping every selected student's course/cutoff rows together and retaining duplicate draws. Each draw is shared across methods, allowing paired logistic-minus-rule F1 differences. Reported ranges are the 2.5th/97.5th percentiles. Undefined metrics are counted separately; intervals are suppressed when fewer than 90% of draws are defined. These are conditional intervals for fixed fitted models and the observed synthetic student population; training variability and shared section/week effects are not captured. A small-cohort interval is exploratory, not evidence of reliability.

The percentile procedure is consistent with the resampling approach described in [SciPy's bootstrap reference](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.bootstrap.html), with student groups, rather than individual rows, as this implementation's sampling unit. Metrics retain the D3 definitions; see [scikit-learn's metric reference](https://scikit-learn.org/stable/modules/model_evaluation.html). Average precision is explicitly reported, not mislabeled as trapezoidal PR-AUC.

## Results

| Scenario | Eligible test rows | Risk prevalence | Rule F1 | Logistic F1 | Logistic F1 percentile interval |
| --- | ---: | ---: | ---: | ---: | --- |
| Original seed 42 | 2,160 | 37.27% | 0.634 | 0.653 | 0.612–0.691 |
| Separate seed 43 | 2,160 | 36.90% | 0.609 | 0.629 | 0.579–0.673 |
| Attendance drop | 2,160 | 88.10% | 0.720 | 0.800 | 0.776–0.826 |
| High-attendance imbalance | 2,160 | 0.046% (one positive) | 0.0041 | 0.0029 | 0.000–0.009 |
| Sparse observations | 7 | 42.86% | 0.400 | 0.667 | 0.000–1.000 |

On the original test set the paired F1-difference interval is **−0.000059 to 0.036967**; seed 43 is **−0.000592 to 0.039291**. Both include zero, so the modest observed F1 advantage does not establish a reliable improvement under this procedure. No production choice is made from these checks.

The attendance-drop F1 increase accompanies a large prevalence increase; it is not evidence that the shifted task became better calibrated. Logistic Brier score worsens from 0.186 to 0.286. Under high-attendance imbalance the model makes **698 false-positive predictions for one true positive**. Sparse observations leave only seven eligible labelled examples; that subset is heavily selected and cannot support a useful performance conclusion. Null/undefined draw counts remain visible in the JSON.

## Scenario construction and boundaries

- Seed 43 uses the same generator distribution with a separately seeded synthetic cohort. This checks seed dependence, not real-world transfer.
- Attendance drop deterministically converts 30% of selected present records to absent from the test boundary (30 March) onward.
- High-attendance imbalance converts 95% of selected absent records to present from the same boundary onward.
- Sparse observations delay 30% of selected attendance timestamps by 120 days from the source start. Records remain in the artifact but are unavailable at feature/label cutoffs. Test exclusions include 2,586 insufficient-history rows, 287 missing-label rows and 960 boundary-purged rows. Missing outcomes are never invented.

Selection uses a stable hash of the transformation specification and record ID; transformations are deterministic under source reordering. Each derived fixture has a distinct edition ID/content hash and an explicit source/transformation manifest. Its structural generator version stays v1 because the relational timetable is unchanged; it is clearly labelled as a derived evaluation fixture, not an unmodified generator output. Row IDs are retained for comparison. These fixtures are in-memory evaluation inputs, not database imports, and no application edition is modified.

The drop/improvement persists after the boundary. Later test cutoffs can therefore observe earlier shifted attendance in their own historical features; this evaluates adaptation of fixed feature rules over time, not exclusively an unseen instantaneous shock. Sparse-history counts and all scenario metrics use the same D1 eligibility policy. None of these stress strengths was tuned to optimize results.

## Verification and reproduction

Eleven D4 tests pass: whole-cluster duplicate draws, reproducibility, zero paired difference for identical predictions, undefined metrics, invalid inputs, source immutability, exact shift boundaries, delayed-history exclusion, order-independent transformations and prediction-only scoring. The combined suite passed 130 tests before the final prediction-only case was added; that final 11-case D4 run passed separately. Ruff, Python compilation and diff whitespace checks passed. No database or browser behavior changed.

After installing both the base and ML dependency locks:

```powershell
.\.venv\Scripts\python.exe scripts/evaluate_m4_robustness.py
```

The script fits D3 once, evaluates the fixed models, checks unchanged coefficients and writes aggregate JSON. No executable model is persisted. D4 software/evidence is complete within this synthetic scope; team/domain acceptance remains open. Next: D5 trusted model artifacts, manifests and an authenticated prediction API with provenance and insufficient-data handling. D6 is the risk UI.
