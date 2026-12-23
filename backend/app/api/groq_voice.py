"""JWT-authenticated Groq speech-to-text. No local model and no LLM retries."""
import asyncio
import os
from collections import deque
from time import monotonic
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from groq import AsyncGroq, APIConnectionError, APIStatusError, RateLimitError
from pydantic import BaseModel

from app.config import settings
from app.dependencies import get_current_user

router = APIRouter(prefix="/api/voice", tags=["Voice"])
MODEL = "whisper-large-v3-turbo"
MAX_AUDIO_BYTES = 2 * 1024 * 1024
FORMATS = {
    "audio/webm": "webm", "video/webm": "webm",
    "audio/ogg": "ogg", "audio/mp4": "mp4", "video/mp4": "mp4",
    "audio/wav": "wav", "audio/x-wav": "wav",
}
# Process-local protective limits. Provider/account limits still apply.
_recent = deque()
_active = 0


class TranscriptResponse(BaseModel):
    text: str


def reserve_request(user_id):
    global _active
    now = monotonic()
    while _recent and now - _recent[0][0] >= 60:
        _recent.popleft()
    if _active >= 2:
        raise HTTPException(429, "Voice transcription is busy. Try again shortly.")
    if len(_recent) >= 8 or sum(uid == user_id for _, uid in _recent) >= 4:
        raise HTTPException(429, "Voice request limit reached. Try again in a minute or type.", headers={"Retry-After":"60"})
    _recent.append((now, user_id))
    _active += 1


async def groq_transcribe(payload: bytes, content_type: str, language: str) -> str:
    # Fixed provider model, never supplied by user. Do not log audio or transcript.
    # Reuse the existing server-side GROQ_API_KEY without exposing it to React.
    kwargs = {} if language == "auto" else {"language": language}
    async with AsyncGroq(
        api_key=settings.groq_api_key.get_secret_value(),
        max_retries=0,
        timeout=30.0,
    ) as client:
        result = await client.audio.transcriptions.create(
            model=MODEL,
            file=(f"recording.{FORMATS[content_type]}", payload, content_type),
            response_format="json",
            temperature=0,
            **kwargs,
        )
    return result.text.strip()


@router.post("/transcribe", response_model=TranscriptResponse)
async def transcribe(
    file: UploadFile = File(...),
    language: Literal["auto", "en", "hi"] = Form("auto"),
    user=Depends(get_current_user),
):
    global _active
    try:
        if os.getenv("TWIGGY_GROQ_VOICE_ENABLED", "").lower() not in {"1","true","yes"}:
            raise HTTPException(503, "Groq voice is disabled. Enable TWIGGY_GROQ_VOICE_ENABLED=1 and restart the backend.")
        content_type = (file.content_type or "").split(";")[0].strip().lower()
        if content_type not in FORMATS:
            raise HTTPException(415, "Unsupported audio format. Try another browser.")
        payload = await file.read(MAX_AUDIO_BYTES + 1)
    finally:
        await file.close()
    if not payload:
        raise HTTPException(400, "Empty recording. Please try again.")
    if len(payload) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "Recording is too large. Record a shorter message.")

    reserve_request(str(user.id))
    try:
        # Bound total upstream wait (including connection setup).
        text = await asyncio.wait_for(groq_transcribe(payload, content_type, language), timeout=40)
    except RateLimitError as exc:
        retry = exc.response.headers.get("retry-after", "")
        headers = {"Retry-After": retry} if retry.isdigit() else None
        raise HTTPException(429, "Groq speech-to-text quota reached. Wait or type your request.", headers=headers) from None
    except (APIConnectionError, TimeoutError):
        raise HTTPException(503, "Groq speech-to-text could not connect. Check your internet connection or type.") from None
    except APIStatusError as exc:
        if exc.status_code in (400, 413, 415, 422):
            raise HTTPException(422, "Groq could not process this recording. Try a shorter recording.") from None
        if exc.status_code in (401, 403):
            raise HTTPException(503, "Groq voice API credentials or permissions need attention.") from None
        raise HTTPException(502, "Groq speech-to-text is temporarily unavailable.") from None
    finally:
        _active -= 1
    if not text:
        raise HTTPException(422, "No speech recognized. Try again.")
    if len(text) > 2000:
        raise HTTPException(422, "Transcript is too long. Record a shorter message.")
    return TranscriptResponse(text=text)
