import json
from fastapi.testclient import TestClient

import app.main as main_module


def test_generate_fail_closed_returns_422_with_unverified_tokens(monkeypatch):
    payload_with_ungrounded_wattage = json.dumps(
        {
            "hooks": ["60W charging test", "Hook 2", "Hook 3"],
            "visual_hook": "Phone on desk",
            "caption": "Claims 60W fast charging without any supporting fact.",
            "cta": "Save this post",
            "pinned_comment": "What do you think?",
            "hashtags": ["#tech", "#review", "#reels", "#android", "#india"],
        }
    )

    async def fake_gemini(_prompt: str) -> str:
        return payload_with_ungrounded_wattage

    monkeypatch.setattr(main_module, "build_gemini_provider", lambda: fake_gemini)
    monkeypatch.setattr(main_module, "build_groq_provider", lambda: None)
    monkeypatch.delenv("ENGINE_API_KEY", raising=False)
    monkeypatch.delenv("RENDER", raising=False)

    client = TestClient(main_module.app)
    response = client.post(
        "/generate?fail_closed=true",
        json={
            "topic": "Motorola Edge 60 Pro review",
            "post_format": "reel",
            "angle": "value_led",
            "verified_facts": ["Motorola Edge 60 Pro"],
        },
    )

    assert response.status_code == 422
    detail = response.json()["detail"]
    assert "60:w" in detail["unverified_tokens"]
