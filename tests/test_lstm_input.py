from pathlib import Path

import pytest

from airan_agent.lstm_input import load_forecast, parse_forecast

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "sample_lstm_output.json"


def _raw(prediction, deep_sleep=False):
    return {"analysis": {"energy_efficiency": {
        "current_load_prediction": prediction, "recommend_deep_sleep": deep_sleep}}}


# LG-1
def test_prediction_converted_to_percent():
    assert parse_forecast(_raw(0.4567)).load_percent == 45.67


# LG-2
@pytest.mark.parametrize("prediction, expected", [(-0.00638, 0.0), (1.2, 100.0)])
def test_prediction_clamped(prediction, expected):
    assert parse_forecast(_raw(prediction)).load_percent == expected


# LG-3
def test_missing_field_rejected():
    with pytest.raises(ValueError):
        parse_forecast({"analysis": {}})


def test_sample_file_loads():
    forecast = load_forecast(SAMPLE)
    assert forecast.load_percent == 0.0
    assert forecast.recommend_deep_sleep is True
