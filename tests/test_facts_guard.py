import asyncio
import json
import pytest

from app.facts_guard import check_grounded_numbers, extract_fact_tokens
from app.generator import GroundingError, generate_caption_pack
from app.schemas import CaptionRequest


def test_model_number_does_not_authorize_wattage():
    ok, missing = check_grounded_numbers(
        ["Motorola Edge 60 Pro", "200 MP main sensor"],
        ["60W charging and 200 MP camera."],
    )
    assert not ok
    assert "60:w" in missing


def test_decimal_normalization():
    ok, missing = check_grounded_numbers(["6.70 inch"], ["6.7 inch display"])
    assert ok
    assert missing == []


def test_empty_facts_rejects_numbers():
    ok, missing = check_grounded_numbers([], ["Costs 29999"])
    assert not ok
    assert missing == ["29999"]


def test_extract_fact_tokens_normalizes_units_and_commas():
    tokens = extract_fact_tokens(["Rs 29,999", "5,000 mAh", "120Hz"])
    assert "29999" in tokens
    assert "5000:mah" in tokens
    assert "120:hz" in tokens


def test_retry_fixes_ungrounded_token_then_passes():
    req = CaptionRequest(
        topic="Motorola Edge 60 Pro",
        verified_facts=["Motorola Edge 60 Pro", "200 MP main sensor"],
    )

    bad_payload = json.dumps(
        {
            "hooks": ["60W charging on Edge 60 Pro?", "200 MP main sensor tested", "Worth upgrading in 2026?"],
            "visual_hook": "Camera bump closeup",
            "caption": "200 MP main sensor with 60W charging claim.",
            "cta": "Save this post",
            "pinned_comment": "Thoughts?",
            "hashtags": ["#tech", "#motorola", "#camera", "#reels", "#india"],
        }
    )
    fixed_payload = json.dumps(
        {
            "hooks": ["Edge 60 Pro camera check", "200 MP main sensor tested", "Worth upgrading?"],
            "visual_hook": "Camera bump closeup",
            "caption": "200 MP main sensor tested on Motorola Edge 60 Pro.",
            "cta": "Save this post",
            "pinned_comment": "Thoughts?",
            "hashtags": ["#tech", "#motorola", "#camera", "#reels", "#india"],
        }
    )

    calls = {"n": 0}

    async def primary(_prompt: str) -> str:
        calls["n"] += 1
        return bad_payload if calls["n"] == 1 else fixed_payload

    res = asyncio.run(generate_caption_pack(req, primary, max_retries=2, fail_closed=True))
    assert calls["n"] == 2
    assert res.grounded_check_passed is True
    assert res.provider_used == "gemini"


def test_fail_closed_raises_grounding_error():
    req = CaptionRequest(topic="Edge 60 Pro", verified_facts=["Edge 60 Pro"])
    always_bad = json.dumps(
        {
            "hooks": ["60W fast", "Hook 2", "Hook 3"],
            "visual_hook": "Shot",
            "caption": "Still mentions 60W fast charging.",
            "cta": "Save now",
            "pinned_comment": "Comment below",
            "hashtags": ["#a", "#b", "#c", "#d", "#e"],
        }
    )

    async def primary(_prompt: str) -> str:
        return always_bad

    with pytest.raises(GroundingError) as exc_info:
        asyncio.run(generate_caption_pack(req, primary, max_retries=1, fail_closed=True))

    assert "60:w" in exc_info.value.unverified_tokens


def test_glued_and_alias_units_flagged_when_only_bare_number_verified():
    ok, missing = check_grounded_numbers(
        ["Motorola Edge 60 Pro"],
        ["60 watts fast charging, 60Watt peak, 5G ready, 1080p video."],
    )
    assert not ok
    assert "60:w" in missing
    assert "5:g" in missing
    assert "1080:p" in missing


def test_grounding_error_does_not_trigger_groq_fallback():
    req = CaptionRequest(topic="Edge 60 Pro", verified_facts=["Edge 60 Pro"])
    bad = json.dumps(
        {
            "hooks": ["60W charging", "Hook 2", "Hook 3"],
            "visual_hook": "Shot",
            "caption": "Claims 60W charging without verification.",
            "cta": "Save now",
            "pinned_comment": "Comment",
            "hashtags": ["#a", "#b", "#c", "#d", "#e"],
        }
    )
    groq_called = False

    async def bad_primary(_prompt: str) -> str:
        return bad

    async def fallback(_prompt: str) -> str:
        nonlocal groq_called
        groq_called = True
        return bad

    with pytest.raises(GroundingError):
        asyncio.run(
            generate_caption_pack(
                req, bad_primary, fallback_fn=fallback, max_retries=1, fail_closed=True
            )
        )

    assert groq_called is False


def test_spelled_out_magnitude_words_flagged_when_ungrounded():
    ok, missing = check_grounded_numbers(
        ["Motorola Edge 60 Pro", "200 MP main sensor"],
        ["Costs over a thousand dollars with 200 MP camera."],
    )
    assert not ok
    assert "word:1000" in missing

def test_in_as_preposition_is_not_a_unit():
    tokens = extract_fact_tokens(["1 in 3 people", "3 in your pocket"])
    assert not any(t.endswith(":in") for t in tokens)