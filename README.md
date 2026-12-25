# TechOrbit Caption & Hook Generator

A FastAPI + Pydantic v2 backend that generates structured Instagram Reels/post caption packs for **TechOrbit (`@_techorbit_x`)**, with **Gemini** as primary (including multimodal image input) and **Groq** as text fallback.

Built to solve a common LLM problem: schema validation alone doesn't stop models from inventing specs, corrupting Unicode, or filling server-owned metadata.

## What It Does
- **Text generation (`POST /generate`):** Takes `topic`, `post_format`, `angle`, `verified_facts`, and optional `post_summary`, and returns 3 hooks, a visual hook, caption, CTA, pinned comment, and 5–8 hashtags.
- **Vision generation (`POST /generate-with-image`):** Accepts an uploaded image (`UploadFile`) alongside `verified_facts` so Gemini inspects the actual product photo before writing copy.
- **Provider routing & retries:** Separates `CaptionDraft` (LLM output schema) from `CaptionResponse` (server-owned `provider_used` and `grounded_check_passed` fields), retries failed validations, and falls back from Gemini to Groq on text requests.
- **Deterministic grounding guard (`app/facts_guard.py`):** Extracts numeric tokens from generated text and verifies them against `verified_facts`.
- **Text hygiene (`app/schemas.py`):** Normalizes hashtags (`#`) and rejects common UTF-8 mojibake (`â`, `\ufffd`).

## Tech Stack
- **API:** FastAPI, Uvicorn, `python-multipart`
- **Validation:** Pydantic v2
- **Providers:** `google-genai` (Gemini primary + vision), `groq` (`AsyncGroq` text fallback)
- **Config:** `python-dotenv`

## Project Structure
```text
Techorbit-generator/
├── app/
│   ├── main.py          # FastAPI routes (/health, /generate, /generate-with-image)
│   ├── schemas.py       # CaptionRequest, CaptionDraft, CaptionResponse + validators
│   ├── providers.py     # Gemini text/vision & Groq providers
│   ├── generator.py     # Retry + fallback orchestration
│   └── facts_guard.py   # Numeric grounding check
├── .env                 # API keys & model IDs (gitignored)
└── facts.json           # Example JSON array for curl.exe vision testing
Setup (Local / Windows PowerShell)
Create and activate a virtual environment:
python -m venv .venv
.\.venv\Scripts\Activate.ps1
Install dependencies:
python -m pip install fastapi uvicorn pydantic python-dotenv google-genai groq python-multipart
Create .env in the project root:
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-20b
Start the server:
uvicorn app.main:app --reload
Open http://127.0.0.1:8000/docs for interactive Swagger docs.
Usage
Health Check
Invoke-RestMethod -Uri "[http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)"
Text Generation (POST /generate)
$body = @'
{
  "topic": "Motorola Edge 70 camera review",
  "post_format": "reel",
  "angle": "value_led",
  "verified_facts": [
    "Motorola Edge 70",
    "200 MP main sensor",
    "Pro mode moon photography"
  ],
  "post_summary": "Clip 1 shows 200 MP daylight shot, Clip 2 shows Pro mode moon crop."
}
'@

Invoke-RestMethod -Uri "[http://127.0.0.1:8000/generate](http://127.0.0.1:8000/generate)" -Method Post -ContentType "application/json" -Body $body
Vision Generation (POST /generate-with-image)

On Windows PowerShell, put the facts array in facts.json to avoid quote-stripping issues with curl.exe:

'["Motorola Edge 60 Pro","200 MP main sensor"]' | Set-Content -Path "facts.json" -NoNewline

curl.exe -X POST "[http://127.0.0.1:8000/generate-with-image](http://127.0.0.1:8000/generate-with-image)" `
  -F "topic=Motorola Edge 60 Pro camera review" `
  -F "verified_facts=<facts.json" `
  -F "post_format=reel" `
  -F "angle=value_led" `
  -F 'image=@"D:\Content\Motorola\Motorola Edge 60 Pro.jpeg";type=image/jpeg'
Real Bugs Caught During Testing
Server-owned fields in LLM schema: Initially letting the model populate provider_used caused retries to fail when Groq output "Motorola". Splitting CaptionDraft from CaptionResponse fixed it.
Gemini additional_properties rejection: Pydantic's extra="forbid" emits additionalProperties: false, which caused a 400 INVALID_ARGUMENT when passed via response_schema. Switching to response_json_schema=CaptionDraft.model_json_schema() resolved it.
Real hallucination caught by facts_guard.py: In a vision test with only ["Motorola Edge 60 Pro", "200 MP main sensor"], Gemini described the phone's color and camera module from the image, but also invented a "6.7 inch AMOLED display". The numeric guard flagged "grounded_check_passed": false.
Known Limitations
Numeric-only grounding: facts_guard.py only checks numbers against verified_facts; unverified non-numeric claims (like "LED-lit selfies" or color names) still require a quick human review.
No vision fallback: POST /generate-with-image currently uses Gemini only (no Groq fallback for image inputs).
No automated CI / deployment yet: Tested locally with Uvicorn, PowerShell, and curl.exe.
Before pushing to GitHub, run `git status` and double-check that `.env` is in `.g