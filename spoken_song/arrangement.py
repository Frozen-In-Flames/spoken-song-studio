"""Arrangement renderer: the composed note lists as audio, mixed
with the vocal into one song WAV.

The composition module has always produced the full arrangement
(melody, harmony, bass, drums) as note lists and a MIDI file, but
the shipped deliverable stopped at a vocal WAV plus that MIDI
file: the arrangement itself was never heard. This module renders
the note lists with small synthesized voices on the same unswung
tick grid the vocal module places syllables on, and mixes the
result under the vocal mix, so a song leaves the studio as one
mixed WAV whose parts can be measured, not as a vocal stem and a
score.

The voices are deliberately plain (sine partials with exponential
decay for pitched parts, seeded noise bursts for drums). They are
a renderer, not a sample library; the mix report says so.
"""

import math
import random

from . import midi

MELODY_GAIN = 0.30
HARMONY_GAIN = 0.16
BASS_GAIN = 0.34
KICK_GAIN = 0.55
SNARE_GAIN = 0.32
HAT_GAIN = 0.18


def _freq(pitch):
    return 440.0 * 2.0 ** ((pitch - 69) / 12.0)


def _seconds(ticks, bpm):
    return ticks / midi.PPQ * 60.0 / bpm


def _tone(freq, seconds, sample_rate, gain, partials=(1.0, 0.3, 0.1),
          decay=3.0):
    n = max(1, int(seconds * sample_rate))
    norm = sum(partials)
    out = []
    for i in range(n):
        t = i / sample_rate
        env = math.exp(-decay * t / seconds) if seconds > 0 else 0.0
        value = sum(a * math.sin(2.0 * math.pi * freq * (k + 1) * t)
                    for k, a in enumerate(partials))
        out.append(gain * env * value / norm)
    return out


def _noise_burst(seconds, sample_rate, gain, seed, decay=18.0):
    rng = random.Random(seed)
    n = max(1, int(seconds * sample_rate))
    return [gain * math.exp(-decay * (i / sample_rate) / seconds)
            * rng.uniform(-1.0, 1.0) for i in range(n)]


def _kick(seconds, sample_rate, gain):
    n = max(1, int(seconds * sample_rate))
    out = []
    for i in range(n):
        t = i / sample_rate
        freq = 120.0 - 60.0 * (t / seconds)
        out.append(gain * math.exp(-9.0 * t / seconds)
                   * math.sin(2.0 * math.pi * freq * t))
    return out


def render_arrangement(song, sample_rate):
    """Render the song dict's note lists to one arrangement track.

    Uses melody, harmony, bass, and drums from compose_song, on
    the unswung grid (the same grid the vocal is placed on; swing
    lives in the MIDI events, not in the note lists).
    """
    bpm = song["bpm"]
    total = int(math.ceil(song["total_seconds"] * sample_rate))
    mix = [0.0] * total

    def add(samples, start_tick):
        start = int(round(_seconds(start_tick, bpm) * sample_rate))
        for i, s in enumerate(samples):
            if 0 <= start + i < total:
                mix[start + i] += s

    for note in song["melody"]:
        add(_tone(_freq(note["pitch"]), _seconds(note["duration"], bpm),
                  sample_rate, MELODY_GAIN), note["start"])
    for note in song["harmony"]:
        add(_tone(_freq(note["pitch"]), _seconds(note["duration"], bpm),
                  sample_rate, HARMONY_GAIN, partials=(1.0, 0.2),
                  decay=2.0), note["start"])
    for note in song["bass"]:
        add(_tone(_freq(note["pitch"]), _seconds(note["duration"], bpm),
                  sample_rate, BASS_GAIN, partials=(1.0, 0.15),
                  decay=1.2), note["start"])
    for hit in song["drums"]:
        seconds = _seconds(hit["duration"], bpm)
        if hit["pitch"] == 36:
            add(_kick(seconds, sample_rate, KICK_GAIN), hit["start"])
        elif hit["pitch"] == 38:
            add(_noise_burst(seconds, sample_rate, SNARE_GAIN,
                             seed=hit["start"]), hit["start"])
        else:
            add(_noise_burst(seconds, sample_rate, HAT_GAIN,
                             seed=hit["start"] + 1), hit["start"])
    return mix


def mix_song(vocal, arrangement):
    """Sum the vocal mix and the arrangement into one song track.

    The result is peak-normalized to 0.95, the same ceiling the
    vocal renderer uses, so the mixed song never clips where its
    parts did not.
    """
    total = max(len(vocal), len(arrangement))
    out = [0.0] * total
    for i in range(total):
        v = vocal[i] if i < len(vocal) else 0.0
        a = arrangement[i] if i < len(arrangement) else 0.0
        out[i] = v + a
    peak = max((abs(s) for s in out), default=0.0)
    if peak > 0.95:
        out = [s * (0.95 / peak) for s in out]
    return out
