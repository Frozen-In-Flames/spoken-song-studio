"""MIDI composer: genre profile + emotion + lyrics -> arrangement.

One melody note per lyric syllable, on a shared grid with the
spoken vocal: same tempo, same onsets, same length. The melody
track is the track the vocal module speaks over.

Tracks: melody (channel 0), harmony (channel 1), bass (channel 2),
drums (channel 9). Swing shifts off-beat eighth notes by a
fraction of an eighth, per the profile.
"""

import hashlib
import random

from . import midi
from .syllables import syllables_of_lyrics

MELODY_CHANNEL = 0
HARMONY_CHANNEL = 1
BASS_CHANNEL = 2
DRUM_CHANNEL = 9

BEAT = midi.PPQ  # one quarter note
BAR = BEAT * 4


def _seeded_rng(lyrics, genre_name, emotion_name):
    digest = hashlib.sha256(
        (lyrics + "|" + genre_name + "|" + emotion_name).encode()).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def _apply_swing(tick, swing):
    """Shift off-beat eighth notes later by swing * one eighth."""
    eighth = BEAT // 2
    pos_in_bar = tick % BAR
    if pos_in_bar % eighth == 0 and (pos_in_bar // eighth) % 2 == 1:
        return tick + int(eighth * swing)
    return tick


def build_melody(syllables, profile, rng):
    """One melody note per syllable: pitch, start tick, duration."""
    scale = profile.scale
    root = profile.root
    notes = []
    degree = rng.randrange(len(scale))
    tick = 0
    for _syll in syllables:
        step = rng.choice([-2, -1, -1, 0, 1, 1, 2, 3])
        degree = max(0, min(len(scale) - 1, degree + step))
        octave = rng.choice([0, 0, 0, 1]) if degree >= len(scale) - 2 else 0
        pitch = root + 12 * octave + scale[degree]
        notes.append({"pitch": pitch, "start": tick, "duration": BEAT})
        tick += BEAT
    return notes


def build_harmony(melody_notes, profile):
    """Third and fifth above each melody note, same onsets.

    Compositional harmony: the harmony track carries the notes; the
    spoken harmony voices in `harmony.py` speak syllables at these
    onsets. No audio pitch-shifting of the lead vocal is done in v1.
    """
    scale = profile.scale
    root = profile.root
    out = []
    for note in melody_notes:
        rel = (note["pitch"] - root) % 12
        if rel not in scale:
            # Nearest scale degree below the melody note.
            below = [s for s in scale if s <= rel]
            rel = below[-1] if below else scale[0]
        idx = scale.index(rel)
        third = scale[(idx + 2) % len(scale)] + 12 * ((idx + 2) // len(scale))
        fifth = scale[(idx + 4) % len(scale)] + 12 * ((idx + 4) // len(scale))
        base = root + 12 * ((note["pitch"] - root) // 12)
        out.append({"pitch": base + third, "start": note["start"],
                    "duration": note["duration"], "role": "third"})
        out.append({"pitch": base + fifth, "start": note["start"],
                    "duration": note["duration"], "role": "fifth"})
    return out


def build_bass(melody_notes, profile):
    """One bass note per bar: the chord root of that bar."""
    if not melody_notes:
        return []
    bars = (melody_notes[-1]["start"] + BEAT + BAR - 1) // BAR
    out = []
    for bar in range(bars):
        chord_idx = profile.chords[bar % len(profile.chords)]
        degree = profile.scale[chord_idx % len(profile.scale)]
        pitch = profile.root - 12 + degree
        out.append({"pitch": pitch, "start": bar * BAR, "duration": BAR})
    return out


def build_drums(bars, profile, density):
    """Drum hits from the profile's 16-step patterns, per bar."""
    out = []
    for bar in range(bars):
        for step in range(16):
            tick = bar * BAR + step * (BEAT // 4)
            if profile.kick[step] == "K":
                out.append({"pitch": 36, "start": tick,
                            "duration": BEAT // 4, "velocity": 110})
            if profile.snare[step] == "S":
                out.append({"pitch": 38, "start": tick,
                            "duration": BEAT // 4, "velocity": 100})
            if profile.hat[step] == "H":
                # Density thins the hats on sparse emotions.
                if step % 2 == 0 or density > 0.6:
                    out.append({"pitch": 42, "start": tick,
                                "duration": BEAT // 8, "velocity": 70})
    return out


def _notes_to_events(track, channel, notes, swing, velocity=90):
    """Add note on/off pairs to a track, applying swing."""
    events = []
    for note in notes:
        start = _apply_swing(note["start"], swing)
        vel = note.get("velocity", velocity)
        events.append((start, "on", note["pitch"], vel))
        events.append((start + note["duration"], "off", note["pitch"], 0))
    events.sort(key=lambda e: (e[0], 0 if e[1] == "off" else 1))
    last = 0
    for tick, kind, pitch, vel in events:
        delta = tick - last
        last = tick
        if kind == "on":
            track.note_on(delta, channel, pitch, vel)
        else:
            track.note_off(delta, channel, pitch, vel)


def compose_song(lyrics, profile, emotion, tempo=None):
    """Compose the full arrangement. Returns a song dict.

    The song dict carries the MIDI tracks, the melody/harmony note
    lists the vocal module speaks over, and the grid numbers the
    mix report quotes.
    """
    if not lyrics or not lyrics.strip():
        raise ValueError("lyrics are empty: a song needs words")
    bpm = profile.tempo(tempo)
    bpm = int(round(bpm * emotion["tempo_factor"]))
    syllables = syllables_of_lyrics(lyrics)
    if not syllables:
        raise ValueError("lyrics contain no speakable syllables")
    rng = _seeded_rng(lyrics, profile.name, emotion["name"])
    melody = build_melody(syllables, profile, rng)
    harmony_notes = build_harmony(melody, profile)
    bars = (melody[-1]["start"] + BEAT + BAR - 1) // BAR
    bass = build_bass(melody, profile)
    drums = build_drums(bars, profile, emotion["density"]
                        * profile.density)

    conductor = midi.MidiTrack()
    conductor.tempo(0, bpm)
    conductor.meta(0, 0x03, profile.name.encode())
    conductor.meta(0, 0x03, ("Spoken Song Studio v1: " + profile.name
                             + ", " + emotion["name"]).encode())

    melody_track = midi.MidiTrack()
    melody_track.program(0, MELODY_CHANNEL, profile.melody_program)
    _notes_to_events(melody_track, MELODY_CHANNEL, melody,
                     profile.swing, velocity=90)

    harmony_track = midi.MidiTrack()
    harmony_track.program(0, HARMONY_CHANNEL, profile.pad_program)
    _notes_to_events(harmony_track, HARMONY_CHANNEL, harmony_notes,
                     profile.swing, velocity=70)

    bass_track = midi.MidiTrack()
    bass_track.program(0, BASS_CHANNEL, profile.bass_program)
    _notes_to_events(bass_track, BASS_CHANNEL, bass,
                     profile.swing, velocity=100)

    drum_track = midi.MidiTrack()
    _notes_to_events(drum_track, DRUM_CHANNEL, drums,
                     profile.swing, velocity=90)

    total_ticks = melody[-1]["start"] + BEAT
    return {
        "bpm": bpm,
        "genre": profile.name,
        "emotion": emotion["name"],
        "syllables": syllables,
        "melody": melody,
        "harmony": harmony_notes,
        "bass": bass,
        "drums": drums,
        "bars": bars,
        "total_ticks": total_ticks,
        "total_seconds": total_ticks / midi.PPQ * 60.0 / bpm,
        "tracks": [conductor, melody_track, harmony_track,
                   bass_track, drum_track],
    }
