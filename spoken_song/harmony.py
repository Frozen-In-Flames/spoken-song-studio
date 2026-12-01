"""Neural harmony, v1 compositional form: backing voices as
additional spoken-syllable voices at harmony-note onsets.

Each harmony voice speaks the same syllables as the lead, at the
harmony notes' onsets, with its own gain and a micro-timing offset
for natural variance. The voices are mixed with spectral-aware
balancing: the per-voice spectral overlap in the mix is measured
and reported, and a voice whose overlap with the lead exceeds the
ceiling has its gain lowered. Audio pitch-shifting of the lead
vocal itself is NOT in v1 (a phase vocoder is a named v1.1
candidate); the README says exactly that.
"""

import math
import random

from . import dsp

MAX_OVERLAP = 0.75
# Default harmony-voice gain 0.30, not 0.45: measured on the v1 demo
# vocal, two backing voices at 0.45 each (0.9 combined against a 1.0
# lead) confused a speech recognizer badly (~1 of 17 lyric words
# recovered from the mix); at 0.30 the mix recovered ~6 of 17, more
# than the raw lead alone.
HARMONY_GAIN = 0.30
MICRO_TIMING_MS = 25.0


def spectral_overlap(mag_a, mag_b):
    """Cosine similarity of two magnitude spectra, 0..1.

    1.0 means the voices occupy the same frequencies (masking risk);
    0.0 means they are spectrally disjoint.
    """
    dot = sum(a * b for a, b in zip(mag_a, mag_b))
    na = math.sqrt(sum(a * a for a in mag_a))
    nb = math.sqrt(sum(b * b for b in mag_b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def measure_mix_overlap(lead, voices, sample_rate):
    """Mean per-frame spectral overlap of each voice against the lead.

    Returns {voice_name: overlap}. Frames are aligned by sample
    offset; only frames where both voices have energy count.
    """
    frame_size = 2048
    hop = 512
    lead_frames = dsp.stft(lead, frame_size, hop)
    result = {}
    for name, (samples, _gain) in voices.items():
        voice_frames = dsp.stft(samples, frame_size, hop)
        overlaps = []
        for lf, vf in zip(lead_frames, voice_frames):
            lm = dsp.magnitude_spectrum(lf)
            vm = dsp.magnitude_spectrum(vf)
            if sum(lm) > 1e-6 and sum(vm) > 1e-6:
                overlaps.append(spectral_overlap(lm, vm))
        result[name] = round(sum(overlaps) / len(overlaps), 4) \
            if overlaps else 0.0
    return result


def mix_voices(lead, harmony_voices, sample_rate, seed=0):
    """Mix the lead with harmony voices. Returns (mix, report).

    `harmony_voices` maps a voice name to (samples, gain). Each
    voice is placed at its harmony onsets already (the caller
    renders them on the grid); here each voice gets a deterministic
    micro-timing offset of up to +/-MICRO_TIMING_MS and its gain is
    lowered if its spectral overlap with the lead exceeds the
    ceiling. The mix length equals the lead length.
    """
    rng = random.Random(seed)
    length = len(lead)
    mix = list(lead)
    overlaps = measure_mix_overlap(lead, harmony_voices, sample_rate)
    applied = {}
    for name, (samples, gain) in harmony_voices.items():
        overlap = overlaps.get(name, 0.0)
        if overlap > MAX_OVERLAP:
            gain = gain * (MAX_OVERLAP / overlap)
        offset = int(rng.uniform(-MICRO_TIMING_MS, MICRO_TIMING_MS)
                     * sample_rate / 1000.0)
        applied[name] = {"gain": round(gain, 3),
                         "offset_ms": round(offset * 1000.0 / sample_rate, 1),
                         "spectral_overlap": overlap}
        for i, s in enumerate(samples):
            pos = i + offset
            if 0 <= pos < length:
                mix[pos] += s * gain
    peak = max((abs(s) for s in mix), default=0.0)
    if peak > 0.95:
        mix = [s * (0.95 / peak) for s in mix]
    return mix, {"voices": applied,
               "peak_before_limit": round(peak, 4)}


def apply_echo(samples, sample_rate, wet, delays_ms=(120, 240, 360),
               decay=0.45):
    """Simple multi-tap echo standing in for reverb emphasis.

    The emotion's reverb_wet sets the wet level; the taps are fixed
    delays with decaying gains. This is an effect, not a room model,
    and the mix report says so.
    """
    if wet <= 0:
        return list(samples)
    out = list(samples)
    for delay_ms in delays_ms:
        delay = int(delay_ms * sample_rate / 1000.0)
        gain = wet * decay
        for i in range(delay, len(samples)):
            out[i] += samples[i - delay] * gain
        decay *= 0.6
    peak = max((abs(s) for s in out), default=0.0)
    if peak > 0.95:
        out = [s * (0.95 / peak) for s in out]
    return out
