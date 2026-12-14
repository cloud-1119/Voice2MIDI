"""Chart layout rules shared by the PNG renderer and the GUI preview.

These functions decide where things go on the chart (pitch range, time length,
tick spacing, note names). They draw nothing, so the PNG output and the
interactive preview always agree on axes and labels.
"""

import math

from .types import Note, PitchCurve

DEFAULT_PITCH_RANGE = (48, 72)
TIME_STEPS = (0.1, 0.2, 0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300)
MAX_TIME_TICKS = 16

NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def note_name(pitch: int) -> str:
    """MIDI pitch number to a name such as C4 (MIDI 60)."""
    return f"{NOTE_NAMES[pitch % 12]}{pitch // 12 - 1}"


def pitch_range(curve: PitchCurve, notes: list[Note]) -> tuple[int, int]:
    """Inclusive MIDI pitch range covering all notes and voiced frames, with one semitone of margin."""
    values = [n.pitch for n in notes]
    values += [f.midi_cents / 100.0 for f in curve.frames if f.voiced and f.midi_cents is not None]
    if not values:
        return DEFAULT_PITCH_RANGE
    return math.floor(min(values)) - 1, math.ceil(max(values)) + 1


def chart_duration(curve: PitchCurve, notes: list[Note]) -> float:
    """Seconds shown on the time axis: the latest note end or frame end, never zero."""
    ends = [n.end_s for n in notes]
    if curve.frames:
        ends.append(curve.frames[-1].time_s + curve.hop_s)
    return max(ends, default=1.0) or 1.0


def time_step(duration: float) -> float:
    """Smallest tick spacing from TIME_STEPS that keeps the axis within MAX_TIME_TICKS ticks."""
    return next((s for s in TIME_STEPS if duration / s <= MAX_TIME_TICKS), TIME_STEPS[-1])
