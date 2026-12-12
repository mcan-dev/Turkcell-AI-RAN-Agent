from dataclasses import asdict, dataclass
from enum import Enum

NORMAL_EVENT = "Normal"
EVENTS = [NORMAL_EVENT, "Maç", "Konser", "Acil Durum"]

ECO_LOAD_THRESHOLD = 15.0
HIGH_CONFIDENCE_LOAD = 10.0
EVENT_UNCERTAIN_LOAD = 50.0
BASE_CONFIDENCE = 0.85


class Mode(str, Enum):
    ECO = "ECO_MODE"
    STANDARD = "STANDARD_MODE"
    PERFORMANCE = "PERFORMANCE_MODE"


MODE_SETTINGS = {
    Mode.ECO: ("low", 1),
    Mode.STANDARD: ("mid", 2),
    Mode.PERFORMANCE: ("high", 4),
}


@dataclass(frozen=True)
class Decision:
    mode: Mode
    reason: str
    power_level: str
    active_antennas: int
    confidence: float
    source: str = "rule-engine"

    def to_dict(self) -> dict:
        d = asdict(self)
        d["mode"] = self.mode.value
        return d


def _validate(load_percent: float, event: str) -> None:
    if not 0 <= load_percent <= 100:
        raise ValueError(f"Trafik yükü 0-100 arasında olmalı: {load_percent}")
    if event not in EVENTS:
        raise ValueError(f"Bilinmeyen şebeke olayı: {event}")


def select_mode(load_percent: float, deep_sleep: bool, event: str) -> Mode:
    _validate(load_percent, event)
    if event != NORMAL_EVENT:
        return Mode.PERFORMANCE
    if load_percent < ECO_LOAD_THRESHOLD or deep_sleep:
        return Mode.ECO
    return Mode.STANDARD


def confidence_score(load_percent: float, deep_sleep: bool, event: str) -> float:
    _validate(load_percent, event)
    if load_percent < HIGH_CONFIDENCE_LOAD and deep_sleep:
        score = 0.99
    elif event != NORMAL_EVENT and load_percent < EVENT_UNCERTAIN_LOAD:
        score = BASE_CONFIDENCE - 0.15
    else:
        score = BASE_CONFIDENCE + load_percent / 1000
    return round(min(score, 0.99), 2)


def _reason(mode: Mode, load_percent: float, deep_sleep: bool, event: str) -> str:
    if mode is Mode.PERFORMANCE:
        return f"Dış olay ({event}) nedeniyle trafik tahmini düşük olsa bile kapasite artırıldı."
    if mode is Mode.ECO:
        rec = "Deep Sleep" if deep_sleep else "Normal"
        return f"Düşük yük (%{load_percent}) ve LSTM önerisi ({rec}): enerji tasarrufu modu."
    return "Şebeke yükü dengeli; standart operasyonel parametreler korundu."


def decide(load_percent: float, deep_sleep: bool, event: str = NORMAL_EVENT) -> Decision:
    mode = select_mode(load_percent, deep_sleep, event)
    power, antennas = MODE_SETTINGS[mode]
    return Decision(
        mode=mode,
        reason=_reason(mode, load_percent, deep_sleep, event),
        power_level=power,
        active_antennas=antennas,
        confidence=confidence_score(load_percent, deep_sleep, event),
    )
