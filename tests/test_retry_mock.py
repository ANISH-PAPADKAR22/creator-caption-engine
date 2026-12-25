import asyncio
import json

from app.generator import generate_caption_pack
from app.schemas import CaptionRequest


async def main() -> None:
    req = CaptionRequest(
    topic="Edge 70 camera test",
    verified_facts=["Edge 70", "200 MP main sensor", "Rs 29999", "3"],
    )


    attempts = {"primary": 0, "fallback": 0}
    valid_payload = json.dumps(
        {
            "hooks": [
                "Edge 70 at Rs 29999: worth it?",
                "200 MP sounds wild until you check low light.",
                "3 things nobody checks before buying Edge 70.",
            ],
            "visual_hook": "200 MP vs night street",
            "caption": "Tested the Edge 70 camera with verified specs: 200 MP main sensor at Rs 29999.",
            "cta": "Save this before upgrading.",
            "pinned_comment": "Which spec matters most to you?",
            "hashtags": ["#techorbit", "#motorola", "#smartphone", "#camera", "#india"],
            "provider_used": "gemini",
            "grounded_check_passed": False,
        }
    )

    async def flaky_primary(_prompt: str) -> str:
        attempts["primary"] += 1
        if attempts["primary"] <= 2:
            return "{not valid json"
        return valid_payload

    async def fallback_groq(_prompt: str) -> str:
        attempts["fallback"] += 1
        return valid_payload

    # Case 1: Primary recovers on 3rd attempt
    res1 = await generate_caption_pack(req, flaky_primary, fallback_groq, max_retries=2)
    assert res1.provider_used == "gemini"
    assert res1.grounded_check_passed is True
    assert attempts["primary"] == 3 and attempts["fallback"] == 0

    # Case 2: Primary exhausts retries -> falls back to Groq
    async def dead_primary(_prompt: str) -> str:
        raise RuntimeError("429 quota exceeded")

    res2 = await generate_caption_pack(req, dead_primary, fallback_groq, max_retries=1)
    assert res2.provider_used == "groq"
    assert attempts["fallback"] == 1
    print("PASS:", res1.provider_used, res1.grounded_check_passed, "-> fallback:", res2.provider_used)


if __name__ == "__main__":
    asyncio.run(main())
