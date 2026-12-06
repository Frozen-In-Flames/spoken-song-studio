# Spoken Song Studio

An offline studio that turns lyrics and an emotion into a finished
song in Aries Hilton's own voice: spectral timbre cloning gives the
vocal his timbre, a spoken-melody delivery puts his lyric syllables
on the melody's exact onsets, a harmony layer adds backing voices,
and a procedural genre engine writes the arrangement as real MIDI
across 12 style profiles. All without the cloud, without an API,
and without another artist's voice. The song, the voice, and the
studio all live on the same local machine, and the voice in it is
his own.

**Spoken, not sung.** The voice model is a speech model with no
pitch input, so the vocal line speaks lyric syllables at exact
melody-note onsets, in his cloned timbre. Nothing in this repo
claims the vocal is sung. A singing-capable model is future work;
this studio earns the word "sung" only when a model exists that
sings.

Source: Astral Gateway edition 387, "Offline Voice Cloner With
MIDI Composer" (Nov 7, 2025). The article's VITS singing
synthesizer and HiFi-GAN vocoder are real architectures, correctly
cited here as Kim et al. (2021) and Kong et al. (2020); no such
model exists in this workspace, so v1 speaks the melody instead.
The article's "(Verified)" and "world's first" labels are
unproven and are not carried into this repo. Every claim below is
labeled with its proof, or labeled unproven.

## Install

Stdlib only. Python 3.10 or newer, no dependencies for composing
MIDI, analyzing timbre, or running the tests.

```sh
pip install spoken-song-studio
```

Rendering the spoken vocal needs the voice model, installed once:

```sh
pip install "spoken-song-studio[voice]"   # piper-tts
```

The model itself lives in its own repo,
[Frozen-In-Flames/aries-voice-tts](https://github.com/Frozen-In-Flames/aries-voice-tts),
and is never vendored here. Point at it with `--model`, or place
the repo beside this one; the default model path is
`../aries-voice-tts/model/aries-hilton.onnx`.

## Use

```sh
spoken-song --input lyrics.txt --emotion triumphant --tempo 120 --genre trap
```

This writes `out/vocal.wav` (spoken vocal, timbre-morphed when a
profile is given), `out/song.mid` (genre-aware MIDI composition),
and `out/mix_report.json` (tempo, emotion parameters, profile used,
per-voice gains, measured spectral overlap).

```sh
spoken-song profile build reference.wav -o voice-profile.json
spoken-song --input lyrics.txt --emotion haunted --genre synthwave \
  --profile voice-profile.json --output-dir out
spoken-song --midi-only --input lyrics.txt --genre jazz
spoken-song genres
```

A syllable that would overrun its note is cut at the next onset.
Emotion drives tempo, energy, reverb emphasis, and arrangement
density. It does not drive vocal pitch or vibrato, because the
model takes no pitch input.

## What v1 is

- **Spectral timbre cloning** (`spoken_song/timbre.py`):
  `SpectralVoiceAnalyzer` and `VoiceTimbreCloner`, as the article
  names them. STFT analysis of a reference recording of Aries's
  own voice extracts a timbre signature (formant peaks, spectral
  envelope via cepstral smoothing, dynamic range, time-varying
  envelopes), stored as a versioned JSON voice profile. The cloner
  morphs a target vocal's spectra toward the reference by
  frequency-domain blending. FFT is pure Python (radix-2, stdlib
  only). A reference that is not a voice (a drum loop, a tone) is
  rejected with a recorded error.
- **Spoken-melody vocal delivery** (`spoken_song/vocal.py`): the
  Spoken Melody Export mechanism from Collaborative MIDI, extended
  from note names to lyric syllables. Each syllable is spoken by
  aries-voice-tts at its melody note's onset. The model is invoked
  with text only; a test asserts the call carries no pitch
  argument.
- **Emotion mapping** (`spoken_song/emotion.py`): Tender, Haunted,
  Triumphant (the article's three) plus Hopeful and Defiant.
- **Procedural genre engine** (`spoken_song/genre.py`): 12
  `GenreProfile` objects, each fully specified and each proven to
  generate valid MIDI by test: Trap, Synthwave, Cyberpunk, Jazz,
  Folk, Metal, Nu Metal, Emo, Grunge, Shoegaze, Boom Bap, Drill.
  The article's "50+" is the target, not the v1 claim.
- **MIDI composer** (`spoken_song/compose.py`): melody, harmony,
  bass, and drums with swing, written by a stdlib struct-packing
  MIDI writer. The melody track is the track the vocal speaks
  over, so MIDI and vocal share one grid.
- **Harmony** (`spoken_song/harmony.py`): backing vocals as
  additional spoken-syllable voices at harmony-note onsets, with
  micro-timing offsets and spectral-aware mixing. Audio
  pitch-shifting of the lead vocal is not in v1; harmony is
  compositional, and the phase-vocoder candidate is recorded for
  v1.1.
- **CLI** (`spoken-song`): mirrors the article's `offline-song`
  interface, renamed to match the shipped name.

## What v1 is not

- Not singing: no pitch-matched render, no melody-conditioned
  synthesis, no VITS or HiFi-GAN model.
- Not any other voice: timbre cloning from Aries's own recordings
  only. No other artist's timbre, no blending between artists, no
  network-fetched reference. The article's "Artist Timbre
  Recreation" application is not built.
- Not ingestion, search, or federation: the Audio Ingestion
  Pipeline is the library and analysis layer; this studio consumes
  its outputs and re-implements nothing from it except the small
  MIDI-writer pattern.
- Not royalties: no royalty, payout, or earnings code. That is the
  Data Royalty Pool's job.
- Not lyric generation, real-time cloning, or GPU cloning.

## Measured numbers (v1.0.0 verification pass)

Real-voice pass, Dec 1, 2026: timbre profile built from Aries's
own spoken recording `corpus/C1.wav` (2.82 s, 44100 Hz); demo lyric
(17 syllables), Trap, Triumphant, 120 bpm requested (143 bpm
effective after the emotion factor).

- STFT round-trip reconstruction error: 0.0000 relative RMS (middle
  80% of a 2 s real clip; essentially exact)
- Timbre profile from C1: formants 344 / 1421 / 3445 Hz, dynamic
  range 55.78 dB, 239 frames analysed in 1.42 s
- Spectral distance to the reference before / after morphing:
  1.2625 / 1.1010 at morph strength 0.3 (envelope distance, shape
  only; a 13% move toward the reference)
- Spoken-melody onset alignment error, measured on the rendered
  vocal (first sample reaching 10% of each syllable window's peak
  against the grid onset): max 389.8 ms, mean 244.3 ms across the
  17 demo syllables. Sample placement is exact; the voice model's
  syllable attacks are not. The v1.0.0 figure of 0.0 ms was true
  by construction and has been withdrawn; the mix report now
  carries the measured per-syllable errors.
- Rendered vocal length vs MIDI grid length: 7.133 s vs 7.133 s,
  difference 0.000 s
- Harmony spectral overlap: third 0.6994, fifth 0.6989 (ceiling
  0.75; gains held at 0.30)
- Pure-Python FFT cost: 0.84 s of compute per second of audio for
  STFT plus ISTFT; profile build 1.42 s for 2.82 s of reference
- Tests: 41 / 41 green, including all negative controls

## Listening check

No human ear listened to the demo vocal in this run, and the
release notes say so plainly. In place of an ear, the vocal was
checked two ways. First, per-syllable energy: all 17 syllable
windows carry speech energy (RMS 0.05-0.12), none is silent, the
peak is 0.82 with no clipping. Second, a speech recognizer
(faster-whisper tiny, local, one CPU thread) transcribed the
shipped vocal as "But now stay tall and find we for what life is
like now." against the lyric "Rise up now stand tall in the fire
we carry the light through the long night": about 4 of 17 words
come back correct, including "now", "stay tall", and "we". That
is the same intelligibility band as the raw unmorphed lead
(about 5 of 17), so the shipped processing does not destroy the
words further, but the vocal is choppy by design: each syllable
is spoken in isolation, so coarticulation is lost and the words
come out staccato. Stronger morphing (0.5) and louder harmony
(0.45 each) were measured and rejected: the recognizer fell to
about 1 of 17 words. Aries should listen to `demo/out/vocal.wav`
himself; the recognizer is a weak instrument and this check is a
measurement, not an ear.

## Claims and proofs

| Claim | Status | Proof |
| --- | --- | --- |
| A reference voice can be analyzed by STFT into a timbre signature and morphed onto another vocal offline, without a neural network | Proven | `test_timbre.py`: signature stability, morphing direction measured (distance decreases), STFT round-trip |
| Lyrics plus an emotion label drive a vocal line, each syllable on its melody note's onset | Proven as placed; energy onsets measured, not exact (max 389.8 ms on the demo render) | `test_vocal_cli.py`: onset measurement tests (a 30 ms delayed attack measures at 30 ms); demo mix report |
| A harmony layer generates backing vocals from the lead, mixed without frequency masking | Proven (compositional form) | `harmony.py` mix report: per-voice spectral overlap measured; audio pitch-shift of the lead is unproven and not claimed |
| A genre engine generates authentic rhythmic, harmonic, and instrumentation structures across 50+ genres as playable MIDI | Unproven as stated (50+); proven for the 12 shipped profiles | `test_genre_midi.py`: every shipped profile generates parseable MIDI; the 50+ target is future work |
| The whole studio runs fully offline on a local machine | Proven | stdlib only; no network call in the package; tests run offline |

## Demo

Live demo: https://frozen-in-flames.github.io/spoken-song-studio/

The demo page plays the shipped demo render: the vocal stem and
the mixed song, separately and together, the exact WAV files in
`demo/out/`. Published December 6, 2026; with the demo operating
where a listener can open it, this closes the register gap:
TRL 6 to TRL 7 in the Dec 6, 2026 TRL register.

```sh
sh demo/run_demo.sh trap triumphant
```

A fixture lyric plus an emotion plus a genre, run through
`spoken-song`, producing the spoken vocal WAV, the mixed song
WAV (the composed arrangement rendered to audio under the vocal
by `spoken_song/arrangement.py`), the MIDI composition, and the
JSON mix report. The MIDI opens in a DAW (or is parsed by the
test reader) and the note grid matches the vocal onsets.

## License

Apache-2.0. See `LICENSE`.
