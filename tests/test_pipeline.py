import tempfile
import unittest
from pathlib import Path

import numpy as np

from midi_reader import notes_of, read_midi
from voice2midi.core import MidiOptions, NoteConfig, PitchConfig
from voice2midi.pipeline import OutputWriteError, convert, output_paths, write_outputs

SR = 44100


def tone(freq_hz: float, seconds: float = 0.5) -> np.ndarray:
    t = np.arange(int(seconds * SR)) / SR
    return (0.5 * np.sin(2 * np.pi * freq_hz * t)).astype(np.float32)


class ConvertTest(unittest.TestCase):
    def test_convert_returns_all_outputs(self):
        result = convert(tone(440.0), SR, PitchConfig(), NoteConfig(), MidiOptions())
        self.assertTrue(result.notes)
        self.assertEqual({n.pitch for n in result.notes}, {69})
        self.assertTrue(result.midi_bytes.startswith(b"MThd"))
        self.assertTrue(result.csv_text.startswith("time_s,f0_hz,midi_cents,confidence,voiced"))
        self.assertTrue(result.png_bytes.startswith(b"\x89PNG"))
        keys = [key for _, key, _ in notes_of(read_midi(result.midi_bytes))]
        self.assertEqual(keys, [69] * len(result.notes))


class WriteOutputsTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.result = convert(tone(440.0), SR, PitchConfig(), NoteConfig(), MidiOptions())

    def tearDown(self):
        self._tmp.cleanup()

    def test_output_paths_order(self):
        self.assertEqual(
            output_paths(self.tmp, "take1"),
            [self.tmp / "take1.mid", self.tmp / "take1.csv", self.tmp / "take1.png"],
        )

    def test_write_outputs_writes_all_three(self):
        written = write_outputs(self.tmp, "take1", self.result)
        self.assertEqual(written, output_paths(self.tmp, "take1"))
        for path in written:
            self.assertTrue(path.is_file(), path)
        self.assertEqual((self.tmp / "take1.mid").read_bytes(), self.result.midi_bytes)

    def test_write_outputs_all_or_nothing(self):
        (self.tmp / "take1.mid").write_bytes(b"previous")
        (self.tmp / "take1.csv").mkdir()
        with self.assertRaises(OutputWriteError) as ctx:
            write_outputs(self.tmp, "take1", self.result)
        self.assertEqual(ctx.exception.path, self.tmp / "take1.csv")
        self.assertEqual((self.tmp / "take1.mid").read_bytes(), b"previous")
        self.assertFalse((self.tmp / "take1.png").exists())
        self.assertEqual(list(self.tmp.glob("*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
