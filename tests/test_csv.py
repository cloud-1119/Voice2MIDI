import io
import unittest

from voice2midi.core import PitchCurve, PitchFrame, write_csv


class CsvTest(unittest.TestCase):
    def test_csv_rows(self):
        curve = PitchCurve(
            [
                PitchFrame(0.005, 440.0, 6900.0, 0.97, True),
                PitchFrame(0.015, None, None, 0.12, False),
            ],
            0.01,
        )
        out = io.StringIO()
        write_csv(curve, out)
        self.assertEqual(
            out.getvalue().split("\n"),
            [
                "time_s,f0_hz,midi_cents,confidence,voiced",
                "0.005,440.00,6900.0,0.970,1",
                "0.015,,,0.120,0",
                "",
            ],
        )


if __name__ == "__main__":
    unittest.main()
