from fastapi.testclient import TestClient
import app.main as main_module

PAYLOAD = {
    "topic": "Motorola Edge 60 Pro review",
    "post_format": "reel",
    "angle": "value_led",
    "verified_facts": ["Motorola Edge 60 Pro"],
}


def _client(monkeypatch):
    monkeypatch.setattr(main_module, "build_gemini_provider", lambda: None)
    monkeypatch.setattr(main_module, "build_groq_provider", lambda: None)
    return TestClient(main_module.app)


def test_render_without_key_returns_503(monkeypatch):
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.delenv("ENGINE_API_KEY", raising=False)
    response = _client(monkeypatch).post("/generate", json=PAYLOAD)
    assert response.status_code == 503


def test_missing_header_returns_401(monkeypatch):
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.setenv("ENGINE_API_KEY", "test-key")
    response = _client(monkeypatch).post("/generate", json=PAYLOAD)
    assert response.status_code == 401


def test_wrong_header_returns_401(monkeypatch):
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.setenv("ENGINE_API_KEY", "test-key")
    response = _client(monkeypatch).post(
        "/generate", json=PAYLOAD, headers={"X-API-Key": "wrong"}
    )
    assert response.status_code == 401