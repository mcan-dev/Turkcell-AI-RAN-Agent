import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class LstmForecast:
    load_percent: float
    recommend_deep_sleep: bool


def parse_forecast(raw: dict) -> LstmForecast:
    try:
        ee = raw["analysis"]["energy_efficiency"]
        prediction = float(ee["current_load_prediction"])
        deep_sleep = bool(ee["recommend_deep_sleep"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"Geçersiz LSTM çıktısı: {exc}") from exc

    load_percent = min(100.0, max(0.0, round(prediction * 100, 2)))
    return LstmForecast(load_percent=load_percent, recommend_deep_sleep=deep_sleep)


def load_forecast(path: str | Path) -> LstmForecast:
    with open(path, encoding="utf-8") as f:
        return parse_forecast(json.load(f))
