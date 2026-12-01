"""Tests for timbre analysis, cloning, and the voice gate.

Fixtures are synthetic but voice-like: a harmonic stack with a
formant-shaped envelope and amplitude modulation, standing in for
a spoken reference. Real-voice numbers come from the release's
verification pass over Aries's own recordings, not from these
fixtures.
"""

import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from spoken_song import dsp
from spoken_song.timbre import (NotAVoiceError, SpectralVoiceAnalyzer,
                                VoiceTimbreCloner, voice_likeness)

RATE = 22050


def synth_voice(seconds=1.0, f0=120.0, formants=(700, 1200, 2500),
                seed=0):
    """A voice-like harmonic signal with formant peaks.

    Per-harmonic gains (including formant shaping) are computed once,
    not per sample: the fixture generator must stay cheap, since the
    suite itself is the thing being timed.
    """
    import random
    rng = random.Random(seed)
    n = int(seconds * RATE)
    gains = []
    for h in range(1, 25):
        freq = f0 * h
        if freq > 5000:
            break
        gain = 1.0 / h
        for f in formants:
            gain += 0.8 * math.exp(-((freq - f) / 180.0) ** 2)
        gains.append((freq, gain, rng.random() * 0.1))
    samples = []
    for t in range(n):
        time = t / RATE
        # Slow amplitude modulation, like speech syllables.
        amp = 0.6 + 0.4 * math.sin(2 * math.pi * 3.0 * time)
        value = 0.0
        for freq, gain, phase in gains:
            value += gain * math.sin(2 * math.pi * freq * time + phase)
        samples.append(amp * value * 0.2)
    return samples


def synth_tone(freq=440.0, seconds=1.0):
    return [math.sin(2 * math.pi * freq * t / RATE)
            for t in range(int(seconds * RATE))]


def synth_noise(seconds=1.0, seed=1):
    import random
    rng = random.Random(seed)
    return [rng.uniform(-1, 1) for _ in range(int(seconds * RATE))]


class TestVoiceLikeness(unittest.TestCase):
    def test_voice_like_passes(self):
        score, _ = voice_likeness(synth_voice(), RATE)
        self.assertGreaterEqual(score, 0.5)

    def test_pure_tone_rejected(self):
        score, _ = voice_likeness(synth_tone(), RATE)
        self.assertLess(score, 0.5)

    def test_white_noise_rejected(self):
        score, _ = voice_likeness(synth_noise(), RATE)
        self.assertLess(score, 0.5)


class TestAnalyzer(unittest.TestCase):
    def test_signature_stability(self):
        ref = synth_voice()
        analyzer = SpectralVoiceAnalyzer()
        sig_a = analyzer.analyze(ref, RATE)
        sig_b = analyzer.analyze(ref, RATE)
        self.assertEqual(sig_a["envelope"], sig_b["envelope"])
        self.assertEqual(sig_a["formants"], sig_b["formants"])

    def test_different_reference_different_signature(self):
        analyzer = SpectralVoiceAnalyzer()
        sig_a = analyzer.analyze(synth_voice(formants=(700, 1200, 2500)),
                                 RATE)
        sig_b = analyzer.analyze(synth_voice(formants=(400, 900, 2200)),
                                 RATE)
        dist = dsp.log_spectral_distance(sig_a["envelope"],
                                         sig_b["envelope"])
        self.assertGreater(dist, 0.05)

    def test_non_voice_reference_rejected(self):
        analyzer = SpectralVoiceAnalyzer()
        with self.assertRaises(NotAVoiceError):
            analyzer.analyze(synth_tone(), RATE)
        with self.assertRaises(NotAVoiceError):
            analyzer.analyze(synth_noise(), RATE)

    def test_formants_in_speech_band(self):
        sig = SpectralVoiceAnalyzer().analyze(synth_voice(), RATE)
        self.assertTrue(sig["formants"])
        for freq, _mag in sig["formants"]:
            self.assertGreaterEqual(freq, 150)
            self.assertLessEqual(freq, 4000)


class TestCloner(unittest.TestCase):
    def test_morphing_moves_toward_reference(self):
        analyzer = SpectralVoiceAnalyzer()
        ref = synth_voice(formants=(500, 1000, 2400))
        target = synth_voice(f0=150.0, formants=(900, 1600, 3000))
        sig = analyzer.analyze(ref, RATE)
        cloner = VoiceTimbreCloner(sig, morph_strength=0.7)
        _out, report = cloner.morph(target, RATE)
        self.assertLess(report["spectral_distance_after"],
                        report["spectral_distance_before"])

    def test_morphing_preserves_length(self):
        analyzer = SpectralVoiceAnalyzer()
        sig = analyzer.analyze(synth_voice(), RATE)
        target = synth_voice(f0=150.0)
        out, _ = VoiceTimbreCloner(sig).morph(target, RATE)
        self.assertEqual(len(out), len(target))


if __name__ == "__main__":
    unittest.main()
