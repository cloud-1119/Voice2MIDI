"""pYIN fundamental frequency tracking (Mauch & Dixon, 2014).

Stage 1 (`yin_candidates` / `_candidates_batch`) is frame-local: it turns each
analysis frame into a set of f0 candidates with probabilities. Stage 2 decodes
the most likely pitch/voicing path over the whole signal with an HMM.
Parameter defaults follow librosa's `pyin`.
"""

import math

import numpy as np
from scipy.special import betainc

from .types import InvalidConfigError, PitchConfig, PitchCurve, PitchFrame

HOP_SECONDS = 0.010
MIN_FRAME_SECONDS = 0.040
N_THRESHOLDS = 100
BETA_PARAMS = (2.0, 18.0)
BOLTZMANN_PARAM = 2.0
NO_TROUGH_PROB = 0.01
BINS_PER_SEMITONE = 5  # 20-cent pitch states
MAX_TRANSITION_RATE = 35.92  # octaves per second
SWITCH_PROB = 0.01  # voiced <-> unvoiced transition probability
REFINE_BINS = 2  # candidates within +-40 cents of the decoded state refine its f0
BATCH_FRAMES = 512  # frames per FFT batch; bounds peak memory on long recordings

_THRESHOLDS = np.linspace(0.0, 1.0, N_THRESHOLDS + 1)
_BETA_PROBS = np.diff(betainc(BETA_PARAMS[0], BETA_PARAMS[1], _THRESHOLDS))


def _next_pow2(n: int) -> int:
    return 1 << max(0, n - 1).bit_length()


def validate_config(sample_rate: int, cfg: PitchConfig) -> None:
    if sample_rate <= 0:
        raise InvalidConfigError(f"sample rate must be positive, got {sample_rate}")
    if cfg.fmin_hz <= 0:
        raise InvalidConfigError(f"fmin must be positive, got {cfg.fmin_hz}")
    if cfg.fmin_hz >= cfg.fmax_hz:
        raise InvalidConfigError(
            f"fmin ({cfg.fmin_hz} Hz) must be lower than fmax ({cfg.fmax_hz} Hz)"
        )
    if cfg.fmax_hz >= sample_rate / 2:
        raise InvalidConfigError(
            f"fmax ({cfg.fmax_hz} Hz) must be below half the sample rate ({sample_rate / 2} Hz)"
        )


def hop_length(sample_rate: int) -> int:
    return max(1, round(sample_rate * HOP_SECONDS))


def frame_length(sample_rate: int, cfg: PitchConfig) -> int:
    """At least 40 ms, and long enough for two periods of fmin, as a power of two."""
    max_period = math.ceil(sample_rate / cfg.fmin_hz)
    return _next_pow2(max(math.ceil(sample_rate * MIN_FRAME_SECONDS), 2 * (max_period + 2)))


def _lag_range(sample_rate: int, cfg: PitchConfig) -> tuple[int, int, int]:
    """(window length, min period, max period) in samples."""
    win = frame_length(sample_rate, cfg) // 2
    min_period = max(1, math.floor(sample_rate / cfg.fmax_hz))
    max_period = math.ceil(sample_rate / cfg.fmin_hz)
    return win, min_period, max_period


def _cmnd(frames: np.ndarray, win: int, max_period: int) -> np.ndarray:
    """Cumulative mean normalized difference for lags 0..max_period, per frame.

    `frames` has shape (n_frames, win + max_period).
    """
    frames = frames.astype(np.float64, copy=False)
    n_fft = _next_pow2(2 * win + max_period)
    head = np.fft.rfft(frames[:, :win], n_fft)
    full = np.fft.rfft(frames, n_fft)
    acf = np.fft.irfft(np.conj(head) * full, n_fft)[:, : max_period + 1]
    acf[np.abs(acf) < 1e-6] = 0.0

    cumulative_energy = np.concatenate(
        [np.zeros((frames.shape[0], 1)), np.cumsum(frames**2, axis=1)], axis=1
    )
    energy = cumulative_energy[:, win : win + max_period + 1] - cumulative_energy[:, : max_period + 1]
    energy[np.abs(energy) < 1e-6] = 0.0

    diff = np.maximum(energy[:, :1] + energy - 2.0 * acf, 0.0)
    taus = np.arange(1, max_period + 1)
    mean = np.cumsum(diff[:, 1:], axis=1) / taus
    out = np.ones_like(diff)
    out[:, 1:] = diff[:, 1:] / (mean + np.finfo(np.float64).tiny)
    return out


def _parabolic_shift(yin: np.ndarray) -> np.ndarray:
    """Sub-sample offset of each local minimum along the lag axis."""
    shift = np.zeros_like(yin)
    prev, cur, nxt = yin[:, :-2], yin[:, 1:-1], yin[:, 2:]
    a = nxt + prev - 2.0 * cur
    b = (nxt - prev) / 2.0
    ok = np.abs(b) < np.abs(a)
    shift[:, 1:-1][ok] = -b[ok] / a[ok]
    return shift


def _boltzmann_pmf(k: np.ndarray, n: np.ndarray) -> np.ndarray:
    lam = BOLTZMANN_PARAM
    with np.errstate(divide="ignore", invalid="ignore"):
        pmf = (1.0 - math.exp(-lam)) * np.exp(-lam * k) / (1.0 - np.exp(-lam * n))
    return np.where((k >= 0) & (k < n), pmf, 0.0)


def _frame_probs(yin: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Trough lag indices of one frame and their pYIN probabilities."""
    is_trough = np.zeros(yin.shape, dtype=bool)
    is_trough[0] = yin[0] < yin[1]
    is_trough[1:-1] = (yin[1:-1] < yin[:-2]) & (yin[1:-1] <= yin[2:])
    idx = np.flatnonzero(is_trough)
    if idx.size == 0:
        return idx, np.zeros(0)

    heights = yin[idx]
    below = heights[:, None] < _THRESHOLDS[None, 1:]
    positions = np.cumsum(below, axis=0) - 1
    n_below = np.count_nonzero(below, axis=0)
    prior = np.where(below, _boltzmann_pmf(positions, n_below[None, :]), 0.0)
    probs = prior @ _BETA_PROBS

    global_min = int(np.argmin(heights))
    n_thresholds_below_min = np.count_nonzero(~below[global_min])
    probs[global_min] += NO_TROUGH_PROB * _BETA_PROBS[:n_thresholds_below_min].sum()
    return idx, probs


def _candidates_batch(
    frames: np.ndarray, sample_rate: int, cfg: PitchConfig, batch_frames: int = BATCH_FRAMES
) -> list[tuple[np.ndarray, np.ndarray]]:
    win, min_period, max_period = _lag_range(sample_rate, cfg)
    result = []
    for start in range(0, frames.shape[0], batch_frames):
        batch = frames[start : start + batch_frames]
        yin = _cmnd(batch, win, max_period)[:, min_period : max_period + 1]
        shift = _parabolic_shift(yin)
        for i in range(yin.shape[0]):
            idx, probs = _frame_probs(yin[i])
            periods = min_period + idx + shift[i, idx]
            f0 = sample_rate / periods
            keep = (f0 >= cfg.fmin_hz) & (f0 <= cfg.fmax_hz)
            result.append((f0[keep], probs[keep]))
    return result


def analysis_window(sample_rate: int, cfg: PitchConfig) -> int:
    """Number of samples one analysis frame needs (window + max period)."""
    win, _, max_period = _lag_range(sample_rate, cfg)
    return win + max_period


def yin_candidates(
    frame: np.ndarray, sample_rate: int, cfg: PitchConfig = PitchConfig()
) -> tuple[np.ndarray, np.ndarray]:
    """f0 candidates (Hz) and their probabilities for a single analysis frame.

    `frame` holds at least `analysis_window(sample_rate, cfg)` samples starting
    half a window before the frame's center; extra samples are ignored.
    """
    validate_config(sample_rate, cfg)
    needed = analysis_window(sample_rate, cfg)
    frame = np.asarray(frame, dtype=np.float64).reshape(-1)
    if frame.size < needed:
        frame = np.pad(frame, (0, needed - frame.size))
    return _candidates_batch(frame[None, :needed], sample_rate, cfg)[0]


def _local_transition(n_bins: int, radius: int) -> np.ndarray:
    """Row-normalized triangular transition matrix between nearby pitch states."""
    dist = np.abs(np.arange(n_bins)[:, None] - np.arange(n_bins)[None, :])
    weights = np.maximum(radius + 1 - dist, 0).astype(np.float64)
    return weights / weights.sum(axis=1, keepdims=True)


def _viterbi(log_obs: np.ndarray, log_trans: np.ndarray) -> np.ndarray:
    n_frames, n_states = log_obs.shape
    back = np.empty((n_frames, n_states), dtype=np.int16 if n_states <= 32767 else np.int32)
    delta = -math.log(n_states) + log_obs[0]
    cols = np.arange(n_states)
    for t in range(1, n_frames):
        scores = delta[:, None] + log_trans
        back[t] = np.argmax(scores, axis=0)
        delta = scores[back[t], cols] + log_obs[t]
    path = np.empty(n_frames, dtype=np.intp)
    path[-1] = int(np.argmax(delta))
    for t in range(n_frames - 1, 0, -1):
        path[t - 1] = back[t, path[t]]
    return path


def _hz_to_midi_cents(f_hz: float) -> float:
    return 6900.0 + 1200.0 * math.log2(f_hz / 440.0)


def track_pitch(
    mono: np.ndarray, sample_rate: int, cfg: PitchConfig = PitchConfig()
) -> PitchCurve:
    """Frame-by-frame f0 curve with a 10 ms hop; frame k is centered at k * hop."""
    validate_config(sample_rate, cfg)
    mono = np.asarray(mono, dtype=np.float64).reshape(-1)
    hop = hop_length(sample_rate)
    hop_s = hop / sample_rate
    n_frames = 1 + mono.size // hop
    win, _, _ = _lag_range(sample_rate, cfg)
    needed = analysis_window(sample_rate, cfg)

    padded = np.concatenate([np.zeros(win // 2), mono, np.zeros(needed)])
    windows = np.lib.stride_tricks.sliding_window_view(padded, needed)[::hop][:n_frames]
    candidates = _candidates_batch(windows, sample_rate, cfg)

    bins_per_octave = 12 * BINS_PER_SEMITONE
    n_bins = int(math.floor(bins_per_octave * math.log2(cfg.fmax_hz / cfg.fmin_hz))) + 1
    bin_freqs = cfg.fmin_hz * 2.0 ** (np.arange(n_bins) / bins_per_octave)

    obs = np.zeros((n_frames, 2 * n_bins))
    cand_bins = []
    for t, (f0, probs) in enumerate(candidates):
        bins = np.clip(np.round(bins_per_octave * np.log2(f0 / cfg.fmin_hz)), 0, n_bins - 1)
        bins = bins.astype(np.intp)
        cand_bins.append(bins)
        np.add.at(obs[t], bins, probs)
    voiced_prob = np.clip(obs[:, :n_bins].sum(axis=1), 0.0, 1.0)
    obs[:, n_bins:] = ((1.0 - voiced_prob) / n_bins)[:, None]

    max_semitones_per_frame = MAX_TRANSITION_RATE * 12 * hop_s
    radius = max(1, int(max_semitones_per_frame * BINS_PER_SEMITONE + 1) // 2)
    local = _local_transition(n_bins, radius)
    trans = np.block(
        [
            [(1 - SWITCH_PROB) * local, SWITCH_PROB * local],
            [SWITCH_PROB * local, (1 - SWITCH_PROB) * local],
        ]
    )
    tiny = np.finfo(np.float64).tiny
    obs += tiny
    path = _viterbi(np.log(obs, out=obs), np.log(trans + tiny))

    frames = []
    for t in range(n_frames):
        state = int(path[t])
        voiced = state < n_bins
        f0_hz = None
        midi_cents = None
        if voiced:
            f0, probs = candidates[t]
            near = np.abs(cand_bins[t] - state) <= REFINE_BINS
            if near.any():
                f0_hz = float(f0[near][np.argmax(probs[near])])
            else:
                f0_hz = float(bin_freqs[state])
            midi_cents = _hz_to_midi_cents(f0_hz)
        frames.append(
            PitchFrame(
                time_s=t * hop_s,
                f0_hz=f0_hz,
                midi_cents=midi_cents,
                confidence=float(voiced_prob[t]),
                voiced=voiced,
            )
        )
    return PitchCurve(frames=frames, hop_s=hop_s)
