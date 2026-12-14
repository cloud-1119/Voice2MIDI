import unittest

import numpy as np

from helpers import curve, vibrato
from voice2midi.core import NoteConfig, transcribe, velocity_from_rms_db

SR = 1000
SILENT = np.zeros(SR * 2, dtype=np.float32)


class TranscribeTest(unittest.TestCase):
    def test_gap_two_phrases(self):
        notes = transcribe(curve([6000.0] * 50 + [None] * 20 + [6200.0] * 50), SILENT, SR)
        self.assertEqual([n.pitch for n in notes], [60, 62])
        self.assertLess(notes[0].end_s, notes[1].start_s)

    def test_stepwise_split(self):
        notes = transcribe(curve([6000.0] * 30 + [6400.0] * 30), SILENT, SR)
        self.assertEqual([n.pitch for n in notes], [60, 64])
        self.assertAlmostEqual(notes[0].end_s, 0.300, delta=0.020)
        self.assertAlmostEqual(notes[1].start_s, 0.300, delta=0.020)

    def test_vibrato_no_split(self):
        notes = transcribe(curve(vibrato(6900.0, 40.0, 5.5, 1.0)), SILENT, SR)
        self.assertEqual([n.pitch for n in notes], [69])
        for rate in (4.5, 7.0):
            with self.subTest(rate=rate):
                notes = transcribe(curve(vibrato(6900.0, 40.0, rate, 1.0)), SILENT, SR)
                self.assertEqual([n.pitch for n in notes], [69])

    def test_short_note_with_low_min_note_ms(self):
        c = curve([6000.0] * 30 + [6400.0] * 5 + [6000.0] * 30)
        notes = transcribe(c, SILENT, SR, NoteConfig(min_note_ms=30.0))
        self.assertEqual([n.pitch for n in notes], [60, 64, 60])

    def test_short_blip_dropped(self):
        self.assertEqual(transcribe(curve([6000.0] * 4), SILENT, SR), [])

    def test_median_rounding(self):
        notes = transcribe(curve([6040.0, 6045.0, 6060.0, 6060.0, 6070.0, 6080.0]), SILENT, SR)
        self.assertEqual([n.pitch for n in notes], [61])

    def test_low_confidence_is_unvoiced(self):
        from helpers import frame
        from voice2midi.core import PitchCurve

        frames = [frame(i * 0.01, 6000.0, confidence=0.3) for i in range(20)]
        self.assertEqual(transcribe(PitchCurve(frames, 0.01), SILENT, SR), [])

    def test_velocity_from_samples(self):
        amplitude = 10 ** (-30 / 20) * np.sqrt(2)  # sine with -30 dBFS RMS
        t = np.arange(SR) / SR
        mono = (amplitude * np.sin(2 * np.pi * 50 * t)).astype(np.float32)
        notes = transcribe(curve([6000.0] * 50), mono, SR)
        self.assertEqual(len(notes), 1)
        self.assertAlmostEqual(notes[0].velocity, 64, delta=1)


class VelocityTest(unittest.TestCase):
    def test_velocity_mapping(self):
        self.assertEqual(velocity_from_rms_db(0.0), 127)
        self.assertEqual(velocity_from_rms_db(-30.0), 64)
        self.assertEqual(velocity_from_rms_db(-80.0), 1)
        self.assertEqual(velocity_from_rms_db(float("-inf")), 1)


if __name__ == "__main__":
    unittest.main()
