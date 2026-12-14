import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Blocks PySide6 for this process only, so the missing-dependency path is tested
# the same way whether or not Qt is installed on this machine.
BLOCK_PYSIDE6_AND_LAUNCH = (
    "import sys; sys.modules['PySide6'] = None\n"
    "from voice2midi.gui.app import main\n"
    "sys.exit(main())\n"
)


class GuiLaunchTest(unittest.TestCase):
    def test_missing_pyside6_message(self):
        env = dict(os.environ, PYTHONPATH=str(ROOT))
        result = subprocess.run(
            [sys.executable, "-c", BLOCK_PYSIDE6_AND_LAUNCH],
            capture_output=True, text=True, encoding="utf-8", env=env,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("error: PySide6 is not installed; run: pip install -e .[gui]", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_gui_package_import_does_not_need_pyside6(self):
        env = dict(os.environ, PYTHONPATH=str(ROOT))
        code = "import sys; sys.modules['PySide6'] = None; import voice2midi.gui; print('ok')"
        result = subprocess.run(
            [sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8", env=env,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "ok")


if __name__ == "__main__":
    unittest.main()
