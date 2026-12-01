"""Tests for the genre engine, the MIDI composer, and the golden file."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from spoken_song import midi
from spoken_song.compose import compose_song
from spoken_song.emotion import get_emotion
from spoken_song.genre import (PROFILE_COUNT, get_genre, list_genres)

LYRICS = "Rise up now\nstand tall in the fire"


class TestGenres(unittest.TestCase):
    def test_twelve_profiles_shipped(self):
        self.assertEqual(PROFILE_COUNT, 12)
        self.assertEqual(len(list_genres()), 12)

    def test_named_six_present(self):
        for name in ("Trap", "Synthwave", "Cyberpunk", "Jazz", "Folk",
                     "Metal"):
            self.assertIsNotNone(get_genre(name))

    def test_every_profile_generates_parseable_midi(self):
        emotion = get_emotion("triumphant")
        for profile in list_genres():
            song = compose_song(LYRICS, profile, emotion)
            data = midi.write_midi_bytes(song["tracks"])
            parsed = midi.parse_midi(data)
            self.assertEqual(parsed["tracks"], 5)
            note_ons = [e for e in parsed["events"]
                        if e["type"] == "note_on"]
            self.assertGreater(len(note_ons), 10,
                               "profile %s made no notes" % profile.name)
            tempos = [e for e in parsed["events"] if e["type"] == "tempo"]
            self.assertEqual(len(tempos), 1)
            self.assertAlmostEqual(tempos[0]["bpm"], song["bpm"], delta=1)

    def test_tempo_clamped_to_profile(self):
        # The profile clamps the requested tempo into its range;
        # the emotion factor then applies on top of the clamped
        # value, so the final bpm can sit below the profile min.
        profile = get_genre("folk")
        emotion = get_emotion("tender")
        for requested in (200, 10):
            song = compose_song(LYRICS, profile, emotion, tempo=requested)
            expected = int(round(profile.tempo(requested)
                                 * emotion["tempo_factor"]))
            self.assertEqual(song["bpm"], expected)


class TestCompose(unittest.TestCase):
    def test_melody_note_per_syllable(self):
        song = compose_song(LYRICS, get_genre("trap"),
                            get_emotion("triumphant"))
        self.assertEqual(len(song["melody"]), len(song["syllables"]))
        self.assertEqual(len(song["harmony"]),
                         2 * len(song["melody"]))

    def test_deterministic(self):
        kwargs = dict(lyrics=LYRICS, profile=get_genre("trap"),
                      emotion=get_emotion("triumphant"), tempo=120)
        a = compose_song(**kwargs)
        b = compose_song(**kwargs)
        self.assertEqual([n["pitch"] for n in a["melody"]],
                         [n["pitch"] for n in b["melody"]])

    def test_empty_lyrics_rejected(self):
        with self.assertRaises(ValueError):
            compose_song("   ", get_genre("trap"),
                         get_emotion("triumphant"))

    def test_golden_file(self):
        song = compose_song(LYRICS, get_genre("trap"),
                            get_emotion("triumphant"), tempo=120)
        data = midi.write_midi_bytes(song["tracks"])
        golden_path = os.path.join(os.path.dirname(__file__),
                                   "golden_song.mid")
        with open(golden_path, "rb") as f:
            golden = f.read()
        self.assertEqual(data, golden)


if __name__ == "__main__":
    unittest.main()
