"""Pure conversion core: samples -> pitch curve -> notes -> encoded outputs.

Nothing in this package touches the file system.
"""

from .chart import chart_duration, note_name, pitch_range, time_step
from .csv_out import write_csv
from .midi import encode_midi
from .mixdown import mixdown
from .notes import transcribe, velocity_from_rms_db
from .png import render_png
from .pyin import track_pitch, yin_candidates
from .types import (
    CoreError,
    InvalidConfigError,
    MidiOptions,
    MidiReport,
    Note,
    NoteConfig,
    PitchConfig,
    PitchCurve,
    PitchFrame,
)

__all__ = [
    "CoreError",
    "InvalidConfigError",
    "MidiOptions",
    "MidiReport",
    "Note",
    "NoteConfig",
    "PitchConfig",
    "PitchCurve",
    "PitchFrame",
    "chart_duration",
    "encode_midi",
    "mixdown",
    "note_name",
    "pitch_range",
    "render_png",
    "time_step",
    "track_pitch",
    "transcribe",
    "velocity_from_rms_db",
    "write_csv",
    "yin_candidates",
]
