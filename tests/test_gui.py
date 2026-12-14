import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    import PySide6  # noqa: F401
except ImportError:
    raise unittest.SkipTest("PySide6 is not installed; install with: pip install -e .[gui]")

import numpy as np
import soundfile
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from midi_reader import notes_of, read_midi
from voice2midi.gui.preview import MARGIN_LEFT
from voice2midi.gui.theme import PALETTE
from voice2midi.gui.window import PARAMS_CHANGED_HINT, MainWindow

ROOT = Path(__file__).resolve().parent.parent
SR = 44100
WAIT_S = 60


def _app() -> QApplication:
    return QApplication.instance() or QApplication([])


def write_tone(path: Path, freq_hz: float | None, seconds: float = 0.5) -> None:
    t = np.arange(int(seconds * SR)) / SR
    y = np.zeros_like(t) if freq_hz is None else 0.5 * np.sin(2 * np.pi * freq_hz * t)
    soundfile.write(path, y.astype(np.float32), SR)


class GuiTestCase(unittest.TestCase):
    def setUp(self):
        self.app = _app()
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.window = MainWindow()
        self.window.resize(1100, 680)

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()
        self._tmp.cleanup()

    def wait_until_idle(self):
        end = time.time() + WAIT_S
        while self.window.is_busy():
            if time.time() > end:
                self.fail("conversion did not finish in time")
            self.app.processEvents()
            time.sleep(0.01)

    def convert_tone(self, name="take1.wav", freq=440.0):
        write_tone(self.tmp / name, freq)
        self.window.set_input_path(self.tmp / name)
        self.window.start_conversion()
        self.wait_until_idle()


class WindowLayoutTest(GuiTestCase):
    def test_defaults_on_startup(self):  # 2.1
        w = self.window
        self.assertEqual(w.fmin_spin.value(), 65)
        self.assertEqual(w.fmax_spin.value(), 1000)
        self.assertEqual(w.threshold_spin.value(), 0.5)
        self.assertEqual(w.split_spin.value(), 50)
        self.assertEqual(w.min_note_spin.value(), 60)
        self.assertFalse(w.bend_check.isChecked())
        self.assertEqual(w.bend_spin.value(), 2)
        self.assertFalse(w.bend_spin.isEnabled())

    def test_bend_range_follows_checkbox(self):  # 2.1
        self.window.bend_check.setChecked(True)
        self.assertTrue(self.window.bend_spin.isEnabled())
        self.window.bend_check.setChecked(False)
        self.assertFalse(self.window.bend_spin.isEnabled())

    def test_buttons_initially_disabled(self):  # 2.1
        self.assertFalse(self.window.convert_button.isEnabled())
        self.assertFalse(self.window.save_button.isEnabled())

    def test_out_of_range_values_are_clamped(self):  # 2.1: inputs refuse out-of-range values
        self.window.threshold_spin.setValue(3.0)
        self.assertEqual(self.window.threshold_spin.value(), 1.0)
        self.window.bend_check.setChecked(True)
        self.window.bend_spin.setValue(30)
        self.assertEqual(self.window.bend_spin.value(), 24)


class ConversionTest(GuiTestCase):
    def test_convert_tone(self):  # 2.2
        write_tone(self.tmp / "take1.wav", 440.0)
        self.window.set_input_path(self.tmp / "take1.wav")
        self.window.start_conversion()
        self.assertFalse(self.window.convert_button.isEnabled())
        self.assertFalse(self.window.save_button.isEnabled())
        self.wait_until_idle()
        self.assertEqual({n.pitch for n in self.window._result.notes}, {69})
        self.assertTrue(self.window.save_button.isEnabled())

    def test_convert_silence(self):  # 2.2
        write_tone(self.tmp / "quiet.wav", None)
        self.window.set_input_path(self.tmp / "quiet.wav")
        self.window.start_conversion()
        self.wait_until_idle()
        status = self.window.status_text()
        self.assertIn("音符數：0", status)
        self.assertIn("警告", status)
        self.assertTrue(self.window.save_button.isEnabled())

    def test_params_changed_hint(self):  # 2.2
        self.convert_tone()
        self.window.split_spin.setValue(80)
        self.assertIn(PARAMS_CHANGED_HINT, self.window.status_text())
        self.assertIsNotNone(self.window._result)
        self.assertTrue(self.window.preview.has_result())


class PreviewTest(GuiTestCase):
    def test_preview_interaction(self):  # 2.3
        self.convert_tone()
        preview = self.window.preview
        preview.resize(800, 400)
        full = preview.visible_range()
        self.assertEqual(full[0], 0.0)
        span = full[1] - full[0]

        wheel = QWheelEvent(
            QPointF(MARGIN_LEFT + 200, 100), QPointF(MARGIN_LEFT + 200, 100),
            QPoint(0, 0), QPoint(0, 120),
            Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
            Qt.ScrollPhase.NoScrollPhase, False,
        )
        QApplication.sendEvent(preview, wheel)
        t0, t1 = preview.visible_range()
        self.assertAlmostEqual(t1 - t0, span / 2, places=6)

        QTest.mouseDClick(preview, Qt.MouseButton.LeftButton, pos=QPoint(300, 200))
        self.assertEqual(preview.visible_range(), full)

    def test_preview_renders_palette_colours(self):  # 2.3
        self.convert_tone()
        self.window.preview.resize(800, 400)
        image = self.window.preview.grab().toImage()
        seen = set()
        for x in range(0, image.width(), 3):
            for y in range(0, image.height(), 3):
                c = image.pixelColor(x, y)
                seen.add((c.red(), c.green(), c.blue()))
        for name in ("tundra_green", "dusty_turquoise"):
            rgb = tuple(int(PALETTE[name][i:i + 2], 16) for i in (1, 3, 5))
            with self.subTest(colour=name):
                self.assertIn(rgb, seen)


class ErrorHandlingTest(GuiTestCase):
    def test_inverted_pitch_keeps_preview(self):  # 2.4
        self.convert_tone()
        before = self.window._result
        self.window.fmin_spin.setValue(1000)
        self.window.fmax_spin.setValue(500)
        self.window.start_conversion()
        self.wait_until_idle()
        self.assertIn("fmin", self.window.status_text())
        self.assertIs(self.window._result, before)
        self.assertTrue(self.window.preview.has_result())

    def test_undecodable_file(self):  # 2.4
        (self.tmp / "bad.wav").write_text("this is not audio", encoding="utf-8")
        self.window.set_input_path(self.tmp / "bad.wav")
        self.window.start_conversion()
        self.wait_until_idle()
        self.assertIn("無法解碼音檔：bad.wav", self.window.status_text())

    def test_missing_output_dir(self):  # 2.4
        self.convert_tone()
        self.window.set_output_dir(self.tmp / "nope")
        self.window.save()
        self.assertIn("輸出資料夾不存在", self.window.status_text())


class SaveTest(GuiTestCase):
    def test_save_matches_cli(self):  # 2.5
        self.convert_tone()
        out_gui = self.tmp / "gui"
        out_cli = self.tmp / "cli"
        out_gui.mkdir()
        out_cli.mkdir()
        self.window.set_output_dir(out_gui)
        self.window.save()
        self.assertIn("已儲存", self.window.status_text())

        env = dict(os.environ, PYTHONPATH=str(ROOT), PYTHONIOENCODING="utf-8")
        subprocess.run(
            [sys.executable, "-m", "voice2midi", str(self.tmp / "take1.wav"), "-o", str(out_cli)],
            check=True, capture_output=True, env=env,
        )
        for ext in ("mid", "csv", "png"):
            with self.subTest(ext=ext):
                self.assertEqual((out_gui / f"take1.{ext}").read_bytes(),
                                 (out_cli / f"take1.{ext}").read_bytes())
        self.assertEqual({n[1] for n in notes_of(read_midi((out_gui / "take1.mid").read_bytes()))}, {69})

    def test_cancel_overwrite(self):  # 2.5
        self.convert_tone()
        out = self.tmp / "out"
        out.mkdir()
        (out / "take1.mid").write_bytes(b"old")
        self.window.set_output_dir(out)
        with mock.patch("voice2midi.gui.window.QMessageBox.question",
                        return_value=QMessageBox.StandardButton.No):
            self.window.save()
        self.assertEqual((out / "take1.mid").read_bytes(), b"old")
        self.assertFalse((out / "take1.csv").exists())
        self.assertFalse((out / "take1.png").exists())

    def test_locked_output(self):  # 2.5
        self.convert_tone()
        out = self.tmp / "out"
        out.mkdir()
        (out / "take1.mid").write_bytes(b"previous")
        (out / "take1.csv").mkdir()
        self.window.set_output_dir(out)
        with mock.patch("voice2midi.gui.window.QMessageBox.question",
                        return_value=QMessageBox.StandardButton.Yes):
            self.window.save()
        self.assertIn("無法寫入：take1.csv", self.window.status_text())
        self.assertEqual((out / "take1.mid").read_bytes(), b"previous")
        self.assertEqual(list(out.glob("*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
