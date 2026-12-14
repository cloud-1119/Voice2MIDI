import unittest

from voice2midi.core import PitchCurve, PitchFrame
from voice2midi.gui.viewport import Viewport


def make_viewport(duration: float = 10.0) -> Viewport:
    return Viewport(duration, pitch_lo=48, pitch_hi=72, width_px=1000, height_px=400)


class ViewportExamplesTest(unittest.TestCase):
    """Rows from the spec's 'viewport operations on a 10 s recording' example."""

    def assertVisible(self, vp: Viewport, expected: tuple[float, float]):
        t0, t1 = vp.visible
        self.assertAlmostEqual(t0, expected[0], places=9)
        self.assertAlmostEqual(t1, expected[1], places=9)

    def test_zoom_in_around_middle(self):
        vp = make_viewport()
        vp.zoom(2, 5.0)
        self.assertVisible(vp, (2.5, 7.5))

    def test_zoom_in_anchored_at_start(self):
        vp = make_viewport()
        vp.zoom(2, 0.0)
        self.assertVisible(vp, (0.0, 5.0))

    def test_pan_clamped_at_end(self):
        vp = make_viewport()
        vp.zoom(2, 5.0)
        vp.pan(5.0)
        self.assertVisible(vp, (5.0, 10.0))

    def test_pan_clamped_at_start(self):
        vp = make_viewport()
        vp.zoom(2, 5.0)
        vp.pan(-5.0)
        self.assertVisible(vp, (0.0, 5.0))

    def test_cannot_zoom_out_past_full_range(self):
        vp = make_viewport()
        vp.zoom(0.5, 5.0)
        self.assertVisible(vp, (0.0, 10.0))

    def test_minimum_width_is_0_1_s(self):
        vp = make_viewport()
        vp.zoom(100, 5.0)  # 0.1 s wide, at the limit
        self.assertVisible(vp, (4.95, 5.05))
        vp.zoom(2, 5.0)  # would be 0.05 s, clamped back to 0.1 s
        self.assertVisible(vp, (4.95, 5.05))

    def test_double_click_resets(self):
        vp = make_viewport()
        vp.zoom(2, 5.0)
        vp.reset()
        self.assertVisible(vp, (0.0, 10.0))

    def test_short_recording_minimum_is_duration(self):
        vp = make_viewport(0.05)
        vp.zoom(10, 0.02)
        self.assertVisible(vp, (0.0, 0.05))


class CoordinateTest(unittest.TestCase):
    def test_time_round_trip(self):
        vp = make_viewport()
        vp.zoom(2, 5.0)
        self.assertAlmostEqual(vp.x_to_time(vp.time_to_x(6.0)), 6.0)

    def test_pitch_top_is_high_and_round_trips(self):
        vp = make_viewport()
        self.assertAlmostEqual(vp.pitch_to_y(72), 0.0)
        self.assertAlmostEqual(vp.pitch_to_y(48), 400.0)
        self.assertAlmostEqual(vp.y_to_pitch(vp.pitch_to_y(60.0)), 60.0)


class HoverInfoTest(unittest.TestCase):
    def setUp(self):
        self.vp = make_viewport()

    def test_voiced_a4_sharp_twelve_cents(self):
        curve = PitchCurve([PitchFrame(1.234, 443.1, 6912.0, 0.9, True)], 0.01)
        self.assertEqual(self.vp.hover_info(curve, 1.234), "1.234 s　A4 +12¢　443.1 Hz")

    def test_voiced_exact_c4(self):
        curve = PitchCurve([PitchFrame(2.0, 261.63, 6000.0, 0.9, True)], 0.01)
        self.assertEqual(self.vp.hover_info(curve, 2.0), "2.000 s　C4 +0¢　261.6 Hz")

    def test_unvoiced(self):
        curve = PitchCurve([PitchFrame(3.5, None, None, 0.1, False)], 0.01)
        self.assertEqual(self.vp.hover_info(curve, 3.5), "3.500 s　無聲")

    def test_picks_nearest_frame(self):
        curve = PitchCurve(
            [PitchFrame(1.00, 440.0, 6900.0, 0.9, True), PitchFrame(1.02, None, None, 0.1, False)],
            0.01,
        )
        self.assertEqual(self.vp.hover_info(curve, 1.019), "1.020 s　無聲")

    def test_empty_curve(self):
        self.assertEqual(self.vp.hover_info(PitchCurve([], 0.01), 1.0), "")


if __name__ == "__main__":
    unittest.main()
