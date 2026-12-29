import asyncio
from collections.abc import Awaitable, Callable

from app.copy_lint import lint_copy
from app.facts_guard import check_grounded_numbers
from app.schemas import CaptionDraft, CaptionRequest, CaptionResponse

ProviderFn = Callable[[str], Awaitable[str]]


class GenerationError(RuntimeError):
    """Raised when both primary and fallback providers fail validation."""


class GroundingError(RuntimeError):
    """Raised when fail_closed=True and unverified tokens are detected."""

    def __init__(self, message: str, unverified_tokens: list[str] | None = None) -> None:
        super().__init__(message)
        self.unverified_tokens = unverified_tokens or []


async def _run_with_retries(
    provider_name: str,
    call_fn: ProviderFn,
    request: CaptionRequest,
    prompt: str,
    max_retries: int = 2,
    fail_closed: bool = False,
) -> CaptionResponse:
    last_err: Exception | None = None
    active_prompt = prompt

    for attempt in range(max_retries + 1):
        try:
            raw_json = await call_fn(active_prompt)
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
        grounded_ok, unverified = check_grounded_numbers(request.verified_facts, texts_to_check)

        if not grounded_ok and fail_closed:
            last_err = GroundingError(
                f"Ungrounded tokens detected: {', '.join(unverified)}",
                unverified_tokens=unverified,
            )
            if attempt < max_retries:
                active_prompt = (
                    f"{prompt}\n\nRemove or fix these ungrounded tokens: {', '.join(unverified)}"
                )
                await asyncio.sleep(0.05 * (attempt + 1))
                continue
            raise last_err

        draft_data = draft.model_dump()
        return CaptionResponse(
            **draft_data,
            provider_used=provider_name,  # type: ignore[arg-type]
            grounded_check_passed=grounded_ok,
            review_flags=lint_copy(draft_data),
        )

    if isinstance(last_err, GroundingError):
        raise last_err
    raise GenerationError(f"{provider_name} failed after {max_retries + 1} attempts: {last_err}")


async def generate_caption_pack(
    request: CaptionRequest,
    primary_fn: ProviderFn,
    fallback_fn: ProviderFn | None = None,
    max_retries: int = 2,
    fail_closed: bool = False,
) -> CaptionResponse:
    summary_line = f"Post summary: {request.post_summary}\n" if request.post_summary else ""
    prompt = (
        f"Topic: {request.topic}\n"
        f"Format: {request.post_format}\n"
        f"Angle: {request.angle}\n"
        f"{summary_line}"
        f"Verified facts: {request.verified_facts}"
    )

    try:
        return await _run_with_retries(
            "gemini",
            primary_fn,
            request,
            prompt,
            max_retries=max_retries,
            fail_closed=fail_closed,
        )
    except GroundingError:
        raise
    except GenerationError:
        if fallback_fn is None:
            raise
        return await _run_with_retries(
            "groq",
            fallback_fn,
            request,
            prompt,
            max_retries=max_retries,
            fail_closed=fail_closed,
        )