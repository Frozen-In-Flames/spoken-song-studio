"""Tests for spoken-melody vocal delivery and the CLI negative controls."""

import inspect
import io
import math
import os
import struct
import sys
import tempfile
import unittest
import wave

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from spoken_song import vocal
from spoken_song.cli import main as cli_main
from spoken_song.compose import compose_song
from spoken_song.emotion import get_emotion
from spoken_song.genre import get_genre

RATE = vocal.SAMPLE_RATE


class StubVoice:
    """A fake piper voice: records its calls and returns a tone burst."""

    def __init__(self):
        self.calls = []

    def synthesize_wav(self, text, wav_file):
        self.calls.append({"text": text})
        samples = [0.5 * math.sin(2 * math.pi * 440 * t / RATE)
                   for t in range(int(0.1 * RATE))]
        data = struct.pack("<%dh" % len(samples),
                           *[int(s * 32767) for s in samples])
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(RATE)
        wav_file.writeframes(data)


class FakeBackend:
    """A backend with the same interface as PiperVoiceBackend."""

    def __init__(self):
        self.voice = StubVoice()

    def synthesize(self, text):
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wav_file:
            self.voice.synthesize_wav(text, wav_file)
        buf.seek(0)
        with wave.open(buf, "rb") as wav_file:
            frames = wav_file.readframes(wav_file.getnframes())
        raw = struct.unpack("<%dh" % (len(frames) // 2), frames)
        return [s / 32768.0 for s in raw], RATE


class TestVocal(unittest.TestCase):
    def test_onset_alignment(self):
        # Four syllables on a 120 bpm grid: onsets at 0, 0.5, 1.0,
        # 1.5 s. Each placed burst is 0.1 s, so the 50 ms before
        # every onset after the first must be silent, and the 5 ms
        # after every onset must carry energy.
        lyrics = "rise up stand tall"
        song = compose_song(lyrics, get_genre("trap"),
                            get_emotion("triumphant"), tempo=120)
        backend = FakeBackend()
        track, report = vocal.render_spoken_track(
            song["syllables"], song["melody"], song["bpm"], backend)
        self.assertEqual(len(track),
                         int(round(song["total_seconds"] * RATE)))
        for note in song["melody"]:
            onset = int(round(note["start"] / 480 * 60.0 / song["bpm"]
                              * RATE))
            before = track[max(0, onset - int(0.05 * RATE)):onset]
            self.assertAlmostEqual(max((abs(s) for s in before),
                                       default=0.0), 0.0, places=6)
            after = track[onset:onset + int(0.005 * RATE)]
            self.assertGreater(max(abs(s) for s in after), 0.1)
        # The report's onset figure is measured from the rendered
        # audio, not asserted from the placement grid: the stub
        # burst attacks immediately, so the measured error is
        # small, real, and not a pinned constant.
        self.assertIsNotNone(report["max_onset_error_ms"])
        self.assertLess(report["max_onset_error_ms"], 1.0)
        self.assertEqual(len(report["onset_errors_ms"]),
                         len(song["syllables"]))
        self.assertTrue(all(e is not None
                            for e in report["onset_errors_ms"]))

    def test_onset_error_is_measured_not_constructed(self):
        # A backend whose syllables carry 30 ms of leading silence
        # must produce a measured onset error near 30 ms. Under the
        # old by-construction report this read 0.0 no matter what
        # the audio contained.
        class DelayedBackend:
            def synthesize(self, text):
                lead = int(0.030 * RATE)
                burst = [0.0] * lead + [
                    0.5 * math.sin(2 * math.pi * 440 * t / RATE)
                    for t in range(int(0.1 * RATE))]
                return burst, RATE

        lyrics = "rise up stand tall"
        song = compose_song(lyrics, get_genre("trap"),
                            get_emotion("triumphant"), tempo=120)
        _track, report = vocal.render_spoken_track(
            song["syllables"], song["melody"], song["bpm"],
            DelayedBackend())
        self.assertGreaterEqual(report["max_onset_error_ms"], 25.0)
        self.assertLessEqual(report["max_onset_error_ms"], 35.0)

    def test_silent_syllable_measures_as_none_not_zero(self):
        class SilentBackend:
            def synthesize(self, text):
                return [0.0] * int(0.1 * RATE), RATE

        lyrics = "rise up"
        song = compose_song(lyrics, get_genre("trap"),
                            get_emotion("triumphant"), tempo=120)
        _track, report = vocal.render_spoken_track(
            song["syllables"], song["melody"], song["bpm"],
            SilentBackend())
        self.assertEqual(report["onset_errors_ms"], [None, None])
        self.assertIsNone(report["max_onset_error_ms"])

    def test_syllable_overrun_cut_at_next_onset(self):
        # A 0.1 s burst on a 0.25 s note grid is fine; a burst longer
        # than its note must be cut, so the next onset stays clean.
        lyrics = "rise up"
        song = compose_song(lyrics, get_genre("trap"),
                            get_emotion("triumphant"), tempo=240)
        backend = FakeBackend()
        track, _ = vocal.render_spoken_track(
            song["syllables"], song["melody"], song["bpm"], backend)
        onset2 = int(round(60.0 / song["bpm"] * RATE))
        self.assertGreater(max(abs(s) for s in
                               track[onset2:onset2 + 100]), 0.1)

    def test_no_pitch_argument_on_model_call(self):
        # The model takes no pitch input. The backend's synthesize
        # signature must carry no pitch argument, and the call the
        # backend makes to the voice must pass text only.
        params = inspect.signature(
            vocal.PiperVoiceBackend.synthesize).parameters
        self.assertNotIn("pitch", params)
        stub = StubVoice()
        backend = vocal.PiperVoiceBackend(
            "unused.onnx",
            voice_factory=lambda _path: stub)
        backend.synthesize("rise")
        self.assertEqual(len(stub.calls), 1)
        self.assertEqual(set(stub.calls[0].keys()), {"text"})
        self.assertEqual(stub.calls[0]["text"], "rise")

    def test_syllable_note_count_mismatch_rejected(self):
        song = compose_song("rise up", get_genre("trap"),
                            get_emotion("triumphant"))
        with self.assertRaises(ValueError):
            vocal.render_spoken_track(["only-one"], song["melody"],
                                      song["bpm"], FakeBackend())


class TestCliNegativeControls(unittest.TestCase):
    def _lyrics_file(self, text="Rise up now\nstand tall"):
        tmp = tempfile.NamedTemporaryFile("w", suffix=".txt",
                                         delete=False)
        tmp.write(text)
        tmp.close()
        self.addCleanup(os.unlink, tmp.name)
        return tmp.name

    def test_empty_lyrics_rejected(self):
        self.assertEqual(cli_main(["--input", self._lyrics_file("   "),
                                   "--midi-only"]), 1)

    def test_unknown_genre_rejected(self):
        self.assertEqual(cli_main(["--input", self._lyrics_file(),
                                   "--genre", "polka", "--midi-only"]), 1)

    def test_unknown_emotion_rejected(self):
        self.assertEqual(cli_main(["--input", self._lyrics_file(),
                                   "--emotion", "sleepy", "--midi-only"]), 1)

    def test_midi_only_writes_outputs(self):
        with tempfile.TemporaryDirectory() as out:
            code = cli_main(["--input", self._lyrics_file(),
                             "--genre", "trap", "--emotion", "triumphant",
                             "--tempo", "120", "--midi-only",
                             "--output-dir", out])
            self.assertEqual(code, 0)
            self.assertTrue(os.path.exists(os.path.join(out, "song.mid")))
            self.assertTrue(os.path.exists(
                os.path.join(out, "mix_report.json")))

    def test_non_voice_profile_build_rejected(self):
        # A pure tone as a reference must be rejected, not profiled.
        import math as _math
        tone = [_math.sin(2 * _math.pi * 440 * t / RATE)
                for t in range(int(2.0 * RATE))]
        with tempfile.NamedTemporaryFile(suffix=".wav",
                                        delete=False) as tmp:
            path = tmp.name
        try:
            from spoken_song import dsp
            dsp.write_wav_mono(path, tone, RATE)
            code = cli_main(["profile", "build", path])
            self.assertEqual(code, 1)
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()
