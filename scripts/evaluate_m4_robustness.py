"""Evaluate D4 without refitting on stress data or changing the D3 threshold."""

import json
import sys
from datetime import timedelta
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


def main():
    from app.generator import GeneratorConfig, generate
    from app.risk_dataset import TemporalPlan, extract_examples, partition_examples, summarize
    from app.risk_evaluation import fit_models
    from app.risk_robustness import frozen_scores, stress_edition, student_bootstrap

    source = generate(GeneratorConfig())
    rows = extract_examples(source)
    start = rows[0].cutoff
    plan = TemporalPlan(validation_start=start + timedelta(weeks=8),
                        test_start=start + timedelta(weeks=12),
                        test_end=start + timedelta(weeks=16))
    split = partition_examples(rows, plan)
    model, dummy, threshold = fit_models(split["partitions"]["train"],
                                        split["partitions"]["validation"])
    fitted_before = model.named_steps["logisticregression"].coef_.copy()
    report = {
        "scope": "Synthetic D4 conditional uncertainty and stress evaluation; no retuning",
        "training_edition_hash": source["edition"]["logical_content_hash"],
        "plan": plan.model_dump(mode="json"), "logistic_threshold": threshold,
        "versions": {n: version(n) for n in ("numpy", "scipy", "scikit-learn")},
        "scenarios": {},
    }
    scenarios = [("original_test", source, rows, {"kind": "original"}),
                 ("new_seed_43", generate(GeneratorConfig(seed=43)), None,
                  {"kind": "new synthetic cohort; same generator distribution", "seed": 43})]
    for name, mode, fraction, beginning in [
        ("attendance_drop", "drop", .30, plan.test_start),
        ("high_attendance_imbalance", "improve", .95, plan.test_start),
        ("sparse_history", "delay", .30, start),
    ]:
        dataset, manifest = stress_edition(source, name=name, starts_at=beginning,
                                           fraction=fraction, mode=mode)
        scenarios.append((name, dataset, None, manifest))
    for name, dataset, extracted, manifest in scenarios:
        print(f"Evaluating {name}", flush=True)
        extracted = extracted if extracted is not None else extract_examples(dataset)
        partition = partition_examples(extracted, plan)
        test = partition["partitions"]["test"]
        outcome = {"manifest": manifest, "edition_id": str(dataset["edition"]["id"]),
                   "edition_hash": dataset["edition"]["logical_content_hash"],
                   "counts": summarize(extracted, partition)}
        if len({r.student_id for r in test}) >= 2:
            y, scores = frozen_scores(test, model, dummy, threshold)
            outcome["evaluation"] = student_bootstrap(y, scores, [r.student_id for r in test])
        else:
            outcome["evaluation"] = None
            outcome["reason"] = "Fewer than two students with eligible labelled test examples"
        report["scenarios"][name] = outcome
    assert (model.named_steps["logisticregression"].coef_ == fitted_before).all()
    report["coefficients_unchanged"] = True
    (ROOT / "docs/m4-robustness.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8",
    )
    print("Saved docs/m4-robustness.json", flush=True)


if __name__ == "__main__":
    main()
