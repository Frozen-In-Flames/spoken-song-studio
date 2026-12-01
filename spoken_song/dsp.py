"""Pure-Python DSP: radix-2 FFT, STFT / ISTFT, WAV helpers.

Stdlib only, matching the source design's zero-dependency constraint.
No NumPy, no SciPy: the FFT is an iterative radix-2 Cooley-Tukey
implementation and the STFT uses a Hann window with overlap-add
resynthesis. The cost of pure Python is measured and reported at
release time; it is not hidden.
"""

import math
import struct
import wave

# ---------------------------------------------------------------- FFT


def fft(values):
    """Iterative radix-2 FFT. Input length must be a power of two."""
    n = len(values)
    if n & (n - 1):
        raise ValueError("fft length must be a power of two, got %d" % n)
    out = [complex(v) for v in values]
    j = 0
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j ^= bit
        if i < j:
            out[i], out[j] = out[j], out[i]
    length = 2
    while length <= n:
        angle = -2.0 * math.pi / length
        wlen = complex(math.cos(angle), math.sin(angle))
        for i in range(0, n, length):
            w = 1 + 0j
            half = length // 2
            for k in range(half):
                u = out[i + k]
                v = out[i + k + half] * w
                out[i + k] = u + v
                out[i + k + half] = u - v
                w *= wlen
        length <<= 1
    return out


def ifft(values):
    """Inverse FFT via conjugation."""
    n = len(values)
    conj = fft([v.conjugate() for v in values])
    return [v.conjugate() / n for v in conj]


def hann_window(size):
    """Hann window of the given size."""
    if size == 1:
        return [1.0]
    return [0.5 - 0.5 * math.cos(2.0 * math.pi * i / (size - 1))
            for i in range(size)]


# ---------------------------------------------------------------- STFT


def stft(samples, frame_size=2048, hop=512):
    """Short-time Fourier transform.

    Returns a list of frames; each frame is a list of complex bins of
    length frame_size // 2 + 1 (the non-redundant half spectrum).
    Short inputs are zero-padded to at least one frame.
    """
    window = hann_window(frame_size)
    half = frame_size // 2 + 1
    frames = []
    if len(samples) < frame_size:
        samples = list(samples) + [0.0] * (frame_size - len(samples))
    pos = 0
    while pos + frame_size <= len(samples):
        frame = [samples[pos + i] * window[i] for i in range(frame_size)]
        full = fft(frame)
        frames.append(full[:half])
        pos += hop
    if not frames:
        frame = [samples[i] * window[i] if i < len(samples) else 0.0
                 for i in range(frame_size)]
        frames.append(fft(frame)[:half])
    return frames


def istft(frames, frame_size=2048, hop=512, expected_length=None):
    """Inverse STFT by overlap-add with squared-window normalisation."""
    window = hann_window(frame_size)
    total = (len(frames) - 1) * hop + frame_size
    out = [0.0] * total
    norm = [0.0] * total
    for fi, frame in enumerate(frames):
        full = [0j] * frame_size
        half = len(frame)
        for i in range(half):
            full[i] = frame[i]
        for i in range(1, frame_size // 2):
            full[frame_size - i] = frame[i].conjugate()
        time = ifft(full)
        start = fi * hop
        for i in range(frame_size):
            out[start + i] += time[i].real * window[i]
            norm[start + i] += window[i] * window[i]
    for i in range(total):
        if norm[i] > 1e-8:
            out[i] /= norm[i]
    if expected_length is not None:
        out = out[:expected_length]
        if len(out) < expected_length:
            out += [0.0] * (expected_length - len(out))
    return out


def magnitude_spectrum(frame):
    """Magnitudes of one STFT frame."""
    return [abs(b) for b in frame]


def log_spectral_distance(mag_a, mag_b):
    """Mean absolute log-magnitude difference between two spectra."""
    if len(mag_a) != len(mag_b):
        raise ValueError("spectra must be the same length")
    total = 0.0
    for a, b in zip(mag_a, mag_b):
        total += abs(math.log(a + 1e-6) - math.log(b + 1e-6))
    return total / len(mag_a)


# ---------------------------------------------------------------- WAV


def read_wav_mono(path):
    """Read a WAV file as (samples, sample_rate); mono float samples.

    Multi-channel files are mixed to mono. 8/16/24/32-bit PCM
    supported. Raises ValueError on anything else.
    """
    with wave.open(str(path), "rb") as wav:
        channels = wav.getnchannels()
        width = wav.getsampwidth()
        rate = wav.getframerate()
        frames = wav.readframes(wav.getnframes())
    if width == 1:
        raw = [b - 128 for b in frames]
        scale = 128.0
    elif width == 2:
        raw = list(struct.unpack("<%dh" % (len(frames) // 2), frames))
        scale = 32768.0
    elif width == 3:
        raw = []
        for i in range(0, len(frames), 3):
            val = frames[i] | (frames[i + 1] << 8) | (frames[i + 2] << 16)
            if val & 0x800000:
                val -= 0x1000000
            raw.append(val)
        scale = 8388608.0
    elif width == 4:
        raw = list(struct.unpack("<%di" % (len(frames) // 4), frames))
        scale = 2147483648.0
    else:
        raise ValueError("unsupported sample width %d" % width)
    samples = []
    for i in range(0, len(raw), channels):
        samples.append(sum(raw[i:i + channels]) / (channels * scale))
    return samples, rate


def write_wav_mono(path, samples, sample_rate):
    """Write mono float samples as 16-bit PCM WAV."""
    clipped = [max(-1.0, min(1.0, s)) for s in samples]
    data = struct.pack("<%dh" % len(clipped),
                       *[int(s * 32767) for s in clipped])
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(data)


def rms(samples):
    """Root mean square level of a sample list."""
    if not samples:
        return 0.0
    return math.sqrt(sum(s * s for s in samples) / len(samples))


def spectral_flatness(magnitudes):
    """Geometric mean / arithmetic mean of a magnitude spectrum."""
    n = len(magnitudes)
    if n == 0:
        return 0.0
    geo = math.exp(sum(math.log(m + 1e-12) for m in magnitudes) / n)
    arith = sum(magnitudes) / n
    if arith <= 0:
        return 0.0
    return geo / arith


def spectral_concentration(magnitudes, top=3):
    """Fraction of total magnitude carried by the `top` largest bins."""
    total = sum(magnitudes)
    if total <= 0:
        return 0.0
    ranked = sorted(magnitudes, reverse=True)
    return sum(ranked[:top]) / total


def zero_crossing_rate(samples):
    """Fraction of adjacent sample pairs that change sign."""
    if len(samples) < 2:
        return 0.0
    crossings = 0
    for a, b in zip(samples, samples[1:]):
        if (a >= 0) != (b >= 0):
            crossings += 1
    return crossings / (len(samples) - 1)
