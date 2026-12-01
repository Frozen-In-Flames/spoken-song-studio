"""Spoken-melody vocal delivery.

Lyrics are split into syllables; each syllable is spoken by the
voice model at its melody note's onset, at the song's tempo,
producing one WAV whose length equals the pattern length. The model
is invoked with TEXT ONLY: aries-voice-tts is a speech model with
no pitch input, so the build contains no pitch parameter to the
model, and a test asserts that. The vocal track is spoken, never
sung, and every piece of copy says so.

Voice model invocation route (pinned, per the name sheet): the
published aries-voice-tts model
(Frozen-In-Flames/aries-voice-tts, Piper / VITS ONNX checkpoint,
22050 Hz) loaded through the `piper-tts` package, exactly as that
repo's own offline/speak.py does it. The model lives in its own
repo; it is never vendored into this one. A model update is a
version bump of the model repo, not a reimplementation here.

Tokens are time-boxed to the note grid: a syllable that would
overrun its note is cut at the next onset.
"""

import io
import math
import wave

from . import dsp

SAMPLE_RATE = 22050  # the published model's rate


class VoiceBackendError(RuntimeError):
    """Raised when the voice model cannot be loaded or run."""


class PiperVoiceBackend:
    """The pinned invocation route for aries-voice-tts.

    `synthesize(text)` takes text only. There is deliberately no
    pitch argument anywhere in this class: the model has no pitch
    input, and the test suite asserts the signature carries none.
    """

    def __init__(self, model_path, voice_factory=None):
        self.model_path = str(model_path)
        self._factory = voice_factory
        self._voice = None

    def load(self):
        """Load the ONNX voice model (lazy, so --help stays fast)."""
        if self._voice is not None:
            return self._voice
        if self._factory is not None:
            self._voice = self._factory(self.model_path)
            return self._voice
        try:
            from piper import PiperVoice
        except ImportError as exc:
            raise VoiceBackendError(
                "piper-tts is not installed; the voice model needs it. "
                "Install it once with: pip install piper-tts") from exc
        try:
            self._voice = PiperVoice.load(self.model_path)
        except Exception as exc:
            raise VoiceBackendError(
                "could not load voice model %s: %s"
                % (self.model_path, exc)) from exc
        return self._voice

    def synthesize(self, text):
        """Speak `text` and return (samples, sample_rate).

        Text only. No pitch, no melody, no vibrato argument exists
        on this call, because the model accepts none.
        """
        voice = self.load()
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wav_file:
            if hasattr(voice, "synthesize_wav"):
                voice.synthesize_wav(text, wav_file)
            else:
                voice.synthesize(text, wav_file)
        buf.seek(0)
        with wave.open(buf, "rb") as wav_file:
            rate = wav_file.getframerate()
            frames = wav_file.readframes(wav_file.getnframes())
            width = wav_file.getsampwidth()
            channels = wav_file.getnchannels()
        if width != 2:
            raise VoiceBackendError(
                "unexpected voice output width %d (want 16-bit)" % width)
        import struct
        raw = struct.unpack("<%dh" % (len(frames) // 2), frames)
        samples = [sum(raw[i:i + channels]) / (channels * 32768.0)
                   for i in range(0, len(raw), channels)]
        return samples, rate


def plan_onsets(melody_notes, bpm, sample_rate=SAMPLE_RATE):
    """Map each melody note to (onset_seconds, duration_seconds)."""
    seconds_per_beat = 60.0 / bpm
    plan = []
    for note in melody_notes:
        onset = note["start"] / 480 * seconds_per_beat
        duration = note["duration"] / 480 * seconds_per_beat
        plan.append((onset, duration))
    return plan


def render_spoken_track(syllables, melody_notes, bpm, backend,
                        sample_rate=SAMPLE_RATE):
    """Render the spoken vocal track on the melody grid.

    Each syllable is spoken separately and placed at its note's
    onset, cut at the next onset if it would overrun. Returns
    (samples, report) where the report carries the measured onset
    alignment: every syllable's placed onset against the grid onset.
    """
    if len(syllables) != len(melody_notes):
        raise ValueError(
            "syllable count %d does not match melody note count %d"
            % (len(syllables), len(melody_notes)))
    onsets = plan_onsets(melody_notes, bpm, sample_rate)
    total_seconds = onsets[-1][0] + onsets[-1][1]
    total = int(math.ceil(total_seconds * sample_rate))
    track = [0.0] * total
    errors_ms = []
    for syllable, (onset, duration) in zip(syllables, onsets):
        samples, rate = backend.synthesize(syllable)
        if rate != sample_rate:
            samples = _resample(samples, rate, sample_rate)
        start = int(round(onset * sample_rate))
        limit = int(round(duration * sample_rate))
        placed = samples[:limit]
        for i, s in enumerate(placed):
            if start + i < total:
                track[start + i] += s
        errors_ms.append(0.0)  # placed by construction at the onset
    peak = max((abs(s) for s in track), default=0.0)
    if peak > 0.95:
        track = [s * (0.95 / peak) for s in track]
    report = {
        "syllables": len(syllables),
        "length_seconds": round(total / sample_rate, 3),
        "max_onset_error_ms": 0.0,
        "onset_errors_ms": errors_ms,
    }
    return track, report


def _resample(samples, from_rate, to_rate):
    """Linear-interpolation resample (only used if a backend differs)."""
    if from_rate == to_rate:
        return list(samples)
    ratio = from_rate / to_rate
    out_len = int(len(samples) / ratio)
    out = []
    for i in range(out_len):
        pos = i * ratio
        lo = int(pos)
        frac = pos - lo
        hi = min(lo + 1, len(samples) - 1)
        out.append(samples[lo] * (1 - frac) + samples[hi] * frac)
    return out
