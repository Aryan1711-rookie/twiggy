import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch, AsyncMock
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, Request, Response
from groq import RateLimitError
from app.api import groq_voice as voice
from app.dependencies import get_current_user


class GroqVoiceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.app = FastAPI()
        self.app.include_router(voice.router)
        self.client = AsyncClient(transport=ASGITransport(app=self.app), base_url="http://test")
        self.env = patch.dict(os.environ, {"TWIGGY_GROQ_VOICE_ENABLED":"1"})
        self.env.start()
        voice._recent.clear()
        voice._active = 0

    async def asyncTearDown(self):
        self.env.stop()
        await self.client.aclose()

    async def post(self, data=b"audio", mime="audio/webm", lang="auto"):
        return await self.client.post("/api/voice/transcribe", files={"file":("sample.webm",data,mime)}, data={"language":lang})

    def login(self):
        self.app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id="test-user")

    async def test_requires_auth(self):
        self.assertEqual((await self.post()).status_code,401)

    async def test_transcription(self):
        self.login()
        with patch.object(voice,"groq_transcribe",return_value="dosa please") as fn:
            response=await self.post(lang="hi")
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json(),{"text":"dosa please"})
            fn.assert_awaited_once_with(b"audio","audio/webm","hi")

    async def test_disabled(self):
        self.login()
        with patch.dict(os.environ,{"TWIGGY_GROQ_VOICE_ENABLED":"0"}):
            self.assertEqual((await self.post()).status_code,503)

    async def test_invalid_upload(self):
        self.login()
        self.assertEqual((await self.post(data=b"")).status_code,400)
        self.assertEqual((await self.post(mime="text/plain")).status_code,415)
        self.assertEqual((await self.post(data=b"x"*(voice.MAX_AUDIO_BYTES+1))).status_code,413)

    async def test_quota_no_retry(self):
        self.login()
        response=Response(429,request=Request("POST","https://api.groq.com"),headers={"retry-after":"10"})
        error=RateLimitError("rate limited",response=response,body=None)
        with patch.object(voice,"groq_transcribe",side_effect=error) as fn:
            result=await self.post()
            self.assertEqual(result.status_code,429)
            self.assertEqual(result.headers["retry-after"],"10")
            fn.assert_awaited_once()

    async def test_per_user_limit(self):
        self.login()
        with patch.object(voice,"groq_transcribe",return_value="dosa") as fn:
            for _ in range(4):
                self.assertEqual((await self.post()).status_code,200)
            self.assertEqual((await self.post()).status_code,429)
            self.assertEqual(fn.await_count,4)

    async def test_sdk_calls_turbo_with_audio_and_no_retry(self):
        create=AsyncMock(return_value=SimpleNamespace(text="  dabeli  "))
        sdk=SimpleNamespace(audio=SimpleNamespace(transcriptions=SimpleNamespace(create=create)))
        with patch.object(voice,"AsyncGroq") as client:
            client.return_value.__aenter__.return_value=sdk
            result=await voice.groq_transcribe(b"voice","audio/webm","auto")
            self.assertEqual(result,"dabeli")
            client.assert_called_once()
            self.assertEqual(client.call_args.kwargs["max_retries"],0)
            create.assert_awaited_once_with(
                model="whisper-large-v3-turbo",file=("recording.webm",b"voice","audio/webm"),
                response_format="json",temperature=0,
            )
