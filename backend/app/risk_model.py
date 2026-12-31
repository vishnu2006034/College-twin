"""Trusted repository-owned JSON model; serving requires no sklearn or pickle."""

import hashlib
import json
import math
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from app.attendance_risk import RiskFeatures, RiskPolicy

FEATURES = ("attendance_rate", "observed_sessions", "consecutive_absences",
            "attendance_trend", "coverage")
ARTIFACTS = Path(__file__).parent / "artifacts"


class RiskModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)
    schema_version: Literal[1] = 1
    model_version: Literal["attendance-logistic-v1"] = "attendance-logistic-v1"
    algorithm: Literal["standardized_logistic_regression"] = "standardized_logistic_regression"
    features: tuple[str, ...]
    policy: RiskPolicy
    training_edition_id: UUID
    training_edition_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    available_from: AwareDatetime
    generator_version: Literal["1.0.0"] = "1.0.0"
    threshold: float = Field(gt=0, lt=1)
    medians: tuple[float, ...]
    means: tuple[float, ...]
    scales: tuple[float, ...]
    coefficients: tuple[float, ...]
    intercept: float
    dependency_versions: dict[str, str]
    evaluation_report_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")

    @model_validator(mode="after")
    def dimensions(self):
        if self.features != FEATURES:
            raise ValueError("Unsupported feature schema")
        if any(len(v) != len(FEATURES) for v in
               (self.medians, self.means, self.scales, self.coefficients)):
            raise ValueError("Invalid parameter dimensions")
        if any(scale <= 0 for scale in self.scales):
            raise ValueError("Scales must be positive")
        return self


def read_artifact(path: Path, expected_sha256: str) -> RiskModel:
    if path.stat().st_size > 16384:
        raise ValueError("Oversized model artifact")
    payload = path.read_bytes()
    if hashlib.sha256(payload).hexdigest() != expected_sha256:
        raise ValueError("Model checksum mismatch")
    return RiskModel.model_validate_json(payload)


def load_model():
    # Registry and artifact are deployment-owned; neither path comes from a request.
    registry = json.loads((ARTIFACTS / "registry.json").read_text(encoding="utf-8"))
    checksum = registry["attendance-logistic-v1"]
    return read_artifact(ARTIFACTS / "attendance-logistic-v1.json", checksum), checksum


def probability(model: RiskModel, features: RiskFeatures) -> float:
    values = [getattr(features, name) for name in FEATURES]
    logit = model.intercept
    for value, median, mean, scale, coefficient in zip(
        values, model.medians, model.means, model.scales, model.coefficients, strict=True,
    ):
        value = median if value is None else value
        if not math.isfinite(value):
            raise ValueError("Nonfinite feature")
        logit += (value - mean) / scale * coefficient
    if logit >= 0:
        return 1 / (1 + math.exp(-logit))
    exp = math.exp(logit)
    return exp / (1 + exp)
