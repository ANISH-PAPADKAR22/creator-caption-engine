import os
from google import genai
from google.genai import types
from groq import AsyncGroq

from app.schemas import CaptionDraft


def build_gemini_provider(model: str | None = None):
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return None
    model_name = model or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    client = genai.Client(api_key=api_key)

    async def _call(prompt: str) -> str:
        response = await client.aio.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_json_schema=CaptionDraft.model_json_schema(),
                temperature=0.4,
            ),
        )
        if not response.text:
            raise RuntimeError("Empty Gemini response")
        return response.text

    return _call


def build_groq_provider(model: str | None = None):
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        return None
    model_name = model or os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
    client = AsyncGroq(api_key=api_key)

    async def _call(prompt: str) -> str:
        completion = await client.chat.completions.create(
            model=model_name,
            temperature=0.4,
            response_format={"type": "json_object"},
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Return ONLY valid JSON with exact keys: "
                        "hooks (3 strings), visual_hook (string), caption (string), "
                        "cta (string), pinned_comment (string), hashtags (5-8 strings). "
                        "Use plain ASCII apostrophes ('). Do not invent specs or features "
                        "not in verified_facts. Use Instagram-appropriate CTAs (no 'swipe up')."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
        )
        content = completion.choices[0].message.content
        if not content:
            raise RuntimeError("Empty Groq response")
        return content

    return _call

def build_gemini_vision_provider(model: str | None = None):
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return None
    model_name = model or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    client = genai.Client(api_key=api_key)

    async def _call(prompt: str, image_bytes: bytes, mime_type: str) -> str:
        response = await client.aio.models.generate_content(
            model=model_name,
            contents=[
                types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
                prompt,
            ],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_json_schema=CaptionDraft.model_json_schema(),
                temperature=0.4,
            ),
        )
        if not response.text:
            raise RuntimeError("Empty Gemini vision response")
        return response.text

    return _call
