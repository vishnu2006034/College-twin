from datetime import UTC, datetime

import numpy as np
import pytest

from app.generator import GeneratorConfig, content_hash, generate
from app.risk_dataset import extract_examples
from app.risk_robustness import (
    cluster_indices,
    frozen_scores,
    stress_edition,
    student_bootstrap,
)


def scores(y):
    values = np.asarray(y, dtype=float)
    return {name: (values, values.astype(int))
            for name in ("dummy_prior", "current_rate_rule", "logistic_regression")}


def test_clusters_keep_all_rows_and_duplicate_draws():
    class Draw:
        def integers(self, *args):
            return [1, 1]
    assert cluster_indices(["a", "b", "a", "b", "b"], Draw()).tolist() == [1, 3, 4, 1, 3, 4]


def test_paired_identical_models_have_zero_f1_difference():
    y = [0, 1, 0, 1]
    first = student_bootstrap(y, scores(y), ["a", "a", "b", "b"], repeats=20)
    assert first == student_bootstrap(y, scores(y), ["a", "a", "b", "b"], repeats=20)
    assert first["logistic_minus_rule_f1"]["percentile_95"] == [0, 0]
    assert first["intervals"]["logistic_regression"]["f1"]["percentile_95"] == [1, 1]


def test_single_class_metrics_report_undefined_draws():
    result = student_bootstrap([0, 0], scores([0, 0]), ["a", "b"], repeats=10)
    value = result["intervals"]["logistic_regression"]["average_precision"]
    assert value == {"valid_draws": 0, "undefined_draws": 10, "percentile_95": None}


@pytest.mark.parametrize("groups,repeats", [(["a", "a"], 10), (["a"], 10), (["a", "b"], 1)])
def test_invalid_bootstrap_inputs(groups, repeats):
    with pytest.raises(ValueError):
        student_bootstrap([0, 1], scores([0, 1]), groups, repeats=repeats)


@pytest.fixture(scope="module")
def source():
    return generate(GeneratorConfig(weeks=4, students_per_section=1))


@pytest.mark.parametrize("mode,status", [("drop", "absent"), ("improve", "present")])
def test_full_shift_changes_only_post_boundary_and_keeps_source(source, mode, status):
    boundary = datetime(2026, 1, 19, tzinfo=UTC)
    before = content_hash(source["tables"])
    changed, manifest = stress_edition(source, name="fixture", starts_at=boundary,
                                       fraction=1, mode=mode)
    sessions = {s["id"]: s for s in source["tables"]["class_session"]}
    for old, new in zip(source["tables"]["attendance"], changed["tables"]["attendance"]):
        expected = status if sessions[old["session_id"]]["starts_at"] >= boundary else old["status"]
        assert new["status"] == expected
    assert manifest["changed_records"] > 0
    assert changed["edition"]["id"] != source["edition"]["id"]
    assert content_hash(source["tables"]) == before
    assert extract_examples(changed)


def test_delayed_observations_create_insufficient_history(source):
    changed, _ = stress_edition(source, name="sparse", starts_at=datetime(2026, 1, 1, tzinfo=UTC),
                                fraction=1, mode="delay")
    rows = extract_examples(changed)
    assert all(r.calculation.features is None for r in rows)
    assert all(r.calculation.status == "insufficient_data" for r in rows)


def test_order_independent_shift(source):
    changed, first = stress_edition(source, name="test", starts_at=datetime(2026, 1, 1, tzinfo=UTC),
                                    fraction=.3, mode="drop")
    reordered = {"edition": source["edition"],
                 "tables": {k: list(reversed(v)) for k, v in source["tables"].items()}}
    other, second = stress_edition(reordered, name="test",
                                   starts_at=datetime(2026, 1, 1, tzinfo=UTC),
                                   fraction=.3, mode="drop")
    assert first == second
    assert changed["edition"]["logical_content_hash"] == other["edition"]["logical_content_hash"]


def test_frozen_scoring_only_predicts_and_preserves_threshold(source):
    rows = [r for r in extract_examples(source)
            if r.calculation.features is not None and r.calculation.label is not None]

    class Frozen:
        def fit(self, *args):
            raise AssertionError("Stress scoring must never fit")

        def predict_proba(self, x):
            return np.tile([.6, .4], (len(x), 1))

    y, result = frozen_scores(rows, Frozen(), Frozen(), .35)
    assert len(y) == len(rows)
    assert result["logistic_regression"][1].all()
    assert not result["dummy_prior"][1].any()
