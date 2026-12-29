from io import BytesIO
from fastapi import FastAPI
from fastapi.responses import RedirectResponse

app = FastAPI(title="Creator Caption Engine")


@app.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    return RedirectResponse(url="/ui")
from app.copy_lint import lint_copy
import json
import os
from pathlib import Path
import secrets
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import Image, UnidentifiedImageError

from app.facts_guard import check_grounded_numbers
from app.generator import GenerationError, GroundingError, generate_caption_pack
from app.providers import (
    build_gemini_provider,
    build_gemini_vision_provider,
    build_groq_provider,
)
from app.schemas import CaptionDraft, CaptionRequest, CaptionResponse

load_dotenv()

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
UI_PATH = Path(__file__).with_name("ui.html")

app = FastAPI(title="Creator Caption Engine")


def _verify_api_key(x_api_key: str | None) -> None:
    expected = os.getenv("ENGINE_API_KEY")
    if os.getenv("RENDER") and not expected:
        raise HTTPException(
            status_code=503,
            detail="Server misconfigured: ENGINE_API_KEY not set",
        )
    if not expected:
        return  # local dev only
    if not x_api_key or not secrets.compare_digest(x_api_key, expected):
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key")


def _validate_image_bytes(data: bytes) -> str:
    if not data:
        raise HTTPException(status_code=422, detail="Uploaded image is empty")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"Image exceeds {MAX_UPLOAD_BYTES // (1024 * 1024)} MB limit",
        )
    try:
        with Image.open(BytesIO(data)) as img:
            img.verify()
            fmt = (img.format or "JPEG").lower()
    except (UnidentifiedImageError, OSError) as exc:
        raise HTTPException(status_code=422, detail=f"Invalid image file: {exc}") from exc

    mime_map = {
        "jpeg": "image/jpeg",
        "jpg": "image/jpeg",
        "png": "image/png",
        "webp": "image/webp",
    }
    mime = mime_map.get(fmt)
    if not mime:
        raise HTTPException(status_code=415, detail=f"Unsupported image format: {fmt}")
    return mime


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/ui", include_in_schema=False)
async def ui() -> FileResponse:
    return FileResponse(UI_PATH, media_type="text/html")


@app.post("/generate", response_model=CaptionResponse)
async def generate(
    request: CaptionRequest,
    fail_closed: bool = False,
    x_api_key: str | None = Header(default=None),
) -> CaptionResponse:
    _verify_api_key(x_api_key)

    primary_fn = build_gemini_provider()
    fallback_fn = build_groq_provider()
    if primary_fn is None and fallback_fn is None:
        raise HTTPException(status_code=500, detail="Set GEMINI_API_KEY or GROQ_API_KEY in .env")

    try:
        if primary_fn is not None:
            return await generate_caption_pack(
                request,
                primary_fn=primary_fn,
                fallback_fn=fallback_fn,
                fail_closed=fail_closed,
            )
        return await generate_caption_pack(
            request,
            primary_fn=fallback_fn,  # type: ignore[arg-type]
            fallback_fn=None,
            fail_closed=fail_closed,
        )
    except GroundingError as exc:
        raise HTTPException(
            status_code=422,
            detail={
                "message": str(exc),
                "unverified_tokens": exc.unverified_tokens,
            },
        ) from exc
    except GenerationError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/generate-with-image", response_model=CaptionResponse)
async def generate_with_image(
    topic: str = Form(..., min_length=3, max_length=160),
    verified_facts: str = Form(..., description='JSON list, e.g. ["Motorola Edge 60 Pro", "200 MP"]'),
    post_format: Literal["reel", "carousel", "single_post"] = Form("reel"),
    angle: Literal["curiosity", "contrarian", "value_led"] = Form("value_led"),
    fail_closed: bool = Form(False),
    image: UploadFile = File(...),
    x_api_key: str | None = Header(default=None),
) -> CaptionResponse:
    _verify_api_key(x_api_key)

    vision_fn = build_gemini_vision_provider()
    if vision_fn is None:
        raise HTTPException(status_code=500, detail="Set GEMINI_API_KEY in .env for vision support")

    try:
        facts_list = json.loads(verified_facts)
        if not isinstance(facts_list, list) or not all(isinstance(x, str) and x.strip() for x in facts_list):
            raise ValueError("verified_facts must be a non-empty JSON array of strings")
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Invalid verified_facts JSON: {exc}") from exc

    image_bytes = await image.read(MAX_UPLOAD_BYTES + 1)
    mime_type = _validate_image_bytes(image_bytes)

    prompt = (
        f"Topic: {topic}\n"
        f"Format: {post_format}\n"
        f"Angle: {angle}\n"
        f"Verified facts: {facts_list}\n"
        "Inspect the attached image and write hooks, visual_hook, and caption matching what is shown. "
        "Do not invent specs or numbers outside verified_facts."
    )

    try:
        raw_json = await vision_fn(prompt, image_bytes, mime_type)
        draft = CaptionDraft.model_validate_json(raw_json)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Gemini vision failed: {exc}") from exc

    texts_to_check = [
        *draft.hooks,
        draft.visual_hook,
        draft.caption,
        draft.cta,
        draft.pinned_comment,
    ]
    grounded_ok, missing = check_grounded_numbers(facts_list, texts_to_check)
    if not grounded_ok and fail_closed:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Vision output failed grounding check",
                "unverified_tokens": missing,
            },
        )

    return CaptionResponse(
            **draft.model_dump(),
            provider_used=provider_name,  # type: ignore[arg-type]
            grounded_check_passed=grounded_ok,
            review_flags=lint_copy(draft.model_dump()),
        )
