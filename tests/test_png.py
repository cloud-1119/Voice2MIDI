import io
import unittest

from PIL import Image

from helpers import curve, vibrato
from voice2midi.core import Note, PitchCurve, note_name, pitch_range, render_png


def decode(data: bytes) -> Image.Image:
    image = Image.open(io.BytesIO(data))
    image.load()
    return image


class PngTest(unittest.TestCase):
    def test_png_dimensions(self):
        c = curve(vibrato(6900.0, 40.0, 5.5, 0.5) + [None] * 10 + [7200.0] * 50)
        notes = [Note(0.0, 0.5, 69, 100), Note(0.6, 1.1, 72, 100)]
        image = decode(render_png(c, notes))
        self.assertEqual((image.format, image.size), ("PNG", (1600, 600)))

    def test_png_without_voiced(self):
        image = decode(render_png(curve([None] * 20), []))
        self.assertEqual(image.size, (1600, 600))
        self.assertEqual(pitch_range(curve([None] * 20), []), (48, 72))
        self.assertEqual(decode(render_png(PitchCurve([], 0.01), [])).size, (1600, 600))

    def test_pitch_range_margin(self):
        c = curve([6900.0] * 10)
        self.assertEqual(pitch_range(c, [Note(0.0, 0.1, 72, 100)]), (68, 73))

    def test_note_names(self):
        self.assertEqual([note_name(p) for p in (60, 69, 61)], ["C4", "A4", "C#4"])


if __name__ == "__main__":
    unittest.main()
