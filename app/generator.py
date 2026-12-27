import asyncio
from collections.abc import Awaitable, Callable

from app.facts_guard import check_grounded_numbers
from app.schemas import CaptionDraft, CaptionRequest, CaptionResponse

ProviderFn = Callable[[str], Awaitable[str]]


class GenerationError(RuntimeError):
    """Raised when both primary and fallback providers fail validation."""


class GroundingError(GenerationError):
    """Raised when fail_closed=True and ungrounded tokens remain after retry."""

    def __init__(self, message: str, unverified_tokens: list[str]) -> None:
        super().__init__(message)
        self.unverified_tokens = unverified_tokens


async def _run_with_retries(
    provider_name: str,
    call_fn: ProviderFn,
    request: CaptionRequest,
    base_prompt: str,
    max_retries: int = 2,
    fail_closed: bool = False,
) -> CaptionResponse:
    last_err: Exception | None = None
    prompt = base_prompt
    grounding_retried = False

    for attempt in range(max_retries + 1):
        try:
            raw_json = await call_fn(prompt)
            draft = CaptionDraft.model_validate_json(raw_json)
        except Exception as exc:
            last_err = exc
            if attempt < max_retries:
                await asyncio.sleep(0.05 * (attempt + 1))
            continue

        texts_to_check = [
            *draft.hooks,
            draft.visual_hook,
            draft.caption,
            draft.cta,
            draft.pinned_comment,
        ]
        grounded_ok, missing = check_grounded_numbers(request.verified_facts, texts_to_check)

        if not grounded_ok and not grounding_retried:
            grounding_retried = True
            prompt = (
                f"{base_prompt}\n"
                f"GROUNDING FIX: Remove or replace these unverified tokens: {', '.join(missing)}."
            )
            continue

        if not grounded_ok and fail_closed:
            raise GroundingError(
                f"{provider_name} failed grounding check: {missing}",
                unverified_tokens=missing,
            )

        return CaptionResponse(
            **draft.model_dump(),
            provider_used=provider_name,  # type: ignore[arg-type]
            grounded_check_passed=grounded_ok,
        )

    raise GenerationError(f"{provider_name} failed after {max_retries + 1} attempts: {last_err}")


async def generate_caption_pack(
    request: CaptionRequest,
    primary_fn: ProviderFn,
    fallback_fn: ProviderFn | None = None,
    max_retries: int = 2,
    fail_closed: bool = False,
) -> CaptionResponse:
    prompt = (
        f"Topic: {request.topic}\n"
        f"Format: {request.post_format}\n"
        f"Angle: {request.angle}\n"
        f"Verified facts: {request.verified_facts}\n"
        f"Post summary (what is actually shown): {request.post_summary or 'Not provided'}"
    )

    try:
        return await _run_with_retries(
            "gemini", primary_fn, request, prompt, max_retries=max_retries, fail_closed=fail_closed
        )
    except GenerationError:
        if fallback_fn is None:
            raise
        return await _run_with_retries(
            "groq", fallback_fn, request, prompt, max_retries=max_retries, fail_closed=fail_closed
        )