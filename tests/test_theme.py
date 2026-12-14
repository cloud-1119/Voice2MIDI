import re
import unittest

from voice2midi.gui.theme import PALETTE, stylesheet

HEX = re.compile(r"#[0-9A-Fa-f]{6}\b")

EXPECTED = {
    "matte_black": "#1A1A1A",
    "slate_gray": "#333D42",
    "forest_green": "#1E352F",
    "mossy_sage": "#3A5040",
    "muted_teal": "#4A6B6C",
    "smoky_blue": "#5C7A89",
    "dusty_turquoise": "#83A6A5",
    "tundra_green": "#A3B19B",
    "cool_gray": "#D0D7D7",
    "arctic_white": "#F4F7F6",
}


class ThemeTest(unittest.TestCase):
    def test_palette_matches_requested_colours(self):
        self.assertEqual(PALETTE, EXPECTED)

    def test_stylesheet_uses_only_palette_colours(self):
        used = {m.upper() for m in HEX.findall(stylesheet())}
        allowed = {v.upper() for v in PALETTE.values()}
        self.assertTrue(used <= allowed, f"colours outside the palette: {used - allowed}")

    def test_every_palette_colour_appears(self):
        text = stylesheet().upper()
        for name, value in PALETTE.items():
            with self.subTest(colour=name):
                self.assertIn(value, text)


if __name__ == "__main__":
    unittest.main()
