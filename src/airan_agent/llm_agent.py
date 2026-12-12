import json
import os
from typing import Protocol
import json
import logging
import os

from .decision_engine import EVENTS, MODE_SETTINGS, NORMAL_EVENT, Decision, Mode, decide
from .lstm_input import LstmForecast

DEFAULT_MODEL = "gemini-3.8-flash"

PROMPT_TEMPLATE = """Sen bir mobil şebeke enerji yönetim ajanısın. Görevin, gelen verilere göre
baz istasyonunun çalışma moduna karar vermek.

GİRDİLER:
1. Trafik tahmini (LSTM modelinden): %{load}
2. LSTM derin uyku önerisi: {deep_sleep}
3. Şebeke olayı: {event}
4. Saat: {hour}

KURALLAR:
- Olay "Normal" değilse (maç, konser, acil durum) -> PERFORMANCE_MODE
- Trafik %15'in altındaysa ya da LSTM derin uyku öneriyorsa -> ECO_MODE
  (00:00-06:00 arası gece saatleri bu kararı destekler)
- Diğer durumlar -> STANDARD_MODE

Yalnızca aşağıdaki biçimde JSON döndür, başka metin yazma:
{{"karar": "ECO_MODE | STANDARD_MODE | PERFORMANCE_MODE",
  "sebep": "kararın kısa gerekçesi",
  "guven_skoru": 0.0 ile 1.0 arası bir sayı}}
"""


class TextModel(Protocol):
    def generate_content(self, prompt: str): ...


def build_prompt(forecast: LstmForecast, event: str, hour: str) -> str:
    if event not in EVENTS:
        raise ValueError(f"Bilinmeyen şebeke olayı: {event}")
    return PROMPT_TEMPLATE.format(
        load=forecast.load_percent,
        deep_sleep="Evet" if forecast.recommend_deep_sleep else "Hayır",
        event=event,
        hour=hour,
    )


def parse_response(text: str) -> Decision:
    clean = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        data = json.loads(clean)
        mode = Mode(data["karar"])
        confidence = float(data["guven_skoru"])
        reason = str(data["sebep"])
    except (json.JSONDecodeError, KeyError, ValueError, TypeError) as exc:
        raise ValueError(f"Model yanıtı beklenen biçimde değil: {exc}") from exc
    if not 0.0 <= confidence <= 1.0:
        raise ValueError(f"Güven skoru 0-1 aralığında değil: {confidence}")

    power, antennas = MODE_SETTINGS[mode]
    return Decision(
        mode=mode,
        reason=reason,
        power_level=power,
        active_antennas=antennas,
        confidence=round(confidence, 2),
        source="gemini",
    )


def run_agent(
    model: TextModel,
    forecast: LstmForecast,
    event: str = NORMAL_EVENT,
    hour: str = "12:00",
) -> Decision:
    try:
        response = model.generate_content(build_prompt(forecast, event, hour))
        return parse_response(response.text)
    except Exception as exc:
        logging.warning("Gemini kararı kullanılamadı, kural motoruna geçildi: %s", exc)
        fallback = decide(forecast.load_percent, forecast.recommend_deep_sleep, event)
        return Decision(**{**fallback.__dict__, "source": "rule-engine (fallback)"})

class GeminiModel:
    def __init__(self, api_key: str, model: str):
        from google import genai

        self._client = genai.Client(api_key=api_key)
        self._model = model

    def generate_content(self, prompt: str):
        return self._client.models.generate_content(model=self._model, contents=prompt)


def create_gemini_model() -> TextModel:
    from dotenv import load_dotenv

    load_dotenv()
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError("GOOGLE_API_KEY bulunamadı. .env.example dosyasına bak.")
    return GeminiModel(api_key, os.getenv("GEMINI_MODEL", DEFAULT_MODEL))


if __name__ == "__main__":
    model = create_gemini_model()
    scenarios = [
        ("Gece yarısı, sakin şebeke", LstmForecast(5.0, True), NORMAL_EVENT, "03:30"),
        ("Derbi maçı", LstmForecast(85.0, False), "Maç", "20:00"),
    ]
    for title, forecast, event, hour in scenarios:
        print(f"\n--- {title} ---")
        print(json.dumps(run_agent(model, forecast, event, hour).to_dict(), indent=2, ensure_ascii=False))
