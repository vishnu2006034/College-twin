"""Export reviewed D3 parameters into bounded JSON; never deserialize executable models."""

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


def main():
    from app.risk_model import ARTIFACTS, RiskModel

    report_bytes = (ROOT / "docs/m4-evaluation.json").read_bytes()
    report = json.loads(report_bytes)
    artifact = RiskModel(
        features=report["features"], policy=report["policy"],
        training_edition_id=report["edition_id"], training_edition_hash=report["edition_hash"],
        available_from=report["plan"]["test_start"], threshold=report["logistic_threshold"],
        medians=report["training_imputation_medians"], means=report["training_scaler_means"],
        scales=report["training_scaler_scales"], coefficients=report["logistic_coefficients"],
        intercept=report["logistic_intercept"], dependency_versions=report["versions"],
        evaluation_report_sha256=hashlib.sha256(report_bytes).hexdigest(),
    )
    payload = (artifact.model_dump_json(indent=2) + "\n").encode()
    ARTIFACTS.mkdir(exist_ok=True)
    target = ARTIFACTS / "attendance-logistic-v1.json"
    if target.exists() and target.read_bytes() != payload:
        raise ValueError("Existing model version differs; publish a new version instead")
    target.write_bytes(payload)
    checksum = hashlib.sha256(payload).hexdigest()
    (ARTIFACTS / "registry.json").write_text(
        json.dumps({artifact.model_version: checksum}, indent=2) + "\n", encoding="utf-8",
    )
    print(f"Exported {artifact.model_version}: {checksum}")


if __name__ == "__main__":
    main()
