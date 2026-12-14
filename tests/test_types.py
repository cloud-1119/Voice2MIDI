import dataclasses
import unittest

from voice2midi.core import CoreError, InvalidConfigError, MidiOptions, NoteConfig, PitchConfig


class TypesTest(unittest.TestCase):
    def test_config_defaults(self):
        self.assertEqual(PitchConfig(), PitchConfig(fmin_hz=65.0, fmax_hz=1000.0))
        self.assertEqual(
            NoteConfig(), NoteConfig(voicing_threshold=0.5, split_cents=50.0, min_note_ms=60.0)
        )
        self.assertEqual(MidiOptions(), MidiOptions(pitch_bend=False, bend_range=2))

    def test_configs_are_frozen(self):
        with self.assertRaises(dataclasses.FrozenInstanceError):
            PitchConfig().fmin_hz = 80.0

    def test_invalid_config_is_core_error(self):
        self.assertTrue(issubclass(InvalidConfigError, CoreError))


if __name__ == "__main__":
    unittest.main()
