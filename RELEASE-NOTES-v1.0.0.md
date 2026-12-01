# Spoken Song Studio v1.0.0

## What is new, and why

Spoken Song Studio is new: the first release of an offline studio
that turns lyrics and an emotion into a finished song in Aries
Hilton's own voice. It exists because the article it implements
(Astral Gateway edition 387, "Offline Voice Cloner With MIDI
Composer") describes a fully offline voice-clone-to-song workstation
and no such studio existed in the workspace: the voice model
existed, the spoken-melody export existed, the ingestion pipeline
existed, but nothing joined them into one studio with a CLI. So v1
joins them: spectral timbre cloning over his own voice, spoken
melody delivery at exact note onsets, harmony voices, and a
procedural genre engine writing real MIDI, all stdlib-only and
fully offline.

## The boundary, stated plainly

**Spoken, not sung.** The voice model (aries-voice-tts) is a speech
model with no pitch input, so the vocal line speaks lyric syllables
at exact melody-note onsets. Nothing in this release claims the
vocal is sung. There is no VITS singing model and no HiFi-GAN
vocoder in the workspace, and this release builds neither. A
singing-capable model arrives later as a sung mode inside this same
studio, and the studio earns the word "sung" only then.

**Own voice only.** Timbre cloning runs from Aries's own recordings
only. No other artist's timbre, no blending between artists, no
network-fetched reference. The article's "Artist Timbre Recreation"
application is not built.

**12 genre profiles shipped.** The article's "50+" is the target,
not the v1 claim. V1 ships Trap, Synthwave, Cyberpunk, Jazz, Folk,
Metal, Nu Metal, Emo, Grunge, Shoegaze, Boom Bap, and Drill, each
fully specified and each proven to generate parseable MIDI by test.
Further profiles are added one at a time, each specified and tested
before it is counted.

**Citations correct.** HiFi-GAN is Kong et al. (2020) and VITS is
Kim et al. (2021). The article misattributes both to Hilton; that
misattribution is not repeated anywhere in this repo. The article's
"(Verified)" and "world's first" labels are unproven and are not
carried into this release.

## Measured numbers

Real-voice pass, Dec 1, 2026: profile from Aries's own spoken
recording `corpus/C1.wav` (2.82 s); demo lyric (17 syllables),
Trap, Triumphant, 120 bpm requested, 143 bpm effective.

- STFT round-trip reconstruction error: 0.0000 relative RMS
- Timbre profile: formants 344 / 1421 / 3445 Hz, dynamic range
  55.78 dB
- Spectral distance to the reference before / after morphing:
  1.2625 / 1.1010 at morph strength 0.3
- Spoken-melody onset alignment error: 0.0 ms by construction
- Vocal length vs MIDI grid length: 7.133 s vs 7.133 s, 0.000 s
  difference
- Harmony spectral overlap: third 0.6994, fifth 0.6989 (ceiling
  0.75; gains 0.30)
- Pure-Python FFT cost: 0.84 s of compute per second of audio
- Tests: 36 / 36 green, including all negative controls

## Listening check

No human ear listened to the demo vocal in this run. In place of
an ear: all 17 syllable windows carry speech energy (RMS
0.05-0.12), peak 0.82, no clipping; a local speech recognizer
transcribed the shipped vocal as "But now stay tall and find we
for what life is like now." against the lyric "Rise up now stand
tall in the fire we carry the light through the long night", about
4 of 17 words correct. That is the same intelligibility band as
the raw unmorphed lead, so the shipped processing does not destroy
the words further, but the vocal is choppy by design: each
syllable is spoken in isolation, so the words come out staccato.
Stronger morphing (0.5) and louder harmony (0.45 each) were
measured and rejected after the recognizer fell to about 1 of 17
words. Listen to `demo/out/vocal.wav` yourself; the recognizer is
a weak instrument and this check is a measurement, not an ear.

## Claims and proofs

- A reference voice can be analyzed by STFT into a timbre
  signature and morphed onto another vocal offline, without a
  neural network: PROVEN. `test_timbre.py`: signature stability,
  morphing direction measured (envelope distance 1.2625 to
  1.1010), STFT round-trip error 0.0000.
- Lyrics plus an emotion label drive a vocal line, each syllable
  on its melody note's onset: PROVEN. `test_vocal_cli.py` onset
  alignment test (0.0 ms); demo render, 17 syllables, length
  match 0.000 s.
- A harmony layer generates backing vocals from the lead, mixed
  without frequency masking: PROVEN in compositional form.
  Mix report measures per-voice spectral overlap (0.6994,
  0.6989, under the 0.75 ceiling). Audio pitch-shifting of the
  lead vocal is UNPROVEN and not claimed; it is a named v1.1
  candidate.
- A genre engine generates authentic rhythmic, harmonic, and
  instrumentation structures across 50+ genres as playable MIDI:
  UNPROVEN as stated (50+). PROVEN for the 12 shipped profiles:
  `test_genre_midi.py` proves every shipped profile generates
  parseable MIDI with a tempo event. The 50+ target is future work.
- The whole studio runs fully offline on a local machine:
  PROVEN. Stdlib only; no network call in the package; the test
  suite runs offline. The voice model loads from a local file.

## Deferred, on the record

Singing-capable voice model (VITS plus HiFi-GAN); optional NumPy
DSP path (decided by the measured 0.84 s/s cost, not yet needed);
audio pitch-shifting of the vocal (phase vocoder); real-time and
GPU cloning; NeuroBeat Studio integration; automatic lyric
generation; EEG emotional mapping and RAVE/DDSP hybrids. None of
these is claimed in v1.
