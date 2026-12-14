import unittest

import numpy as np

from voice2midi.core import mixdown


class MixdownTest(unittest.TestCase):
    def test_stereo_average(self):
        mono = mixdown(np.array([0.5, -0.5, 1.0, 0.0]), channels=2)
        np.testing.assert_allclose(mono, [0.0, 0.5])
        self.assertEqual(mono.dtype, np.float32)

    def test_mono_passthrough(self):
        samples = np.array([0.1, -0.2, 0.3], dtype=np.float32)
        np.testing.assert_array_equal(mixdown(samples, channels=1), samples)


if __name__ == "__main__":
    unittest.main()
