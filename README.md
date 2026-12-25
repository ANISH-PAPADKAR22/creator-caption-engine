# Creator Caption Engine

A FastAPI + Pydantic v2 backend that generates structured Instagram Reels and post caption packs across creator channels (starting with **TechOrbit**), with **Gemini** as primary (text + multimodal image input) and **Groq** as text fallback.

Built to solve a common LLM problem: schema validation alone does not stop models from inventing specs, corrupting Unicode, or filling server-owned metadata.

## What It Does
- **Text generation (`POST /generate`):** Takes `topic`, `post_format`, `angle`, `verified_facts`, and optional `post_summary`, and returns 3 hooks, a visual hook, caption, CTA, pinned comment, and 5–8 hashtags.
- **Vision generation (`POST /generate-with-image`):** Accepts an uploaded image (`UploadFile`) alongside `verified_facts` so Gemini inspects the actual photo before writing copy.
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
creator-caption-engine/
├── app/
│   ├── main.py          # FastAPI routes (/health, /generate, /generate-with-image)
│   ├── schemas.py       # CaptionRequest, CaptionDraft, CaptionResponse + validators
│   ├── providers.py     # Gemini text/vision & Groq providers
│   ├── generator.py     # Retry + fallback orchestration
│   └── facts_guard.py   # Numeric grounding check
├── .env                 # API keys & model IDs (gitignored)
├── .gitignore
├── requirements.txt
└── README.md
```

## Setup (Local / Windows PowerShell)

1. **Create and activate a virtual environment:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. **Install dependencies:**
   ```powershell
   python -m pip install -r requirements.txt
   ```

3. **Create `.env` in the project root:**
   ```env
   GEMINI_API_KEY=your_gemini_api_key
   GEMINI_MODEL=gemini-3.5-flash-lite
   GROQ_API_KEY=your_groq_api_key
   GROQ_MODEL=openai/gpt-oss-20b
   ```

4. **Start the server:**
   ```powershell
   uvicorn app.main:app --reload
   ```
   Open `http://127.0.0.1:8000/docs` for interactive Swagger docs.

## Usage

### Health Check
```powershell
Invoke-RestMethod -Uri "[http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)"
```

### Text Generation (`POST /generate`)
```powershell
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
```

### Vision Generation (`POST /generate-with-image`)
On Windows PowerShell, put the facts array in `facts.json` to avoid quote-stripping issues with `curl.exe`:
```powershell
'["Motorola Edge 60 Pro","200 MP main sensor"]' | Set-Content -Path "facts.json" -NoNewline

curl.exe -X POST "[http://127.0.0.1:8000/generate-with-image](http://127.0.0.1:8000/generate-with-image)" `
  -F "topic=Motorola Edge 60 Pro camera review" `
  -F "verified_facts=<facts.json" `
  -F "post_format=reel" `
  -F "angle=value_led" `
  -F 'image=@"path\to\photo.jpeg";type=image/jpeg'
```

## Real Bugs Caught During Testing
1. **Server-owned fields in LLM schema:** Initially letting the model populate `provider_used` caused retries to fail when Groq output `"Motorola"`. Splitting `CaptionDraft` from `CaptionResponse` fixed it.
2. **Gemini `additional_properties` rejection:** Pydantic's `extra="forbid"` emits `additionalProperties: false`, which caused a `400 INVALID_ARGUMENT` when passed via `response_schema`. Switching to `response_json_schema=CaptionDraft.model_json_schema()` resolved it.
3. **Real hallucination caught by `facts_guard.py`:** In a vision test with only `["Motorola Edge 60 Pro", "200 MP main sensor"]`, Gemini described the phone's color and camera module from the image, **but also invented a `"6.7 inch AMOLED display"`**. The numeric guard flagged `"grounded_check_passed": false`.

## Known Limitations
- **Numeric-only grounding:** `facts_guard.py` only checks numbers against `verified_facts`; unverified non-numeric claims still require a quick human review.
- **No vision fallback:** `POST /generate-with-image` currently uses Gemini only (no Groq fallback for image inputs).
- **Single-image input:** Currently supports one photo per request (`UploadFile`), not carousels (`list[UploadFile]`) or videos (Gemini Files API).
- **Local MVP:** No automated tests, CI, or live deployment yet (planned: Render free tier).

## Planned Next Steps
- Add channel profile configs (`channel_profiles/`) to reuse the same engine across multiple channels without duplicating repos.
- Expose `unverified_numbers` in `CaptionResponse` so grounding failures show exactly which tokens triggered `false`.
- Deploy to Render.
