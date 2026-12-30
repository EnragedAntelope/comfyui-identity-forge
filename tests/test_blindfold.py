"""2.9.0: a blindfolded costume voices no eye colour, shape or eye makeup."""
import re
import unittest

from nodes.identity_forge_cosplayer import _LOOK_MAIN
from tests.preview_cosplayer import render

_EYE_WORDS = re.compile(r"\beyes\b|eyeshadow|eyeliner|\bliner\b|mascara|lashes", re.I)


class BlindfoldTests(unittest.TestCase):
    def test_blindfolded_entries_voice_no_eyes(self):
        for name in ("2B", "Gojo Satoru", "Kenshi"):
            for level in ("Costume only", "Full character"):
                for seed in range(6):
                    prose, _ = render(name, "", level, seed, look=_LOOK_MAIN)
                    # The costume itself says "over the eyes"; drop it before checking.
                    person = re.split(r"\bwears\b", prose)[0]
                    self.assertNotRegex(person, _EYE_WORDS, f"{name} {level} {seed}")

    def test_an_unblindfolded_look_of_a_blindfolded_entry_voices_eyes(self):
        prose, _ = render("Gojo Satoru", "", "Full character", 0, look="Student years")
        self.assertRegex(prose, r"sky blue eyes")

    def test_an_unblindfolded_entry_still_voices_eyes(self):
        prose, _ = render("Ryu", "", "Full character", 0)
        self.assertRegex(prose, r"\beyes\b")


if __name__ == "__main__":
    unittest.main()
