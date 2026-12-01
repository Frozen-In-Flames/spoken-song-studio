"""Emotion mapping: lyric text and an emotion label drive the song.

The article's emotions are Tender, Haunted, and Triumphant. Two more
are defined here (Hopeful, Defiant) because the profile file defines
an open set; every emotion is a parameter table, stdlib only.

What an emotion drives in v1: tempo, energy (gain), reverb emphasis,
and arrangement density. It does NOT drive vocal pitch or vibrato:
the voice model takes no pitch input, so there is no pitch to drive.
The README says so plainly instead of implying the article's pitch
and vibrato control.
"""

EMOTIONS = {
    "tender": {
        "tempo_factor": 0.85,
        "energy": 0.55,
        "reverb_wet": 0.25,
        "density": 0.5,
        "description": "Low energy, slow tempo, soft delivery.",
    },
    "haunted": {
        "tempo_factor": 0.9,
        "energy": 0.6,
        "reverb_wet": 0.55,
        "density": 0.6,
        "description": "Dark tone, reverb emphasis, sparse and uneasy.",
    },
    "triumphant": {
        "tempo_factor": 1.1,
        "energy": 1.0,
        "reverb_wet": 0.2,
        "density": 1.0,
        "description": "Bright tone, strong dynamics, full arrangement.",
    },
    "hopeful": {
        "tempo_factor": 1.0,
        "energy": 0.75,
        "reverb_wet": 0.3,
        "density": 0.75,
        "description": "Steady lift, open arrangement, moderate energy.",
    },
    "defiant": {
        "tempo_factor": 1.15,
        "energy": 0.95,
        "reverb_wet": 0.15,
        "density": 0.9,
        "description": "Driving tempo, hard dynamics, dense and direct.",
    },
}

# Rule-based lexicon: words that pull a lyric sheet toward an emotion.
# A label passed on the command line always wins; the lexicon is only
# the default when no label is given.
LEXICON = {
    "tender": ["love", "soft", "hold", "gentle", "whisper", "tender",
               "home", "light", "warm", "dream"],
    "haunted": ["ghost", "dark", "shadow", "lost", "cold", "night",
                "haunt", "fear", "alone", "echo"],
    "triumphant": ["rise", "win", "crown", "fire", "stand", "victory",
                   "roar", "thunder", "gold", "free"],
    "hopeful": ["hope", "dawn", "rise", "tomorrow", "light", "new",
                "begin", "reach", "sky", "morning"],
    "defiant": ["fight", "never", "break", "stand", "iron", "storm",
                "refuse", "burn", "wall", "no"],
}


class UnknownEmotionError(ValueError):
    """Raised for an emotion label the studio does not define."""


def get_emotion(name):
    """Return the parameter table for an emotion label (case-insensitive)."""
    key = name.strip().lower()
    if key not in EMOTIONS:
        raise UnknownEmotionError(
            "unknown emotion %r (known: %s)"
            % (name, ", ".join(sorted(EMOTIONS))))
    params = dict(EMOTIONS[key])
    params["name"] = key
    return params


def detect_emotion(text):
    """Pick the emotion whose lexicon words appear most in the lyrics."""
    words = text.lower().split()
    best = "hopeful"
    best_score = 0
    for name, lex in LEXICON.items():
        score = sum(1 for w in words if w.strip(".,!?\"'") in lex)
        if score > best_score:
            best = name
            best_score = score
    return best
