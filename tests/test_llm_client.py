import pytest
import requests
from pydantic import BaseModel

from orchestration import llm_client


class Answer(BaseModel):
    value: int


class Response:
    def __init__(self, status, text='{"value": 1}'):
        self.status_code, self.text = status, text

    def json(self):
        return {"candidates": [{"content": {"parts": [{"text": self.text}]}}]}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODELS", "first,second")
    monkeypatch.setattr(llm_client.time, "sleep", lambda _: None)
    return llm_client.GeminiClient()


def script(client, monkeypatch, *outcomes):
    queue = list(outcomes)

    def post(*args, **kwargs):
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    monkeypatch.setattr(client.session, "post", post)


@pytest.mark.parametrize("first", [Response(503), requests.ConnectionError()])
def test_retries_transient_failures(client, monkeypatch, first):
    script(client, monkeypatch, first, Response(200))
    assert client.generate_structured("hi", Answer).value == 1


def test_falls_back_on_missing_model(client, monkeypatch):
    script(client, monkeypatch, Response(404), Response(200))
    assert client.generate_text("hi")
    assert client.last_model == "second"


def test_error_hides_response_body(client, monkeypatch):
    script(client, monkeypatch, Response(401, "secret-body"))
    with pytest.raises(RuntimeError) as caught:
        client.generate_text("hi")
    assert "secret-body" not in str(caught.value)


def test_invalid_json_rejected(client, monkeypatch):
    script(client, monkeypatch, Response(200, "not json"))
    with pytest.raises(RuntimeError):
        client.generate_structured("hi", Answer)


def test_missing_key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    with pytest.raises(RuntimeError):
        llm_client.GeminiClient()
