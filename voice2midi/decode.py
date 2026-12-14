"""Audio file decoding (file I/O lives here, outside voice2midi.core)."""

import numpy as np
import soundfile

from .core import mixdown


def load_mono(path: str) -> tuple[np.ndarray, int]:
    """Decode a WAV/FLAC/MP3 file to float32 mono samples and its sample rate."""
    data, sample_rate = soundfile.read(path, dtype="float32", always_2d=True)
    return mixdown(data.reshape(-1), data.shape[1]), sample_rate
