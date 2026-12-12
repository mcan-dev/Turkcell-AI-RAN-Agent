from types import SimpleNamespace

import pytest

from airan_agent.decision_engine import Mode
from airan_agent.llm_agent import build_prompt, parse_response, run_agent
from airan_agent.lstm_input import LstmForecast


class FakeModel:
    def __init__(self, text=None, error=None):
        self.text, self.error, self.prompts = text, error, []

    def generate_content(self, prompt):
        self.prompts.append(prompt)
        if self.error:
            raise self.error
        return SimpleNamespace(text=self.text)


FORECAST = LstmForecast(load_percent=5.0, recommend_deep_sleep=True)


# LA-1
def test_prompt_contains_inputs():
    prompt = build_prompt(FORECAST, "Konser", "21:00")
    assert "%5.0" in prompt and "Evet" in prompt and "Konser" in prompt and "21:00" in prompt


# LA-2
def test_valid_response_parsed():
    text = '```json\n{"karar": "ECO_MODE", "sebep": "gece", "guven_skoru": 0.9}\n```'
    d = parse_response(text)
    assert d.mode is Mode.ECO and d.confidence == 0.9 and d.source == "gemini"


# LA-3
@pytest.mark.parametrize("text", [
    '{"karar": "TURBO_MODE", "sebep": "x", "guven_skoru": 0.5}',
    '{"karar": "ECO_MODE", "sebep": "x", "guven_skoru": 1.5}',
    'Bence ECO modu uygun.',
])
def test_invalid_response_rejected(text):
    with pytest.raises(ValueError):
        parse_response(text)


# LA-4
def test_fallback_on_api_error():
    d = run_agent(FakeModel(error=ConnectionError("ağ yok")), FORECAST)
    assert d.mode is Mode.ECO and "fallback" in d.source


# LA-5
def test_fallback_on_bad_response():
    d = run_agent(FakeModel(text="anlamsız yanıt"), FORECAST, event="Maç")
    assert d.mode is Mode.PERFORMANCE and "fallback" in d.source


def test_llm_decision_used_when_valid():
    model = FakeModel(text='{"karar": "STANDARD_MODE", "sebep": "dengeli", "guven_skoru": 0.8}')
    d = run_agent(model, FORECAST)
    assert d.mode is Mode.STANDARD and d.source == "gemini" and len(model.prompts) == 1
