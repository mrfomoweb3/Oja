from fastapi.testclient import TestClient

from oja.main import app


def test_health() -> None:
    assert TestClient(app).get("/health").json() == {"status": "ok"}


def test_ready_reports_db_down(monkeypatch: object) -> None:
    import oja.main as m

    class Down:
        async def __aenter__(self) -> None:
            raise OSError("db down")

        async def __aexit__(self, *a: object) -> None:
            return None

    monkeypatch.setattr(m, "session_scope", lambda: Down())  # type: ignore[attr-defined]
    r = TestClient(m.create_app()).get("/health/ready")
    assert r.status_code == 503 and r.json() == {"status": "db_unavailable"}
