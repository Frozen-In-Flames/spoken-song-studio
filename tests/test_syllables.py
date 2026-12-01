"""Tests for syllabification (port of the Spoken Melody Export logic)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from spoken_song.syllables import (syllables_of_line, syllables_of_word,
                                  syllables_of_lyrics)


class TestSyllables(unittest.TestCase):
    def test_short_words_are_one_syllable(self):
        self.assertEqual(syllables_of_word("the"), ["the"])
        self.assertEqual(syllables_of_word("fire"), ["fire"])

    def test_vowel_groups_split(self):
        self.assertEqual(syllables_of_word("melody"),
                         ["me", "lo", "dy"])
        self.assertEqual(syllables_of_word("spoken"), ["spo", "ken"])

    def test_trailing_silent_e(self):
        self.assertEqual(syllables_of_word("stone"), ["stone"])

    def test_line_and_lyrics(self):
        self.assertEqual(syllables_of_line("rise up now"),
                         ["rise", "up", "now"])
        self.assertEqual(len(syllables_of_lyrics("rise up\nstand tall")),
                         4)

    def test_empty_input(self):
        self.assertEqual(syllables_of_word(""), [])
        self.assertEqual(syllables_of_lyrics(""), [])


if __name__ == "__main__":
    unittest.main()
