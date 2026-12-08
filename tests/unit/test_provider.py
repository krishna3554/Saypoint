import asyncio
import base64
from types import SimpleNamespace

import pytest

from app.adapters.vision.openai_provider import OpenAIProvider, ProviderError
from app.core.selection import SelectedRegion
from app.core.session import Turn
from app.core.settings import Preferences


class Client:
    def __init__(self, delay=False):
        self.calls = []
        self.responses = self
        self.audio = SimpleNamespace(transcriptions=self)
        self.closed = False
        self.delay = delay
        self.cancelled = False

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        self.closed = True

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        try:
            if self.delay:
                await asyncio.sleep(60)
            return SimpleNamespace(output_text="Synthetic answer", text="Synthetic transcript")
        except asyncio.CancelledError:
            self.cancelled = True
            raise


def provider(client, local=False, key="synthetic-test-key"):
    return OpenAIProvider(Preferences(local_only=local), key, lambda **_: client)


def test_request_contains_only_reviewed_region_and_no_tools():
    client = Client()
    region = SelectedRegion("frame", b"synthetic-crop", 10, 10)
    result = asyncio.run(provider(client).answer(Turn(""), "What is this?", region))
    assert result == "Synthetic answer"
    request = client.calls[0]
    assert request["store"] is False
    assert "tools" not in request
    content = request["input"][0]["content"]
    assert len(content) == 2
    assert base64.b64decode(content[1]["image_url"].split(",")[1]) == region.png
    assert client.closed


@pytest.mark.parametrize("local,key", [(True, "test"), (False, None)])
def test_local_only_and_missing_key_have_no_traffic(local, key):
    client = Client()
    with pytest.raises(ProviderError):
        asyncio.run(provider(client, local, key).answer(Turn(""), "Hello"))
    assert not client.calls


def test_cancel_aborts_inflight_request_and_closes_client():
    async def scenario():
        client = Client(delay=True)
        turn = Turn("")
        task = asyncio.create_task(provider(client).answer(turn, "Synthetic question"))
        await asyncio.sleep(0.03)
        turn.cancelled.set()
        with pytest.raises(InterruptedError):
            await task
        assert client.cancelled and client.closed

    asyncio.run(scenario())


def test_provider_does_not_accept_unreviewed_image():
    client = Client()
    with pytest.raises(ProviderError):
        asyncio.run(provider(client).answer(Turn(""), "Question", b"whole-desktop"))
    assert not client.calls


def test_transcription_contains_only_audio():
    client = Client()
    wav = b"RIFFsynthetic-wave"
    result = asyncio.run(provider(client).transcribe(Turn(""), wav))
    assert result == "Synthetic transcript"
    assert client.calls == [
        {"model": "gpt-4o-mini-transcribe", "file": ("question.wav", wav, "audio/wav")}
    ]


def test_errors_do_not_echo_request_or_key():
    class Broken(Client):
        async def create(self, **kwargs):
            raise RuntimeError("secret-key private-screen-content")

    with pytest.raises(ProviderError) as error:
        asyncio.run(provider(Broken()).answer(Turn(""), "Question"))
    assert "secret" not in str(error.value)
    assert "private" not in str(error.value)


@pytest.mark.parametrize(
    "body,expected",
    [
        ({"code": "credit_balance_exhausted", "type": "insufficient_quota"}, "billing"),
        ({"error": {"code": "rate_limit_exceeded"}}, "Wait briefly"),
        ({"code": ["malformed"], "message": "private secret"}, "(429)"),
    ],
)
def test_429_classification_is_specific_and_redacted(body, expected):
    from app.adapters.vision.openai_provider import safe_error

    error = SimpleNamespace(status_code=429, body=body)
    message = safe_error(error)
    assert expected in message
    assert "private" not in message and "secret" not in message
