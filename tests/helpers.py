"""Builders for synthetic pitch curves used across tests."""

import math

from voice2midi.core import PitchCurve, PitchFrame

HOP_S = 0.010


def frame(t: float, cents: float | None, confidence: float = 0.9) -> PitchFrame:
    if cents is None:
        return PitchFrame(t, None, None, confidence if confidence < 0.5 else 0.1, False)
    f0 = 440.0 * 2 ** ((cents - 6900.0) / 1200.0)
    return PitchFrame(t, f0, cents, confidence, True)


def curve(cents: list[float | None], hop_s: float = HOP_S) -> PitchCurve:
    return PitchCurve([frame(i * hop_s, c) for i, c in enumerate(cents)], hop_s)


def vibrato(center: float, depth: float, rate_hz: float, seconds: float, hop_s: float = HOP_S) -> list[float]:
    n = int(round(seconds / hop_s))
    return [center + depth * math.sin(2 * math.pi * rate_hz * i * hop_s) for i in range(n)]
