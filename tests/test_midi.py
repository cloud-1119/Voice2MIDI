import unittest

from helpers import curve
from midi_reader import read_midi
from voice2midi.core import InvalidConfigError, MidiOptions, Note, PitchCurve, encode_midi
from voice2midi.core.midi import pitch_bend_value

EMPTY_CURVE = PitchCurve([], 0.01)


def kinds(midi: dict, kind: str) -> list:
    return [(t, e) for t, e in midi["events"] if e[0] == kind]


class MidiNotesTest(unittest.TestCase):
    def test_single_note_ticks(self):
        data, _ = encode_midi([Note(0.5, 1.0, 60, 100)], EMPTY_CURVE)
        midi = read_midi(data)
        self.assertEqual((midi["format"], midi["ntracks"], midi["division"]), (0, 1, 480))
        self.assertEqual(kinds(midi, "tempo"), [(0, ("tempo", 500000))])
        self.assertEqual(kinds(midi, "note_on"), [(480, ("note_on", 60, 100))])
        self.assertEqual(kinds(midi, "note_off"), [(960, ("note_off", 60, 0))])

    def test_empty_notes_valid_file(self):
        midi = read_midi(encode_midi([], EMPTY_CURVE)[0])
        self.assertEqual([e for _, e in midi["events"]], [("tempo", 500000), ("eot",)])


class PitchBendTest(unittest.TestCase):
    def test_bend_value_scaling(self):
        cases = [
            (2, 100.0, 4096, False),
            (2, -200.0, -8191, False),
            (2, 350.0, 8191, True),
            (12, 600.0, 4096, False),
        ]
        for bend_range, deviation, expected, clamped in cases:
            with self.subTest(bend_range=bend_range, deviation=deviation):
                value, was_clamped = pitch_bend_value(deviation, bend_range)
                self.assertAlmostEqual(value, expected, delta=1)
                self.assertEqual(was_clamped, clamped)

    def test_bend_events_and_rpn(self):
        # 10 frames at MIDI 60 + 100 cents, then 2 frames 350 cents sharp (clamped)
        c = curve([6100.0] * 10 + [6350.0] * 2)
        note = Note(0.0, 0.12, 60, 90)
        data, report = encode_midi([note], c, MidiOptions(pitch_bend=True, bend_range=2))
        midi = read_midi(data)
        ccs = [e[1:] for _, e in kinds(midi, "cc")]
        self.assertEqual(ccs, [(101, 0), (100, 0), (6, 2), (38, 0)])
        bends = kinds(midi, "bend")
        self.assertEqual(len(bends), 12 + 1)
        self.assertAlmostEqual(bends[0][1][1], 4096, delta=1)
        self.assertEqual(bends[-1], (round(0.12 * 960), ("bend", 0)))
        self.assertEqual(report.clamped_frames, 2)
        # first bend precedes the note-on at the same tick
        order = [e[0] for t, e in midi["events"] if t == 0]
        self.assertLess(order.index("bend"), order.index("note_on"))

    def test_bend_disabled_by_default(self):
        c = curve([6100.0] * 10)
        midi = read_midi(encode_midi([Note(0.0, 0.1, 60, 90)], c)[0])
        self.assertEqual(kinds(midi, "bend"), [])
        self.assertEqual(kinds(midi, "cc"), [])

    def test_rejects_bend_range_out_of_bounds(self):
        with self.assertRaises(InvalidConfigError):
            encode_midi([], EMPTY_CURVE, MidiOptions(pitch_bend=True, bend_range=25))


if __name__ == "__main__":
    unittest.main()
