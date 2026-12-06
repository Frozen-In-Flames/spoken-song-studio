"""Tests for the arrangement renderer and the mixed song.

The defect these guard: the studio's deliverable was a vocal WAV
plus a MIDI file, so the composed arrangement was never rendered
or heard, and no mixed song existed to measure anything on. The
arrangement renderer turns the composed note lists into audio on
the vocal's grid, and mix_song sums the two into one track.
"""

import io
import math
import os
import struct
import sys
import unittest
import wave

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from spoken_song import vocal
from spoken_song.arrangement import mix_song, render_arrangement
from spoken_song.compose import compose_song
from spoken_song.emotion import get_emotion
from spoken_song.genre import get_genre

RATE = vocal.SAMPLE_RATE


def _song():
    return compose_song("Rise up now\nstand tall in the fire",
                        get_genre("trap"), get_emotion("triumphant"),
                        tempo=120)


class ToneBackend:
    def synthesize(self, text):
        samples = [0.5 * math.sin(2 * math.pi * 440 * t / RATE)
                   for t in range(int(0.1 * RATE))]
        return samples, RATE


class TestArrangement(unittest.TestCase):
    def test_arrangement_matches_grid_length_and_is_audible(self):
        song = _song()
        arrangement = render_arrangement(song, RATE)
        expected = int(math.ceil(song["total_seconds"] * RATE))
        self.assertEqual(len(arrangement), expected)
        self.assertGreater(max(abs(s) for s in arrangement), 0.1)

    def test_arrangement_has_energy_at_first_melody_onset(self):
        song = _song()
        arrangement = render_arrangement(song, RATE)
        first = song["melody"][0]
        onset = int(round(first["start"] / 480 * 60.0 / song["bpm"]
                          * RATE))
        window = arrangement[onset:onset + int(0.05 * RATE)]
        self.assertGreater(max(abs(s) for s in window), 0.05)

    def test_mixed_song_combines_vocal_and_arrangement(self):
        song = _song()
        lead, report = vocal.render_spoken_track(
            song["syllables"], song["melody"], song["bpm"],
            ToneBackend())
        arrangement = render_arrangement(song, RATE)
        mixed = mix_song(lead, arrangement)
        self.assertEqual(len(mixed),
                         max(len(lead), len(arrangement)))
        self.assertLessEqual(max(abs(s) for s in mixed), 0.95)
        # Energy exists where only the arrangement plays (the tail
        # of the last bar, after the final syllable's burst ends).
        tail = mixed[int(0.9 * len(mixed)):]
        self.assertGreater(max(abs(s) for s in tail), 0.01)
        # And the vocal's measured onset report survives to be
        # quoted by the mix report.
        self.assertIsNotNone(report["max_onset_error_ms"])


if __name__ == "__main__":
    unittest.main()
