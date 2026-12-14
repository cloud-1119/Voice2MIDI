"""Pitch curve -> quantized MIDI notes."""

import math

import numpy as np
from scipy.ndimage import median_filter

from .types import Note, NoteConfig, PitchCurve

VELOCITY_FLOOR_DB = -60.0
# Split decisions use a median-filtered curve so vibrato (periods ~140-220 ms)
# is flattened while pitch steps keep their exact position. The window is also
# capped at 2 * min_note + 3 frames, so inside a voiced run any note at least
# min_note + 2 frames long survives it (lowering min_note_ms keeps short notes).
SPLIT_SMOOTHING_S = 0.150


def velocity_from_rms_db(db: float) -> int:
    """Map -60 dBFS -> 1 and 0 dBFS -> 127 linearly, clamped to 1..127."""
    if not math.isfinite(db):
        return 1
    value = 1.0 + (db - VELOCITY_FLOOR_DB) / -VELOCITY_FLOOR_DB * 126.0
    return int(min(127, max(1, math.floor(value + 0.5))))


def _rms_db(samples: np.ndarray) -> float:
    if samples.size == 0:
        return -math.inf
    rms = float(np.sqrt(np.mean(np.square(samples, dtype=np.float64))))
    return 20.0 * math.log10(rms) if rms > 0 else -math.inf


def _voiced_runs(curve: PitchCurve, threshold: float) -> list[list[int]]:
    runs: list[list[int]] = []
    current: list[int] = []
    for i, frame in enumerate(curve.frames):
        if frame.voiced and frame.midi_cents is not None and frame.confidence >= threshold:
            current.append(i)
        elif current:
            runs.append(current)
            current = []
    if current:
        runs.append(current)
    return runs


def _split_run(
    run: list[int], cents: list[float], split_cents: float, min_frames: int, smooth_frames: int
) -> list[list[int]]:
    """Start a new note once the pitch stays off the current median for min_frames."""
    smoothed = dict(
        zip(run, median_filter(np.array([cents[i] for i in run]), size=smooth_frames, mode="nearest"))
    )
    groups: list[list[int]] = []
    current: list[int] = []
    pending: list[int] = []
    for i in run:
        if not current:
            current.append(i)
            continue
        median = float(np.median([smoothed[j] for j in current]))
        if abs(smoothed[i] - median) > split_cents:
            pending.append(i)
            if len(pending) >= min_frames:
                groups.append(current)
                current, pending = pending, []
        else:
            current.extend(pending)
            pending = []
            current.append(i)
    current.extend(pending)
    groups.append(current)
    return [g for g in groups if len(g) >= min_frames]


def transcribe(
    curve: PitchCurve, mono: np.ndarray, sample_rate: int, cfg: NoteConfig = NoteConfig()
) -> list[Note]:
    mono = np.asarray(mono).reshape(-1)
    min_frames = max(1, math.ceil(cfg.min_note_ms / 1000.0 / curve.hop_s - 1e-9))
    smooth_frames = min(max(1, round(SPLIT_SMOOTHING_S / curve.hop_s)) | 1, 2 * min_frames + 3)
    cents = [f.midi_cents if f.midi_cents is not None else 0.0 for f in curve.frames]

    notes = []
    for run in _voiced_runs(curve, cfg.voicing_threshold):
        for group in _split_run(run, cents, cfg.split_cents, min_frames, smooth_frames):
            start_s = curve.frames[group[0]].time_s
            end_s = curve.frames[group[-1]].time_s + curve.hop_s
            median = float(np.median([cents[j] for j in group]))
            pitch = int(min(127, max(0, math.floor(median / 100.0 + 0.5))))
            span = mono[round(start_s * sample_rate) : round(end_s * sample_rate)]
            notes.append(Note(start_s, end_s, pitch, velocity_from_rms_db(_rms_db(span))))
    return notes
