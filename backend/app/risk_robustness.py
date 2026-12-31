"""D4 conditional student-bootstrap uncertainty and labelled synthetic stress fixtures."""

from copy import deepcopy
from datetime import timedelta
from hashlib import sha256
from uuid import uuid5

import numpy as np

from app.generator import content_hash, validate_dataset
from app.risk_evaluation import arrays, metrics

MEASURES = ("precision", "recall", "f1", "average_precision", "brier_score")


def stress_edition(dataset, *, name, starts_at, fraction, mode):
    """Produce a new, identified evaluation edition without changing the source.

    Stable record hashes choose rows independently of input order or RNG iteration.
    Delayed observations remain in the source but are unknown at example cutoffs.
    """
    if mode not in {"drop", "improve", "delay"} or not 0 <= fraction <= 1:
        raise ValueError("Invalid stress mode or fraction")
    if starts_at.tzinfo is None:
        raise ValueError("Stress start must be timezone aware")
    validate_dataset(dataset)
    result = deepcopy(dataset)
    spec = f"m4-stress-v1:{name}:{starts_at.isoformat()}:{fraction}:{mode}"
    edition_id = uuid5(dataset["edition"]["id"], spec)
    sessions = {s["id"]: s for s in result["tables"]["class_session"]}
    changed = 0
    for row in result["tables"]["attendance"]:
        score = int(sha256(f'{spec}:{row["id"]}'.encode()).hexdigest()[:16], 16) / 2**64
        if sessions[row["session_id"]]["starts_at"] < starts_at or score >= fraction:
            continue
        if mode == "drop" and row["status"] == "present":
            row["status"] = "absent"
            changed += 1
        elif mode == "improve" and row["status"] == "absent":
            row["status"] = "present"
            changed += 1
        elif mode == "delay":
            row["recorded_at"] += timedelta(days=120)
            changed += 1
    for values in result["tables"].values():
        for row in values:
            row["edition_id"] = edition_id
    result["edition"]["id"] = edition_id
    result["edition"]["logical_content_hash"] = content_hash(result["tables"])
    validate_dataset(result)
    return result, {
        "transformation_version": "m4-stress-v1", "name": name, "mode": mode,
        "starts_at": starts_at.isoformat(), "fraction": fraction,
        "changed_records": changed, "source_edition_id": str(dataset["edition"]["id"]),
        "source_hash": dataset["edition"]["logical_content_hash"],
        "note": "Derived evaluation fixture, not an unmodified generator output",
    }


def frozen_scores(rows, model, dummy, threshold):
    x, y = arrays(rows)
    logistic = model.predict_proba(x)[:, 1]
    prior = dummy.predict_proba(x)[:, 1]
    rule = (x[:, 0] < rows[0].policy.risk_threshold).astype(int)
    return y, {
        "dummy_prior": (prior, prior >= .5),
        "current_rate_rule": (rule.astype(float), rule),
        "logistic_regression": (logistic, logistic >= threshold),
    }


def cluster_indices(groups, rng):
    """Draw students with replacement, retaining every row and duplicate draw."""
    names = sorted(set(groups))
    values = np.asarray(groups)
    members = [np.flatnonzero(values == name) for name in names]
    return np.concatenate([members[i] for i in rng.integers(0, len(names), len(names))])


def student_bootstrap(y, scores, students, *, repeats=500, seed=20261011):
    if repeats < 2 or len(y) != len(students) or len(set(students)) < 2:
        raise ValueError("Bootstrap requires at least two students, aligned rows and two draws")
    y = np.asarray(y)
    point = {name: metrics(y, *values) for name, values in scores.items()}
    samples = {name: {metric: [] for metric in MEASURES} for name in scores}
    differences = []
    rng = np.random.default_rng(seed)
    for _ in range(repeats):
        index = cluster_indices(students, rng)
        draw = {}
        for name, (probabilities, predicted) in scores.items():
            result = metrics(y[index], np.asarray(probabilities)[index], np.asarray(predicted)[index])
            draw[name] = result
            for metric in MEASURES:
                value = result[metric]
                if value is not None:
                    samples[name][metric].append(value)
        a, b = draw["logistic_regression"]["f1"], draw["current_rate_rule"]["f1"]
        if a is not None and b is not None:
            differences.append(a - b)

    def interval(values):
        # Do not silently report an interval based on a tiny defined subset.
        return {
            "valid_draws": len(values), "undefined_draws": repeats - len(values),
            "percentile_95": np.quantile(values, [.025, .975]).tolist()
            if len(values) >= .9 * repeats else None,
        }

    return {
        "students": len(set(students)), "repeats": repeats, "seed": seed,
        "method": "Paired student-cluster percentile bootstrap; fixed fitted models/threshold",
        "point": point,
        "intervals": {name: {metric: interval(values) for metric, values in measures.items()}
                      for name, measures in samples.items()},
        "logistic_minus_rule_f1": interval(differences),
    }
