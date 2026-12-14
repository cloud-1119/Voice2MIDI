"""Data types shared across the conversion core."""

from dataclasses import dataclass


class CoreError(Exception):
    """Base class for errors raised by voice2midi.core."""


class InvalidConfigError(CoreError):
    """A configuration value is outside its valid range."""


@dataclass(frozen=True)
class PitchConfig:
    fmin_hz: float = 65.0
    fmax_hz: float = 1000.0


@dataclass(frozen=True)
class PitchFrame:
    time_s: float
    f0_hz: float | None
    midi_cents: float | None
    confidence: float
    voiced: bool


@dataclass(frozen=True)
class PitchCurve:
    frames: list[PitchFrame]
    hop_s: float


@dataclass(frozen=True)
class NoteConfig:
    voicing_threshold: float = 0.5
    split_cents: float = 50.0
    min_note_ms: float = 60.0


@dataclass(frozen=True)
class Note:
    start_s: float
    end_s: float
    pitch: int
    velocity: int


@dataclass(frozen=True)
class MidiOptions:
    pitch_bend: bool = False
    bend_range: int = 2


@dataclass(frozen=True)
class MidiReport:
    clamped_frames: int
