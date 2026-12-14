import unittest
from pathlib import Path

CORE_DIR = Path(__file__).resolve().parent.parent / "voice2midi" / "core"
FORBIDDEN = ("import os", "from os", "pathlib", "soundfile", "open(")


class CorePurityTest(unittest.TestCase):
    def test_core_has_no_file_io(self):
        sources = sorted(CORE_DIR.glob("*.py"))
        self.assertTrue(sources)
        for source in sources:
            text = source.read_text(encoding="utf-8")
            for token in FORBIDDEN:
                with self.subTest(file=source.name, token=token):
                    self.assertNotIn(token, text)


if __name__ == "__main__":
    unittest.main()
