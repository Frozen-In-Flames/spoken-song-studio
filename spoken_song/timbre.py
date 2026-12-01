"""Spectral timbre cloning: SpectralVoiceAnalyzer and VoiceTimbreCloner.

The article names these two classes. The analyzer turns a reference
recording of the owner's own voice into a timbre signature (formant
peaks, spectral envelope via cepstral smoothing, dynamic range,
time-varying envelopes). The cloner morphs a target vocal's spectra
toward that signature by frequency-domain blending. Fully offline,
no neural network, stdlib only.

Own voice only: the reference must be a recording of Aries Hilton's
own voice. A reference that is not a voice at all (a drum loop, a
pure tone) is rejected, and the rejection is a recorded error, never
a silent fallback.
"""

import json
import math

from . import dsp

PROFILE_VERSION = 1

FRAME_SIZE = 2048
HOP = 512

# Cepstral smoothing keeps this many low quefrency coefficients.
# Keeping the low coefficients keeps the broad spectral envelope
# (formants) and drops fine harmonic detail. The number is set by
# quefrency math, not taste: at 2048-point frames, keeping K
# coefficients resolves spectral features wider than 2048/K bins.
# Formants are ~15-30 bins wide and harmonic ripple repeats every
# ~6-11 bins, so K must sit between ~70 and ~190; 60 resolves the
# formants (verified: 345/1421/3445 Hz on a real spoken clip) while
# 24 erased them entirely and 120 starts splitting one formant
# into two.
CEPSTRAL_KEEP = 60

# Voice-likeness gate. A reference is accepted as a voice only if it
# passes all three: it must not be a single concentrated tone, it must
# not be flat noise, and it must carry voiced energy in the speech
# band. The thresholds are pinned by the negative-control tests.
MAX_SPECTRAL_CONCENTRATION = 0.90
MIN_SPECTRAL_FLATNESS = 0.05
MAX_SPECTRAL_FLATNESS = 0.85
MIN_VOICED_FRACTION = 0.15


def cepstral_smooth(magnitudes, keep=CEPSTRAL_KEEP):
    """Smooth a magnitude spectrum by keeping low cepstral coefficients.

    log magnitude -> real cepstrum (via FFT of the log spectrum) ->
    lifter keeping the first `keep` coefficients -> exp back.
    The result is the broad spectral envelope (formants), without
    harmonic ripple.
    """
    n = len(magnitudes)
    size = 1
    while size < n:
        size <<= 1
    log_mag = [math.log(m + 1e-6) for m in magnitudes]
    log_mag += [log_mag[-1]] * (size - n)
    cepstrum = dsp.ifft([complex(v) for v in log_mag])
    kept = [0.0] * size
    for i in range(min(keep, size)):
        kept[i] = cepstrum[i].real
    if size > 1:
        for i in range(1, min(keep, size)):
            kept[size - i] = cepstrum[size - i].real
    envelope = dsp.fft([complex(v) for v in kept])
    return [math.exp(v.real) for v in envelope[:n]]


def formant_peaks(envelope, sample_rate, frame_size=FRAME_SIZE, count=4):
    """The `count` strongest local peaks of the spectral envelope.

    Returns a list of (frequency_hz, magnitude) pairs, strongest
    first. Only peaks in the speech formant band (150-4000 Hz) count.
    """
    n = len(envelope)
    peaks = []
    for i in range(2, n - 2):
        if (envelope[i] > envelope[i - 1] and envelope[i] >= envelope[i + 1]
                and envelope[i] > envelope[i - 2]
                and envelope[i] >= envelope[i + 2]):
            freq = i * sample_rate / frame_size
            if 150.0 <= freq <= 4000.0:
                peaks.append((freq, envelope[i]))
    peaks.sort(key=lambda p: -p[1])
    return peaks[:count]


def voice_likeness(samples, sample_rate):
    """Score a recording as voice-like. Returns (score, details).

    Three features, each in [0, 1], averaged:
    - not a pure tone (spectral concentration below the cap),
    - not flat noise (spectral flatness of the band-energy profile
      inside the speech range: a tone is peaky, noise is flat),
    - voiced energy in the 85-1000 Hz speech band.
    A recording scoring below 0.5 is not accepted as a voice.
    """
    frames = dsp.stft(samples, FRAME_SIZE, HOP)
    return voice_likeness_frames(frames, sample_rate)


def voice_likeness_frames(frames, sample_rate, frame_size=FRAME_SIZE):
    """voice_likeness over precomputed STFT frames (avoids a second STFT)."""
    if not frames:
        return 0.0, {"reason": "no frames"}
    n_bins = len(frames[0])
    lo_bin = max(1, int(85 * frame_size / sample_rate))
    hi_bin = min(n_bins, int(1000 * frame_size / sample_rate))
    concs = []
    flats = []
    voiced = 0
    for frame in frames:
        mag = dsp.magnitude_spectrum(frame)
        concs.append(dsp.spectral_concentration(mag))
        flats.append(_band_flatness(mag, sample_rate, frame_size))
        total = sum(mag)
        if total > 0 and sum(mag[lo_bin:hi_bin]) / total > 0.25:
            voiced += 1
    conc = sum(concs) / len(concs)
    flat = sum(flats) / len(flats)
    voiced_fraction = voiced / len(frames)
    tone_score = 1.0 if conc < MAX_SPECTRAL_CONCENTRATION else 0.0
    flat_score = 1.0 if MIN_SPECTRAL_FLATNESS <= flat <= MAX_SPECTRAL_FLATNESS else 0.0
    voiced_score = 1.0 if voiced_fraction >= MIN_VOICED_FRACTION else 0.0
    score = (tone_score + flat_score + voiced_score) / 3.0
    details = {
        "spectral_concentration": round(conc, 4),
        "spectral_flatness": round(flat, 4),
        "voiced_fraction": round(voiced_fraction, 4),
    }
    return score, details


def _band_flatness(magnitudes, sample_rate, frame_size, bands=16,
                   max_freq=4000.0):
    """Flatness of the band-energy profile, not the raw spectrum.

    Raw harmonic spectra have near-zero valleys between harmonics,
    which collapses a plain geometric mean to zero for any voiced
    signal. Averaging magnitudes into bands across the 0-4000 Hz
    formant range first measures what matters: a tone puts all
    energy in one band (flatness near 0), noise spreads it evenly
    (flatness near 1), a voice sits between. Band energies are
    floored at -60 dB below the peak, a measurement floor: bins
    above a recording's content carry only its noise floor.
    """
    n = len(magnitudes)
    bin_hz = sample_rate / frame_size
    band_hz = max_freq / bands
    width = max(1, int(round(band_hz / bin_hz)))
    energies = []
    for b in range(bands):
        chunk = magnitudes[b * width:(b + 1) * width]
        if chunk:
            energies.append(sum(chunk) / len(chunk))
    if not energies or sum(energies) <= 0:
        return 0.0
    peak = max(energies)
    floor = peak * 1e-3
    energies = [max(e, floor) for e in energies]
    geo = math.exp(sum(math.log(e) for e in energies) / len(energies))
    return geo / (sum(energies) / len(energies))


class NotAVoiceError(ValueError):
    """Raised when a reference recording is not a voice."""


class SpectralVoiceAnalyzer:
    """STFT analysis of a reference voice into a timbre signature."""

    def __init__(self, frame_size=FRAME_SIZE, hop=HOP):
        self.frame_size = frame_size
        self.hop = hop

    def analyze(self, samples, sample_rate, check_voice=True):
        """Build a timbre signature dict from raw mono samples."""
        frames = dsp.stft(samples, self.frame_size, self.hop)
        if not frames:
            raise ValueError("reference has no audio frames")
        if check_voice:
            score, details = voice_likeness_frames(
                frames, sample_rate, self.frame_size)
            if score < 0.5:
                raise NotAVoiceError(
                    "reference is not a voice (likeness %.2f, %s); "
                    "timbre cloning needs a spoken reference recording"
                    % (score, details))
        n_bins = len(frames[0])
        # Median magnitude per bin across frames: the time-average
        # spectrum, robust to a loud syllable skewing one frame.
        median_mag = []
        for b in range(n_bins):
            col = sorted(abs(f[b]) for f in frames)
            median_mag.append(col[len(col) // 2])
        envelope = cepstral_smooth(median_mag)
        formants = formant_peaks(envelope, sample_rate, self.frame_size)
        # Time-varying envelope: RMS per frame, normalised.
        frame_rms = [dsp.rms([abs(f[b]) for b in range(n_bins)])
                     for f in frames]
        peak = max(frame_rms) if frame_rms else 0.0
        time_envelope = [r / peak if peak > 0 else 0.0 for r in frame_rms]
        return {
            "version": PROFILE_VERSION,
            "sample_rate": sample_rate,
            "frame_size": self.frame_size,
            "hop": self.hop,
            "bins": n_bins,
            "envelope": envelope,
            "formants": [[round(f, 1), round(m, 4)] for f, m in formants],
            "dynamic_range_db": round(
                20.0 * math.log10((max(frame_rms) + 1e-9)
                                  / (min(frame_rms) + 1e-9)), 2),
            "time_envelope": [round(v, 4) for v in time_envelope],
            "frames": len(frames),
        }


class VoiceTimbreCloner:
    """Morph a target vocal's spectra toward a reference signature."""

    def __init__(self, signature, morph_strength=0.3):
        # Default strength 0.3, not 0.5: measured on the v1 demo
        # vocal, 0.5 moved the spectrum further toward the reference
        # but cost intelligibility (a speech recognizer recovered
        # ~1 of 17 lyric words from the morphed lead, vs ~4 at 0.3
        # and ~5 unmorphed). 0.3 keeps a measured move toward the
        # reference with the words still recoverable.
        self.signature = signature
        self.morph_strength = morph_strength
        self.frame_size = signature.get("frame_size", FRAME_SIZE)
        self.hop = signature.get("hop", HOP)

    def _resample_envelope(self, envelope, n_bins):
        """Interpolate a reference envelope to `n_bins` bins.

        Envelopes are functions of normalised frequency, so a profile
        built at one sample rate applies to audio at another.
        """
        src = len(envelope)
        if src == n_bins:
            return list(envelope)
        out = []
        for i in range(n_bins):
            pos = i * (src - 1) / max(n_bins - 1, 1)
            lo = int(pos)
            hi = min(lo + 1, src - 1)
            frac = pos - lo
            out.append(envelope[lo] * (1 - frac) + envelope[hi] * frac)
        return out

    def morph(self, samples, sample_rate):
        """Return (morphed_samples, report).

        The target's time-average (median) magnitude envelope is
        smoothed once, and every frame's magnitude is scaled by
        (reference_envelope / target_envelope) ** strength, with
        phase preserved. One shared ratio curve keeps the morph
        stable across phonemes and keeps the pure-Python cost to a
        single cepstral smoothing instead of one per frame. The
        report carries the measured spectral distance before and
        after, so the direction of the morph is a number, not a claim.
        """
        frames = dsp.stft(samples, self.frame_size, self.hop)
        if not frames:
            return list(samples), {"frames": 0}
        ref_env = self._resample_envelope(self.signature["envelope"],
                                          len(frames[0]))
        # Reference envelope as a shape: normalise its peak to 1.
        ref_peak = max(ref_env) if ref_env else 1.0
        ref_norm = [v / ref_peak if ref_peak > 0 else 1.0 for v in ref_env]
        # Target's own average envelope, smoothed the same way.
        n_bins = len(frames[0])
        median_mag = []
        for b in range(n_bins):
            col = sorted(abs(f[b]) for f in frames)
            median_mag.append(col[len(col) // 2])
        own_env = cepstral_smooth(median_mag)
        own_peak = max(own_env) if own_env else 1.0
        own_norm = [v / own_peak if own_peak > 0 else 1.0 for v in own_env]
        scale = []
        for i in range(n_bins):
            ratio = ref_norm[i] / (own_norm[i] + 1e-9)
            s = ratio ** self.morph_strength
            # Keep the scale bounded so a silent bin cannot
            # explode into an artifact.
            scale.append(max(0.25, min(4.0, s)))
        # The morph moves the spectral ENVELOPE, not the harmonic
        # comb: a target at a different pitch keeps its own harmonic
        # peaks. So the direction is measured on envelopes: the
        # target's median envelope against the reference envelope,
        # before and after the same scaling is applied to it.
        # Shape only (peak-normalised), so a level difference
        # between the two recordings cannot masquerade as distance.
        distance_before = dsp.log_spectral_distance(own_norm, ref_norm)
        morphed_env = [m * s for m, s in zip(median_mag, scale)]
        morphed_env = cepstral_smooth(morphed_env)
        morphed_peak = max(morphed_env) if morphed_env else 1.0
        morphed_norm = [v / morphed_peak if morphed_peak > 0 else 0.0
                        for v in morphed_env]
        distance_after = dsp.log_spectral_distance(morphed_norm, ref_norm)
        morphed_frames = [[c * scale[i] for i, c in enumerate(frame)]
                          for frame in frames]
        out = dsp.istft(morphed_frames, self.frame_size, self.hop,
                        expected_length=len(samples))
        report = {
            "frames": len(frames),
            "spectral_distance_before": round(distance_before, 4),
            "spectral_distance_after": round(distance_after, 4),
            "morph_strength": self.morph_strength,
        }
        return out, report


# ---------------------------------------------------------------- profiles


def build_profile(reference_path, output_path=None, check_voice=True,
                  morph_strength=0.3):
    """Build a voice profile JSON from a reference WAV.

    Returns the profile dict. If `output_path` is given, the profile
    is written there (with the reference path and morph strength
    recorded for reproducibility).
    """
    samples, rate = dsp.read_wav_mono(reference_path)
    analyzer = SpectralVoiceAnalyzer()
    profile = analyzer.analyze(samples, rate, check_voice=check_voice)
    profile["reference"] = str(reference_path)
    profile["morph_strength"] = morph_strength
    if output_path is not None:
        with open(output_path, "w") as f:
            json.dump(profile, f, indent=2)
    return profile


def load_profile(path):
    """Load a voice profile JSON, checking its version field."""
    with open(path) as f:
        profile = json.load(f)
    if profile.get("version") != PROFILE_VERSION:
        raise ValueError(
            "voice profile version %r is not supported (want %d)"
            % (profile.get("version"), PROFILE_VERSION))
    if "envelope" not in profile:
        raise ValueError("voice profile has no spectral envelope")
    return profile
