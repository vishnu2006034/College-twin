"""Opt-in authenticated prediction timing using a disposable PostgreSQL schema."""

import json
import os
import statistics
from pathlib import Path
from time import perf_counter

import pytest
from sqlalchemy.engine import make_url
from test_integration import client, login, pg  # noqa: F401

from app.config import settings
from app.generator import GeneratorConfig, generate


@pytest.fixture
def small():
    # Override the integration client's one-week fixture with the full edition.
    return generate(GeneratorConfig())


def test_prediction_timing(client, small):  # noqa: F811
    assert login(client, "viewer").status_code == 200

    def get(path, **params):
        response = client.get("/api/v1/risk/" + path, params=params)
        assert response.status_code == 200, response.text
        return response.json()

    edition = small["edition"]
    model = get("model")
    source = {"edition_id": str(edition["id"])}
    students = get("students", **source)
    assert students["total"] == 240
    results = {}
    for kind, expected in [("classroom", "eligible"), ("lab", "insufficient_data")]:
        samples = []
        for student in students["items"][:21]:
            selection = dict(**source, student_id=student["id"])
            courses = get("offerings", **selection)["items"]
            course = next(c for c in courses if c["required_room_kind"] == kind)
            query = dict(**selection, offering_id=course["id"], cutoff=model["available_from"])
            start = perf_counter()
            result = get("prediction", **query)
            samples.append((perf_counter() - start) * 1000)
            assert result["status"] == expected
            assert result["edition_hash"] == edition["logical_content_hash"]
            assert result["artifact_sha256"] == model["artifact_sha256"]
            assert all(result[k] == query[k] for k in ("student_id", "offering_id", "edition_id"))
            assert (result["risk_probability"] is None) == (kind == "lab")
        warm = samples[1:]
        results[expected] = {
            "first_ms": round(samples[0], 2),
            "warm_ms": [round(x, 2) for x in warm],
            "median_ms": round(statistics.median(warm), 2),
            "p95_ms": round(sorted(warm)[18], 2),
        }
    report = {
        **source,
        "edition_hash": edition["logical_content_hash"],
        "model_sha256": model["artifact_sha256"],
        "cutoff": model["available_from"],
        "results": results,
    }
    output = Path(__file__).resolve().parents[2] / "docs/m5-prediction-timing.json"
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    os.environ["TEST_DATABASE_URL"] = (
        make_url(settings().database_url)
        .set(database="college_twin_test")
        .render_as_string(hide_password=False)
    )
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
