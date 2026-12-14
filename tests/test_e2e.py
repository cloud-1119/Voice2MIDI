import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile

from midi_reader import notes_of, read_midi
from test_cli import SR, run_cli


class EndToEndTest(unittest.TestCase):
    def test_two_note_melody(self):
        t = np.arange(SR // 2) / SR
        melody = np.concatenate(
            [0.5 * np.sin(2 * np.pi * 440.0 * t), 0.5 * np.sin(2 * np.pi * 523.25 * t)]
        ).astype(np.float32)
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "melody.wav"
            soundfile.write(wav, melody, SR)
            result = run_cli(str(wav))
            self.assertEqual(result.returncode, 0, result.stderr)
            for ext in ("mid", "csv", "png"):
                self.assertTrue((Path(tmp) / f"melody.{ext}").is_file(), ext)
            midi = read_midi((Path(tmp) / "melody.mid").read_bytes())
        self.assertEqual([key for _, key, _ in notes_of(midi)], [69, 72])


if __name__ == "__main__":
    unittest.main()
