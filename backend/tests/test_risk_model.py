from hashlib import sha256

import numpy as np
import pytest
from pydantic import ValidationError

from app.attendance_risk import RiskFeatures
from app.risk_model import load_model, probability, read_artifact


def test_artifact_matches_sklearn_pipeline_math():
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    model, checksum = load_model()
    assert len(checksum) == 64
    pipeline = make_pipeline(SimpleImputer(), StandardScaler(), LogisticRegression())
    imputer, scaler, logistic = pipeline.steps[0][1], pipeline.steps[1][1], pipeline.steps[2][1]
    imputer.fit(np.array([model.medians, model.medians]))
    scaler.fit(np.array([model.means, model.means]))
    scaler.mean_, scaler.scale_ = np.array(model.means), np.array(model.scales)
    logistic.classes_ = np.array([0, 1])
    logistic.coef_ = np.array([model.coefficients])
    logistic.intercept_ = np.array([model.intercept])
    logistic.n_features_in_ = 5
    for rate, trend in [(0, None), (.75, -.2), (1, .5)]:
        features = RiskFeatures(attendance_rate=rate, observed_sessions=12,
                                consecutive_absences=2, attendance_trend=trend, coverage=.8)
        values = [[rate, 12, 2, np.nan if trend is None else trend, .8]]
        assert probability(model, features) == pytest.approx(pipeline.predict_proba(values)[0, 1],
                                                            abs=1e-12)


def test_checksum_and_schema_reject_tampering(tmp_path):
    model, _ = load_model()
    path = tmp_path / "model.json"
    payload = model.model_dump_json().encode()
    path.write_bytes(payload)
    checksum = sha256(payload).hexdigest()
    assert read_artifact(path, checksum) == model
    path.write_bytes(payload + b" ")
    with pytest.raises(ValueError, match="checksum"):
        read_artifact(path, checksum)


@pytest.mark.parametrize("change", [
    {"scales": [0] * 5}, {"coefficients": [1]}, {"features": ["student_id"]},
    {"intercept": float("nan")}, {"schema_version": 99},
])
def test_invalid_artifact_parameters(change):
    model, _ = load_model()
    with pytest.raises(ValidationError):
        type(model).model_validate(model.model_dump() | change)
