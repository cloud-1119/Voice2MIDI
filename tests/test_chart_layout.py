import hashlib
import unittest

from helpers import curve, vibrato
from voice2midi.core import Note, chart_duration, pitch_range, render_png, time_step

# SHA-256 of render_png for the fixed input below, recorded before the chart
# layout moved into voice2midi.core.chart. Any change to the PNG output fails here.
PNG_SHA256_BEFORE_REFACTOR = "80ce5c8b4b981cb408d053d4a316ba7bcb75ac6127051a2e82d46282d8f33aa4"


class ChartLayoutTest(unittest.TestCase):
    def test_render_png_bytes_unchanged(self):
        c = curve(vibrato(6000, 100, 5, 1.0) + [None] * 10 + vibrato(6200, 50, 4, 0.5))
        notes = [Note(0.0, 0.5, 60, 100), Note(0.6, 1.0, 62, 90)]
        digest = hashlib.sha256(render_png(c, notes)).hexdigest()
        self.assertEqual(digest, PNG_SHA256_BEFORE_REFACTOR)

    def test_time_step_values(self):
        self.assertEqual(time_step(1), 0.1)
        self.assertEqual(time_step(10), 1)
        self.assertEqual(time_step(100), 10)

    def test_time_step_caps_at_largest(self):
        self.assertEqual(time_step(10_000), 300)

    def test_chart_duration_never_zero(self):
        self.assertEqual(chart_duration(curve([None]), []), 0.01)
        self.assertEqual(chart_duration(curve([]), []), 1.0)

    def test_pitch_range_default_without_voiced(self):
        self.assertEqual(pitch_range(curve([None] * 5), []), (48, 72))


if __name__ == "__main__":
    unittest.main()
