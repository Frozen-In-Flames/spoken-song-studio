"""Tests for the pure-Python DSP core."""

import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from spoken_song import dsp


def sine(freq, seconds, rate=22050, phase=0.0):
    return [math.sin(2 * math.pi * freq * t / rate + phase)
            for t in range(int(seconds * rate))]


class TestFft(unittest.TestCase):
    def test_fft_of_sine_has_one_peak(self):
        samples = sine(440, 0.1)
        spec = dsp.fft(samples[:1024])
        mags = [abs(b) for b in spec]
        peak = max(range(len(mags)), key=lambda i: mags[i])
        freq = peak * 22050 / 1024
        self.assertAlmostEqual(freq, 440, delta=25)

    def test_fft_ifft_round_trip(self):
        samples = sine(440, 0.1)[:512]
        back = [v.real for v in dsp.ifft(dsp.fft(samples))]
        err = max(abs(a - b) for a, b in zip(samples, back))
        self.assertLess(err, 1e-9)


class TestStft(unittest.TestCase):
    def test_round_trip_reconstruction_error(self):
        # A mixed tone: reconstruction error over the middle 80% of
        # the signal must stay below 2% RMS.
        rate = 22050
        samples = [sine(220, 0.5, rate)[i] * 0.6
                   + sine(440, 0.5, rate)[i] * 0.4
                   for i in range(int(0.5 * rate))]
        frames = dsp.stft(samples)
        back = dsp.istft(frames, expected_length=len(samples))
        lo = len(samples) // 10
        hi = len(samples) - lo
        err = math.sqrt(sum((a - b) ** 2 for a, b in
                            zip(samples[lo:hi], back[lo:hi]))
                        / (hi - lo))
        level = math.sqrt(sum(s * s for s in samples[lo:hi]) / (hi - lo))
        self.assertLess(err / level, 0.02)

    def test_stft_frame_count(self):
        samples = sine(440, 1.0)
        frames = dsp.stft(samples, 2048, 512)
        expected = (len(samples) - 2048) // 512 + 1
        self.assertEqual(len(frames), expected)
        self.assertEqual(len(frames[0]), 1025)


class TestWav(unittest.TestCase):
    def test_write_read_round_trip(self):
        import tempfile
        samples = sine(440, 0.2)
        with tempfile.NamedTemporaryFile(suffix=".wav",
                                        delete=False) as tmp:
            path = tmp.name
        try:
            dsp.write_wav_mono(path, samples, 22050)
            back, rate = dsp.read_wav_mono(path)
            self.assertEqual(rate, 22050)
            self.assertEqual(len(back), len(samples))
            err = max(abs(a - b) for a, b in zip(samples, back))
            self.assertLess(err, 1e-3)
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()
