"""Procedural genre engine: GenreProfile objects.

The article defines a GenreProfile as tempo ranges, harmonic
structures, instrumentation, rhythm patterns, and production traits.
V1 ships exactly 12 named, tested profiles: the six the article
names (Trap, Synthwave, Cyberpunk, Jazz, Folk, Metal) plus six more
from Aries's own catalog styles (Nu Metal, Emo, Grunge, Shoegaze,
Boom Bap, Drill). The article's "50+" is the target, never the v1
claim: further profiles are added one at a time, each only when its
parameters are specified and its generation test is green, and the
release notes always state the shipped count as a measured number.
A profile that has not been specified is never counted.
"""

from dataclasses import dataclass, field

# 16-step drum patterns: K kick, S snare/clap, H hat, . rest.
# One bar of sixteenth notes.


@dataclass
class GenreProfile:
    name: str
    tempo_min: int
    tempo_max: int
    # Scale degrees as semitone offsets from the root (0 = root).
    scale: list
    # Chord progression as scale-degree indices, one chord per bar.
    chords: list
    kick: str
    snare: str
    hat: str
    swing: float  # 0.0 straight, up to ~0.35 heavy swing
    melody_program: int  # General MIDI program, 0-based
    bass_program: int
    pad_program: int
    density: float  # 0..1, how busy the arrangement is
    description: str
    root: int = 57  # A3, the default tonic

    def __post_init__(self):
        for field_name in ("kick", "snare", "hat"):
            pattern = getattr(self, field_name)
            if len(pattern) != 16:
                raise ValueError(
                    "genre %s: %s pattern must be 16 steps, got %d"
                    % (self.name, field_name, len(pattern)))

    def tempo(self, requested=None):
        """Clamp a requested tempo into this profile's range."""
        if requested is None:
            return (self.tempo_min + self.tempo_max) // 2
        return max(self.tempo_min, min(self.tempo_max, requested))


def _profiles():
    return [
        GenreProfile(
            name="Trap",
            tempo_min=130, tempo_max=150,
            scale=[0, 3, 5, 6, 7, 10],
            chords=[0, 5, 3, 4],
            kick="K...K...K...K...",
            snare="....S.......S...",
            hat="H.H.H.H.H.H.H.H.",
            swing=0.0,
            melody_program=56, bass_program=38, pad_program=89,
            density=0.7,
            description="Half-time 808 trap: rolling hats, sparse "
                        "snare on 3, minor scale with a flat fifth."),
        GenreProfile(
            name="Synthwave",
            tempo_min=90, tempo_max=115,
            scale=[0, 2, 3, 5, 7, 8, 10],
            chords=[0, 5, 3, 4],
            kick="K...K...K...K...",
            snare="....S.......S...",
            hat="..H...H...H...H.",
            swing=0.0,
            melody_program=80, bass_program=38, pad_program=88,
            density=0.6,
            description="Analog synthwave: four-on-the-floor kick, "
                        "gated snare, minor-key pads."),
        GenreProfile(
            name="Cyberpunk",
            tempo_min=120, tempo_max=140,
            scale=[0, 1, 3, 5, 6, 8, 10],
            chords=[0, 1, 5, 3],
            kick="K.K.K...K.K.....",
            snare="....S.......S...",
            hat="H.H.H.H.H.H.H.H.",
            swing=0.1,
            melody_program=87, bass_program=39, pad_program=91,
            density=0.85,
            description="Industrial cyberpunk: driving off-beat "
                        "kicks, chromatic scale, dense hats."),
        GenreProfile(
            name="Jazz",
            tempo_min=100, tempo_max=140,
            scale=[0, 2, 4, 5, 7, 9, 11],
            chords=[0, 3, 4, 1],
            kick="K.....K.K.......",
            snare="....S.......S...",
            hat="H..H..H..H..H...",
            swing=0.3,
            melody_program=0, bass_program=33, pad_program=0,
            density=0.5,
            description="Swing jazz: walking bass, ride-style hats, "
                        "heavy swing, major-seventh chords."),
        GenreProfile(
            name="Folk",
            tempo_min=80, tempo_max=110,
            scale=[0, 2, 4, 7, 9],
            chords=[0, 3, 4, 0],
            kick="K.......K.......",
            snare="....S.......S...",
            hat="................",
            swing=0.05,
            melody_program=24, bass_program=32, pad_program=24,
            density=0.4,
            description="Acoustic folk: pentatonic melody, open "
                        "strummed chords, minimal drums."),
        GenreProfile(
            name="Metal",
            tempo_min=140, tempo_max=180,
            scale=[0, 1, 3, 5, 6, 8, 10],
            chords=[0, 0, 5, 3],
            kick="K.K.K.K.K.K.K.K.",
            snare="....S.......S...",
            hat="H.H.H.H.H.H.H.H.",
            swing=0.0,
            melody_program=30, bass_program=33, pad_program=30,
            density=0.9,
            description="Heavy metal: double-kick drive, phrygian "
                        "colour, distorted guitar programs."),
        GenreProfile(
            name="Nu Metal",
            tempo_min=110, tempo_max=130,
            scale=[0, 1, 3, 5, 7, 8, 10],
            chords=[0, 5, 0, 3],
            kick="K...K.K...K.....",
            snare="....S.......S.S.",
            hat="H.H.H.H.H.H.H.H.",
            swing=0.0,
            melody_program=30, bass_program=34, pad_program=30,
            density=0.85,
            description="Nu metal: syncopated low riffs, turntable "
                        "scratches implied by the hat grid, drop-D "
                        "weight in the bass."),
        GenreProfile(
            name="Emo",
            tempo_min=120, tempo_max=150,
            scale=[0, 2, 3, 5, 7, 8, 10],
            chords=[0, 5, 3, 4],
            kick="K...K...K...K...",
            snare="....S.......S...",
            hat="H.H.H.H.H.H.H.H.",
            swing=0.05,
            melody_program=30, bass_program=33, pad_program=49,
            density=0.7,
            description="Emo: driving eighth-note guitars, minor "
                        "key, anthemic snare on 2 and 4."),
        GenreProfile(
            name="Grunge",
            tempo_min=90, tempo_max=120,
            scale=[0, 3, 5, 6, 7, 10],
            chords=[0, 3, 4, 5],
            kick="K.....K...K.....",
            snare="....S.......S...",
            hat="H...H...H...H...",
            swing=0.1,
            melody_program=29, bass_program=33, pad_program=29,
            density=0.75,
            description="Grunge: sludgy down-stroke riffs, blues "
                        "minor scale, loose swing."),
        GenreProfile(
            name="Shoegaze",
            tempo_min=100, tempo_max=130,
            scale=[0, 2, 3, 5, 7, 8, 10],
            chords=[0, 3, 5, 4],
            kick="K.......K.......",
            snare="....S.......S...",
            hat="..H...H...H...H.",
            swing=0.0,
            melody_program=50, bass_program=33, pad_program=90,
            density=0.8,
            description="Shoegaze: washed-out pads, buried melody, "
                        "slow four-on-the-floor pulse."),
        GenreProfile(
            name="Boom Bap",
            tempo_min=85, tempo_max=100,
            scale=[0, 3, 5, 7, 10],
            chords=[0, 3, 4, 3],
            kick="K......K..K.....",
            snare="....S.......S...",
            hat="H..H..H..H..H...",
            swing=0.25,
            melody_program=0, bass_program=33, pad_program=5,
            density=0.55,
            description="Boom bap hip-hop: dusty swing, hard kick "
                        "and snare, minor pentatonic melody."),
        GenreProfile(
            name="Drill",
            tempo_min=130, tempo_max=150,
            scale=[0, 3, 5, 6, 7, 10],
            chords=[0, 5, 3, 5],
            kick="K.......K...K...",
            snare="....S.......S...",
            hat="HHHHHHHHHHHHHHHH",
            swing=0.0,
            melody_program=56, bass_program=38, pad_program=89,
            density=0.8,
            description="UK drill: sliding 808 bass, relentless "
                        "sixteenth hats, minor scale with flat five."),
    ]


PROFILES = {p.name.lower(): p for p in _profiles()}
PROFILE_COUNT = len(PROFILES)


class UnknownGenreError(ValueError):
    """Raised for a genre label the studio does not define."""


def get_genre(name):
    """Return the GenreProfile for a genre label (case-insensitive)."""
    key = name.strip().lower()
    if key not in PROFILES:
        raise UnknownGenreError(
            "unknown genre %r (known: %s)"
            % (name, ", ".join(sorted(p.name for p in PROFILES.values()))))
    return PROFILES[key]


def list_genres():
    """All shipped profiles, in the order they were defined."""
    return list(_profiles())
