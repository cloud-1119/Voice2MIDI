"""Shared conversion pipeline for the CLI and the GUI.

Runs the pure core in order and writes outputs to disk. File I/O lives here,
outside voice2midi.core.
"""

import io
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .core import (
    MidiOptions,
    MidiReport,
    Note,
    NoteConfig,
    PitchConfig,
    PitchCurve,
    encode_midi,
    render_png,
    track_pitch,
    transcribe,
    write_csv,
)


@dataclass(frozen=True)
class ConversionResult:
    curve: PitchCurve
    notes: list[Note]
    midi_bytes: bytes
    csv_text: str
    png_bytes: bytes
    report: MidiReport


class OutputWriteError(Exception):
    """An output file cannot be written; `path` is the file, `reason` the cause."""

    def __init__(self, path: Path, reason: object):
        super().__init__(reason)
        self.path = path
        self.reason = reason


def convert(
    mono: np.ndarray,
    sample_rate: int,
    pitch: PitchConfig,
    note: NoteConfig,
    midi: MidiOptions,
) -> ConversionResult:
    """Run the core end to end. Core errors (CoreError) propagate unchanged."""
    curve = track_pitch(mono, sample_rate, pitch)
    notes = transcribe(curve, mono, sample_rate, note)
    midi_bytes, report = encode_midi(notes, curve, midi)
    csv_buffer = io.StringIO()
    write_csv(curve, csv_buffer)
    png_bytes = render_png(curve, notes)
    return ConversionResult(curve, notes, midi_bytes, csv_buffer.getvalue(), png_bytes, report)


def output_paths(output_dir: Path, stem: str) -> list[Path]:
    """The three output paths in write order: .mid, .csv, .png."""
    return [output_dir / f"{stem}.mid", output_dir / f"{stem}.csv", output_dir / f"{stem}.png"]


def write_outputs(output_dir: Path, stem: str, result: ConversionResult) -> list[Path]:
    """Write all three outputs or none. Returns the written paths."""
    payloads = [result.midi_bytes, result.csv_text.encode("utf-8"), result.png_bytes]
    outputs = list(zip(output_paths(output_dir, stem), payloads))
    _write_all(outputs)
    return [path for path, _ in outputs]


def _check_replaceable(path: Path) -> None:
    """Fail early when an existing output is a directory or locked by another program."""
    if not path.exists():
        return
    if path.is_dir():
        raise OutputWriteError(path, "is a directory")
    try:
        with open(path, "r+b"):
            pass
    except OSError as exc:
        raise OutputWriteError(path, f"cannot be replaced ({exc.strerror or exc})") from None


def _write_all(outputs: list[tuple[Path, bytes]]) -> None:
    """Replace every output or none: write temp files first, then swap them in."""
    temps: list[tuple[Path, Path]] = []
    try:
        for path, _ in outputs:
            _check_replaceable(path)
        for path, payload in outputs:
            temp = path.with_name(path.name + ".tmp")
            temps.append((temp, path))
            try:
                temp.write_bytes(payload)
            except OSError as exc:
                raise OutputWriteError(path, exc.strerror or exc) from None
        for temp, path in temps:
            try:
                os.replace(temp, path)
            except OSError as exc:
                raise OutputWriteError(path, exc.strerror or exc) from None
    finally:
        for temp, _ in temps:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass
