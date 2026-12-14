import math
import unittest

import numpy as np

from voice2midi.core import InvalidConfigError, PitchConfig, track_pitch, yin_candidates
from voice2midi.core.pyin import _candidates_batch, _hz_to_midi_cents, analysis_window, hop_length

SR = 44100


def sine(freq_hz: float, seconds: float = 1.0, amplitude: float = 0.5, sr: int = SR) -> np.ndarray:
    t = np.arange(int(round(seconds * sr))) / sr
    return (amplitude * np.sin(2 * np.pi * freq_hz * t)).astype(np.float32)


def cents_error(f_hz: float, ref_hz: float) -> float:
    return abs(1200.0 * math.log2(f_hz / ref_hz))


class YinCandidateTest(unittest.TestCase):
    def test_yin_candidate_440(self):
        frame = sine(440.0)[: analysis_window(SR, PitchConfig())]
        f0, probs = yin_candidates(frame, SR)
        self.assertGreater(f0.size, 0)
        best = f0[int(np.argmax(probs))]
        self.assertLess(cents_error(best, 440.0), 10.0)

    def test_rejects_inverted_range(self):
        with self.assertRaises(InvalidConfigError):
            yin_candidates(sine(440.0), SR, PitchConfig(fmin_hz=1000.0, fmax_hz=65.0))

    def test_rejects_non_positive_fmin(self):
        with self.assertRaises(InvalidConfigError):
            yin_candidates(sine(440.0), SR, PitchConfig(fmin_hz=0.0))

    def test_rejects_fmax_above_nyquist(self):
        with self.assertRaises(InvalidConfigError):
            yin_candidates(sine(440.0), SR, PitchConfig(fmax_hz=SR / 2))


class TrackPitchTest(unittest.TestCase):
    def test_frame_count_one_second(self):
        curve = track_pitch(sine(440.0), SR)
        self.assertLessEqual(abs(len(curve.frames) - 100), 1)
        times = np.array([f.time_s for f in curve.frames])
        np.testing.assert_allclose(np.diff(times), 0.010, atol=1e-4)

    def test_midi_cents_conversion(self):
        self.assertAlmostEqual(_hz_to_midi_cents(440.0), 6900.0, delta=1.0)
        curve = track_pitch(sine(440.0), SR)
        for frame in curve.frames:
            if frame.voiced:
                self.assertAlmostEqual(frame.midi_cents, _hz_to_midi_cents(frame.f0_hz), places=6)
            else:
                self.assertIsNone(frame.f0_hz)
                self.assertIsNone(frame.midi_cents)

    def test_sine_440_accuracy(self):
        curve = track_pitch(sine(440.0), SR)
        voiced = [f for f in curve.frames if f.voiced]
        self.assertGreaterEqual(len(voiced) / len(curve.frames), 0.95)
        for frame in voiced:
            self.assertLess(cents_error(frame.f0_hz, 440.0), 10.0, msg=f"t={frame.time_s}")
            self.assertGreaterEqual(frame.confidence, 0.0)
            self.assertLessEqual(frame.confidence, 1.0)

    def test_sine_range_boundaries(self):
        for freq in (82.41, 261.63, 880.0):
            with self.subTest(freq=freq):
                curve = track_pitch(sine(freq), SR)
                f0 = [f.f0_hz for f in curve.frames if f.voiced]
                self.assertTrue(f0)
                self.assertLess(cents_error(float(np.median(f0)), freq), 10.0)

    def test_batched_matches_unbatched(self):
        cfg = PitchConfig()
        needed = analysis_window(SR, cfg)
        y = np.concatenate([sine(220.0, 0.3), sine(330.0, 0.3)])
        windows = np.lib.stride_tricks.sliding_window_view(
            np.pad(y, (0, needed)), needed
        )[:: hop_length(SR)][:50]
        whole = _candidates_batch(windows, SR, cfg, batch_frames=len(windows))
        batched = _candidates_batch(windows, SR, cfg, batch_frames=7)
        self.assertEqual(len(whole), len(batched))
        for (f_a, p_a), (f_b, p_b) in zip(whole, batched):
            np.testing.assert_array_equal(f_a, f_b)
            np.testing.assert_array_equal(p_a, p_b)

    def test_silence_unvoiced(self):
        curve = track_pitch(np.zeros(SR, dtype=np.float32), SR)
        self.assertTrue(all(not f.voiced for f in curve.frames))


if __name__ == "__main__":
    unittest.main()
