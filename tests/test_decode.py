import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile

from voice2midi.decode import load_mono


class DecodeTest(unittest.TestCase):
    def test_decode_generated_wav(self):
        left = np.full(22050, 0.5, dtype=np.float32)
        right = np.full(22050, -0.25, dtype=np.float32)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "stereo.wav"
            soundfile.write(path, np.stack([left, right], axis=1), 44100, subtype="FLOAT")
            mono, sample_rate = load_mono(str(path))
        self.assertEqual(sample_rate, 44100)
        self.assertEqual(mono.shape, (22050,))
        np.testing.assert_allclose(mono, 0.125)

    def test_decode_flac(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "mono.flac"
            soundfile.write(path, np.zeros(1000, dtype=np.float32), 16000)
            mono, sample_rate = load_mono(str(path))
        self.assertEqual((sample_rate, mono.shape), (16000, (1000,)))

    @unittest.skipUnless("MP3" in soundfile.available_formats(), "libsndfile without MP3")
    def test_decode_mp3(self):
        t = np.arange(44100) / 44100
        tone = (0.5 * np.sin(2 * np.pi * 440.0 * t)).astype(np.float32)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tone.mp3"
            try:
                soundfile.write(path, tone, 44100, format="MP3")
            except (RuntimeError, TypeError, ValueError) as exc:
                self.skipTest(f"cannot write MP3 here: {exc}")
            mono, sample_rate = load_mono(str(path))
        self.assertEqual(sample_rate, 44100)
        # MP3 encoders pad a little at the start/end
        self.assertAlmostEqual(mono.size, 44100, delta=4096)
        self.assertGreater(float(np.abs(mono).max()), 0.3)


if __name__ == "__main__":
    unittest.main()
