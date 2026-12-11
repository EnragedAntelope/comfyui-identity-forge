"""2.9.0: a blindfolded costume voices no eye colour, shape or eye makeup."""
import re
import unittest

from tests.preview_cosplayer import render

_EYE_WORDS = re.compile(r"\beyes\b|eyeshadow|eyeliner|\bliner\b|mascara|lashes", re.I)


class BlindfoldTests(unittest.TestCase):
    def test_blindfolded_entries_voice_no_eyes(self):
        for name in ("2B", "Gojo Satoru", "Kenshi"):
            for level in ("Costume only", "Full character"):
                for seed in range(6):
                    prose, _ = render(name, "", level, seed)
                    # The costume itself says "over the eyes"; drop it before checking.
                    person = re.split(r"\bwears\b", prose)[0]
                    self.assertNotRegex(person, _EYE_WORDS, f"{name} {level} {seed}")

    def test_an_unblindfolded_entry_still_voices_eyes(self):
        prose, _ = render("Ryu", "", "Full character", 0)
        self.assertRegex(prose, r"\beyes\b")


if __name__ == "__main__":
    unittest.main()
