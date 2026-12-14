"""Multi-channel to mono mixdown."""

import numpy as np


def mixdown(interleaved: np.ndarray, channels: int) -> np.ndarray:
    """Average interleaved channels into a float32 mono signal."""
    if channels < 1:
        raise ValueError(f"channels must be >= 1, got {channels}")
    samples = np.asarray(interleaved, dtype=np.float32).reshape(-1)
    if channels == 1:
        return samples
    return samples.reshape(-1, channels).mean(axis=1, dtype=np.float32)
