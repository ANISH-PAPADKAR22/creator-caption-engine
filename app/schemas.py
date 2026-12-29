from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CaptionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    topic: str = Field(..., min_length=3, max_length=160)
    post_format: Literal["reel", "carousel", "single_post"] = "reel"
    angle: Literal["curiosity", "contrarian", "value_led"] = "value_led"
    verified_facts: list[str] = Field(..., min_length=1, max_length=20)
    post_summary: str | None = Field(default=None, max_length=400)


class CaptionDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hooks: list[str] = Field(..., min_length=3, max_length=3)
    visual_hook: str = Field(..., min_length=3, max_length=120)
    caption: str = Field(..., min_length=20, max_length=2200)
    cta: str = Field(..., min_length=5, max_length=200)
    pinned_comment: str = Field(..., min_length=5, max_length=240)
    hashtags: list[str] = Field(..., min_length=5, max_length=8)

    @field_validator("visual_hook", "caption", "cta", "pinned_comment")
    @classmethod
    def reject_mojibake(cls, v: str) -> str:
        if "â" in v or "\ufffd" in v:
            raise ValueError("Encoding corruption detected in text")
        return v

    @field_validator("hashtags")
    @classmethod
    def normalize_hashtags(cls, tags: list[str]) -> list[str]:
        cleaned: list[str] = []
        for t in tags:
            s = t.strip().lstrip("#").strip()
            if s:
                cleaned.append(f"#{s}")
        return cleaned


class CaptionResponse(CaptionDraft):
    provider_used: Literal["gemini", "groq"]
    grounded_check_passed: bool
    review_flags: list[dict[str, str]] = Field(default_factory=list)