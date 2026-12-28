"""Vision providers, with the Gemini and OpenRouter SDK clients replaced."""

import asyncio
import base64
from types import SimpleNamespace

import pytest

from app.services.exceptions import ImageUnreadableError, ServiceError
from app.services.vision.gemini import GeminiVisionProvider
from app.services.vision.openrouter import OpenRouterVisionProvider
from app.services.vision.prompts import PERFUME_EXPERT_PROMPT

PHOTO = b"\xff\xd8\xff\xe0 fake jpeg bytes"


class GeminiStub:
    def __init__(self, text=None, error=None):
        self.text, self.error, self.calls = text, error, []
        self.models = SimpleNamespace(generate_content=self.generate_content)

    def generate_content(self, **kwargs):
        self.calls.append(kwargs)
        if self.error is not None:
            raise self.error
        return SimpleNamespace(text=self.text)


class OpenRouterStub:
    def __init__(self, content=None, error=None):
        self.content, self.error, self.calls = content, error, []
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self.create)
        )

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.error is not None:
            raise self.error
        message = SimpleNamespace(content=self.content)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def gemini(**stub_args):
    provider = GeminiVisionProvider(api_key="test")
    provider._client = GeminiStub(**stub_args)
    return provider


def openrouter(**stub_args):
    provider = OpenRouterVisionProvider(api_key="test")
    provider._client = OpenRouterStub(**stub_args)
    return provider


def identify(provider):
    return asyncio.run(provider.identify(PHOTO))


# Both providers share the answer format, so the parsing tests run on each.
PROVIDERS = {
    "gemini": lambda answer=None, error=None: gemini(text=answer, error=error),
    "openrouter": lambda answer=None, error=None: openrouter(content=answer, error=error),
}


@pytest.fixture(params=PROVIDERS.keys())
def make_provider(request):
    return PROVIDERS[request.param]


class TestAnswerParsing:
    def test_splits_brand_and_name(self, make_provider):
        provider = make_provider(" Parfums de Marly | Layton \n")

        assert identify(provider) == ("Parfums de Marly", "Layton")

    def test_unknown_means_unreadable(self, make_provider):
        with pytest.raises(ImageUnreadableError):
            identify(make_provider("Unknown"))

    def test_an_empty_answer_means_unreadable(self, make_provider):
        with pytest.raises(ImageUnreadableError):
            identify(make_provider("   "))

    def test_sdk_errors_become_service_errors(self, make_provider):
        with pytest.raises(ServiceError):
            identify(make_provider(error=ConnectionError("timeout")))

    # A missing brand or name would make the lookup match any perfume that
    # contains the other part.
    @pytest.mark.parametrize(
        "answer",
        ["Parfums de Marly", "Parfums de Marly |", "| Layton", " | "],
    )
    def test_an_answer_without_brand_and_name_is_unreadable(
        self, make_provider, answer
    ):
        with pytest.raises(ImageUnreadableError):
            identify(make_provider(answer))


class TestGemini:
    def test_sends_the_prompt_and_the_photo_as_jpeg(self):
        provider = gemini(text="Dior | Sauvage")

        identify(provider)

        call = provider._client.calls[0]
        assert call["model"] == "gemini-3.1-flash-lite"
        prompt, image = call["contents"]
        assert prompt == PERFUME_EXPERT_PROMPT
        assert image.inline_data.data == PHOTO
        assert image.inline_data.mime_type == "image/jpeg"

    def test_a_missing_text_means_unreadable(self):
        with pytest.raises(ImageUnreadableError):
            identify(gemini(text=None))


class TestOpenRouter:
    def test_sends_the_prompt_and_the_photo_as_a_data_uri(self):
        provider = openrouter(content="Dior | Sauvage")

        identify(provider)

        call = provider._client.calls[0]
        assert call["model"] == "openai/gpt-5.6-luna-pro"
        assert call["stream"] is False
        text, image = call["messages"][0]["content"]
        assert text == {"type": "text", "text": PERFUME_EXPERT_PROMPT}
        expected = "data:image/jpeg;base64," + base64.b64encode(PHOTO).decode()
        assert image == {"type": "image_url", "image_url": {"url": expected}}

    def test_a_missing_answer_is_a_service_error(self):
        # A refusal has no content. It is reported as the service being down.
        with pytest.raises(ServiceError):
            identify(openrouter(content=None))
