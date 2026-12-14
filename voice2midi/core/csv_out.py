"""Pitch curve -> CSV text."""

from typing import TextIO

from .types import PitchCurve

HEADER = "time_s,f0_hz,midi_cents,confidence,voiced"


def write_csv(curve: PitchCurve, out: TextIO) -> None:
    out.write(HEADER + "\n")
    for frame in curve.frames:
        f0 = f"{frame.f0_hz:.2f}" if frame.f0_hz is not None else ""
        cents = f"{frame.midi_cents:.1f}" if frame.midi_cents is not None else ""
        voiced = "1" if frame.voiced else "0"
        out.write(f"{frame.time_s:.3f},{f0},{cents},{frame.confidence:.3f},{voiced}\n")
