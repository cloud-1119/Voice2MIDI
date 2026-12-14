import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile

from midi_reader import read_midi

ROOT = Path(__file__).resolve().parent.parent
SR = 44100


def run_cli(*args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONPATH=str(ROOT))
    return subprocess.run(
        [sys.executable, "-m", "voice2midi", *args],
        cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8",
    )


def write_tone(path: Path, freq_hz: float | None, seconds: float = 0.5) -> None:
    t = np.arange(int(seconds * SR)) / SR
    y = np.zeros_like(t) if freq_hz is None else 0.5 * np.sin(2 * np.pi * freq_hz * t)
    soundfile.write(path, y.astype(np.float32), SR)


class TempDirCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def outputs(self, directory: Path, stem: str) -> list[Path]:
        return [directory / f"{stem}.{ext}" for ext in ("mid", "csv", "png")]


class CliTest(TempDirCase):
    def test_default_output_location(self):
        recordings = self.tmp / "recordings"
        recordings.mkdir()
        write_tone(recordings / "take1.wav", 440.0)
        result = run_cli(str(recordings / "take1.wav"))
        self.assertEqual(result.returncode, 0, result.stderr)
        for path in self.outputs(recordings, "take1"):
            self.assertTrue(path.is_file(), path)
            self.assertIn(path.name, result.stdout)
        self.assertIn("notes: 1", result.stdout)

    def test_custom_output_dir(self):
        write_tone(self.tmp / "take1.flac", 440.0)
        out = self.tmp / "out"
        out.mkdir()
        result = run_cli(str(self.tmp / "take1.flac"), "-o", str(out))
        self.assertEqual(result.returncode, 0, result.stderr)
        for path in self.outputs(out, "take1"):
            self.assertTrue(path.is_file(), path)

    def test_pitch_bend_range_12(self):
        write_tone(self.tmp / "take1.wav", 440.0)
        result = run_cli(str(self.tmp / "take1.wav"), "--pitch-bend", "--bend-range", "12")
        self.assertEqual(result.returncode, 0, result.stderr)
        midi = read_midi((self.tmp / "take1.mid").read_bytes())
        ccs = [e[1:] for _, e in midi["events"] if e[0] == "cc"]
        self.assertIn((6, 12), ccs)
        self.assertTrue(any(e[0] == "bend" for _, e in midi["events"]))

    def test_overwrites_existing_outputs(self):
        write_tone(self.tmp / "take1.wav", 440.0)
        (self.tmp / "take1.csv").write_text("old", encoding="utf-8")
        self.assertEqual(run_cli(str(self.tmp / "take1.wav")).returncode, 0)
        self.assertTrue((self.tmp / "take1.csv").read_text(encoding="utf-8").startswith("time_s,"))

    def test_help_lists_defaults(self):
        result = run_cli("--help")
        self.assertEqual(result.returncode, 0)
        for option in ("--pitch-bend", "--bend-range", "--fmin", "--fmax",
                       "--voicing-threshold", "--split-cents", "--min-note-ms"):
            self.assertIn(option, result.stdout)
        self.assertIn("default: 65.0", result.stdout)
        self.assertNotIn("(default: None)", result.stdout)


class CliErrorTest(TempDirCase):
    def test_missing_input(self):
        result = run_cli(str(self.tmp / "missing.wav"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("missing.wav", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(list(self.tmp.iterdir()), [])

    def test_bend_range_out_of_range(self):
        write_tone(self.tmp / "take1.wav", 440.0)
        result = run_cli(str(self.tmp / "take1.wav"), "--bend-range", "30")
        self.assertEqual(result.returncode, 2)
        self.assertIn("usage:", result.stderr)

    def test_silent_recording(self):
        write_tone(self.tmp / "silence.wav", None)
        result = run_cli(str(self.tmp / "silence.wav"))
        self.assertEqual(result.returncode, 0, result.stderr)
        for path in self.outputs(self.tmp, "silence"):
            self.assertTrue(path.is_file(), path)
        self.assertIn("warning: zero notes transcribed", result.stderr)

    def test_undecodable_input(self):
        bad = self.tmp / "bad.wav"
        bad.write_bytes(b"not audio at all")
        result = run_cli(str(bad))
        self.assertEqual(result.returncode, 1)
        self.assertIn("bad.wav", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_missing_output_dir(self):
        write_tone(self.tmp / "take1.wav", 440.0)
        result = run_cli(str(self.tmp / "take1.wav"), "-o", str(self.tmp / "nope"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("nope", result.stderr)

    def test_unwritable_output_keeps_previous(self):
        write_tone(self.tmp / "take1.wav", 440.0)
        (self.tmp / "take1.mid").write_bytes(b"previous")
        (self.tmp / "take1.csv").mkdir()
        result = run_cli(str(self.tmp / "take1.wav"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("take1.csv", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual((self.tmp / "take1.mid").read_bytes(), b"previous")
        self.assertFalse((self.tmp / "take1.png").exists())
        self.assertEqual(list(self.tmp.glob("*.tmp")), [])

    def test_core_rejects_configuration(self):
        write_tone(self.tmp / "take1.wav", 440.0)
        result = run_cli(str(self.tmp / "take1.wav"), "--fmin", "1000", "--fmax", "65")
        self.assertEqual(result.returncode, 1)
        self.assertIn("take1.wav", result.stderr)
        self.assertFalse((self.tmp / "take1.mid").exists())


if __name__ == "__main__":
    unittest.main()
