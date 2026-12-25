import json
from fastapi import File, Form, UploadFile
from app.facts_guard import check_grounded_numbers
from app.providers import build_gemini_vision_provider
from app.schemas import CaptionDraft

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException

from app.generator import GenerationError, generate_caption_pack
from app.providers import build_gemini_provider, build_groq_provider
from app.schemas import CaptionRequest, CaptionResponse

load_dotenv()
app = FastAPI(title="TechOrbit Caption & Hook Generator")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/generate", response_model=CaptionResponse)
async def generate(request: CaptionRequest) -> CaptionResponse:
    primary = build_gemini_provider()
    fallback = build_groq_provider()

    if primary is None and fallback is None:
        raise HTTPException(status_code=500, detail="Set GEMINI_API_KEY or GROQ_API_KEY in .env")

    primary_fn = primary or fallback
    fallback_fn = fallback if primary is not None else None

    try:
        return await generate_caption_pack(request, primary_fn, fallback_fn)
    except GenerationError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

@app.post("/generate-with-image", response_model=CaptionResponse)
async def generate_with_image(
    topic: str = Form(...),
    verified_facts: str = Form(..., description='JSON list, e.g. ["Motorola Edge 70", "200 MP"]'),
    post_format: str = Form("reel"),
    angle: str = Form("value_led"),
    image: UploadFile = File(...),
) -> CaptionResponse:
    vision_fn = build_gemini_vision_provider()
    if vision_fn is None:
        raise HTTPException(status_code=500, detail="Set GEMINI_API_KEY in .env for vision support")

    try:
        facts_list = json.loads(verified_facts)
        if not isinstance(facts_list, list):
            raise ValueError("verified_facts must be a JSON array")
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Invalid verified_facts JSON: {exc}") from exc

    image_bytes = await image.read()
    mime_type = image.content_type or "image/jpeg"
    prompt = (
        f"Topic: {topic}\n"
        f"Format: {post_format}\n"
        f"Angle: {angle}\n"
        f"Verified facts: {facts_list}\n"
        "Look closely at the attached image and write hooks, visual_hook, and caption "
        "that match what is actually shown. Do not invent specs not in verified_facts."
    )

    try:
        raw_json = await vision_fn(prompt, image_bytes, mime_type)
        draft = CaptionDraft.model_validate_json(raw_json)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Gemini vision failed: {exc}") from exc

    texts_to_check = [*draft.hooks, draft.visual_hook, draft.caption, draft.cta, draft.pinned_comment]
    grounded_ok, _ = check_grounded_numbers(facts_list, texts_to_check)
    return CaptionResponse(
        **draft.model_dump(),
        provider_used="gemini",
        grounded_check_passed=grounded_ok,
    )
