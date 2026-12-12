import pytest

from airan_agent.decision_engine import Mode, confidence_score, decide, select_mode


# KM-1
@pytest.mark.parametrize("event", ["Maç", "Konser", "Acil Durum"])
@pytest.mark.parametrize("load", [0.0, 5.0, 60.0, 100.0])
def test_event_forces_performance_mode(event, load):
    assert select_mode(load, deep_sleep=True, event=event) is Mode.PERFORMANCE


# KM-2
@pytest.mark.parametrize("load, deep_sleep", [(0.0, False), (14.99, False), (80.0, True)])
def test_low_load_or_deep_sleep_selects_eco(load, deep_sleep):
    assert select_mode(load, deep_sleep, "Normal") is Mode.ECO


# KM-3
@pytest.mark.parametrize("load", [15.0, 50.0, 100.0])
def test_normal_load_selects_standard(load):
    assert select_mode(load, deep_sleep=False, event="Normal") is Mode.STANDARD


# KM-4
@pytest.mark.parametrize(
    "load, deep_sleep, event, power, antennas",
    [(5.0, True, "Normal", "low", 1), (50.0, False, "Normal", "mid", 2), (50.0, False, "Maç", "high", 4)],
)
def test_mode_settings(load, deep_sleep, event, power, antennas):
    d = decide(load, deep_sleep, event)
    assert (d.power_level, d.active_antennas) == (power, antennas)


# KM-5
@pytest.mark.parametrize("load", [0.0, 9.9, 10.0, 49.9, 50.0, 100.0])
@pytest.mark.parametrize("deep_sleep", [True, False])
@pytest.mark.parametrize("event", ["Normal", "Maç"])
def test_confidence_in_range(load, deep_sleep, event):
    assert 0.0 <= confidence_score(load, deep_sleep, event) <= 1.0


def test_confidence_rules():
    assert confidence_score(5.0, True, "Normal") == 0.99
    assert confidence_score(30.0, False, "Maç") == 0.70
    assert confidence_score(60.0, False, "Normal") == 0.91


# KM-6
@pytest.mark.parametrize("load, event", [(-1.0, "Normal"), (101.0, "Normal"), (50.0, "Bilinmeyen")])
def test_invalid_input_rejected(load, event):
    with pytest.raises(ValueError):
        decide(load, False, event)
