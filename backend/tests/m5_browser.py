"""Opt-in real Chrome flow. Run explicitly as described in docs/m5-browser.md."""

import os
import socket
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from threading import Thread
from time import sleep
from uuid import uuid4

import pytest
import uvicorn
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url
from test_integration import login, pg  # noqa: F401

from app.auth import hasher
from app.config import settings
from app.generator import GeneratorConfig, content_hash, generate, validate_dataset
from app.main import app
from app.schema import DOMAIN_TABLES, edition, user


@pytest.fixture
def conflict(pg):  # noqa: F811
    data = generate(GeneratorConfig(weeks=16, students_per_section=2))
    validate_dataset(data)
    tables = data["tables"]
    rooms = {r["id"] for r in tables["room"] if r["kind"] == "classroom"}
    rows = [s for s in tables["class_session"] if s["room_id"] in rooms]
    first = min(s["starts_at"] for s in rows)
    a, b = [s for s in rows if s["starts_at"] == first][:2]
    assert a["room_id"] != b["room_id"]
    b["room_id"] = a["room_id"]
    data["edition"]["logical_content_hash"] = content_hash(tables)
    # The normal loader only accepts conflict-free editions.
    with pg.begin() as conn:
        conn.execute(edition.insert().values(**data["edition"]))
        for table in DOMAIN_TABLES:
            conn.execute(table.insert(), tables[table.name])
        conn.execute(
            edition.update()
            .where(edition.c.id == data["edition"]["id"])
            .values(frozen_at=datetime.now(UTC))
        )
        conn.execute(
            user.insert(),
            [
                dict(
                    id=uuid4(),
                    username=role,
                    role=role,
                    password_hash=hasher.hash("test-only-long-password"),
                )
                for role in ("planner", "viewer")
            ],
        )
    return data["edition"]["id"], a["room_id"], first


def test_m5_browser(conflict, monkeypatch):
    edition_id, room, start = conflict
    client = TestClient(app)
    login(client)
    response = client.post(
        "/api/v1/room-mappings/" + str(edition_id),
        headers={"Origin": "http://testserver", "X-CSRF-Token": client.cookies["twin_csrf"]},
        json=dict(
            expected_version=0,
            bindings=[dict(space_id="it-ece-l1-room-1", room_id=str(room))],
            review_note="Disposable M5 fixture only. No physical campus assertion.",
        ),
    )
    client.close()
    assert response.status_code == 200, response.text
    monkeypatch.setenv("APP_ORIGIN", "http://127.0.0.1:5187")
    settings.cache_clear()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        target = f"http://127.0.0.1:{sock.getsockname()[1]}"
        server = uvicorn.Server(uvicorn.Config(app, proxy_headers=False, log_level="warning"))
        worker = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        worker.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                sleep(0.05)
            assert server.started
            subprocess.run(
                ["node", "m5-browser.mjs", target, str(room), start.isoformat()],
                cwd=Path(__file__).resolve().parents[2] / "frontend",
                check=True,
                timeout=100,
            )
        finally:
            server.should_exit = True
            worker.join(timeout=10)


if __name__ == "__main__":
    os.environ["TEST_DATABASE_URL"] = (
        make_url(settings().database_url)
        .set(database="college_twin_test")
        .render_as_string(hide_password=False)
    )
    raise SystemExit(pytest.main([__file__, "-qs", "-p", "no:cacheprovider"]))
