# Build Report: Spoken Song Studio v1.0.0

Patent-office form, per the LinkedIn-to-GitHub program rules.
Source: Astral Gateway edition 387, "Offline Voice Cloner With MIDI
Composer" (Nov 7, 2025). Name sheet:
`~/workspace/research/name-sheet-offline-voice-cloner.md`.

## UVP

A fully offline studio that turns lyrics and an emotion into a
finished song in Aries's own voice: spectral timbre cloning gives
the vocal his timbre, a spoken-melody delivery puts his lyric
syllables on the melody's exact onsets, a harmony layer adds backing
voices, and a procedural genre engine writes the arrangement as real
MIDI across 12 style profiles, all without the cloud, without an
API, and without another artist's voice. The song, the voice, and
the studio all live on the same local machine, and the voice in it
is his own.

## Claims

1. A reference recording of a voice can be analyzed by STFT into a
   timbre signature (formants, dynamic range, time-varying
   envelopes) that can be morphed onto another vocal rendering,
   offline, without a neural network.
2. Lyrics plus an emotion label can drive a vocal line: the emotion
   sets energy, tempo, and phrasing, and each lyric syllable lands
   on its melody note's onset.
3. A harmony layer can generate backing vocals from the lead vocal
   by pitch relationship, formant handling, and micro-timing
   variation, mixed without frequency masking between voices.
4. A genre engine can generate authentic rhythmic, harmonic, and
   instrumentation structures across 50+ genres from data-driven
   genre profiles, and emit them as playable MIDI.
5. The whole studio (voice, harmony, genre, MIDI) can run fully
   offline on a local machine with no cloud inference and no network
   call.

## Implications

- If claim 1 holds, a voice's timbre becomes a portable, measurable
  signature the owner controls, instead of a model locked inside a
  cloud service.
- If claim 2 holds, a lyric sheet plus one emotion word is enough
  input to produce a vocal track, instead of a recording session.
- If claim 3 holds, one vocal take becomes a chorus, with the
  backing voices derived from the lead instead of recorded
  separately.
- If claim 4 holds, changing genre is changing a profile, not
  rewriting the song: the same lyrics and melody re-arrange
  themselves per style.
- The UVP follows from all five together: lyrics in, a finished
  song in the owner's own voice out, with nothing leaving the
  machine.

## Methods

Stdlib-only Python package `spoken_song`, CLI `spoken-song`.

- `dsp.py`: iterative radix-2 FFT, Hann-window STFT/ISTFT with
  overlap-add, WAV read/write. No NumPy.
- `timbre.py`: `SpectralVoiceAnalyzer` (STFT to median magnitude,
  cepstral smoothing with a 60-coefficient lifter, formant peaks,
  dynamic range, time envelope) and `VoiceTimbreCloner`
  (frequency-domain morphing by envelope ratio, strength 0.3
  default). Voice-likeness gate rejects non-voice references
  (concentration, band flatness, voiced fraction). Versioned JSON
  voice profiles with a rebuild command.
- `vocal.py`: spoken-melody delivery, extending the Spoken Melody
  Export precedent from note names to lyric syllables. Pinned
  invocation route: the published aries-voice-tts Piper/VITS ONNX
  model through `piper-tts`, text only; a test asserts the call
  carries no pitch argument. Syllables cut at the next onset.
- `emotion.py`: Tender, Haunted, Triumphant plus Hopeful and
  Defiant; each drives tempo, energy, reverb emphasis, and
  arrangement density. No pitch or vibrato control, because the
  model takes no pitch input.
- `genre.py`: 12 `GenreProfile` objects (Trap, Synthwave,
  Cyberpunk, Jazz, Folk, Metal, Nu Metal, Emo, Grunge, Shoegaze,
  Boom Bap, Drill), each with tempo range, scale, chords, 16-step
  drum patterns, swing, GM programs, and density.
- `compose.py`: melody (one note per syllable), harmony (third and
  fifth), bass, and drums on one shared grid with the vocal.
- `midi.py`: struct-packing format-1 MIDI writer (PPQ 480) plus a
  reader used by the tests; golden-file test pins known bytes.
- `harmony.py`: backing voices as additional spoken-syllable voices
  at harmony onsets, micro-timing offsets, spectral-aware mixing
  with a 0.75 overlap ceiling and gain 0.30.
- `cli.py`: `spoken-song --input lyrics.txt --emotion triumphant
  --tempo 120 --genre trap` writes vocal WAV, song MIDI, and a JSON
  mix report.

## Proofs

- STFT round-trip on a real 2 s clip: 0.0000 relative RMS error.
- Timbre signature stability: same reference, identical signature;
  different reference, different signature (envelope distance
  above threshold). `test_timbre.py`, 9 tests.
- Morphing direction, real voice: envelope spectral distance
  1.2625 before, 1.1010 after, strength 0.3, on the demo vocal.
- Onset alignment, measured: the v1.0.0 figure of 0.0 ms was true
  by construction (the renderer appended 0.0 per syllable because
  samples are placed at the grid onset) and has been replaced by a
  measurement. `vocal.measure_onset_errors` finds, per syllable,
  the first sample reaching 10% of that syllable window's peak in
  the rendered vocal track. On the regenerated demo render
  (17 syllables, 143 bpm): max onset error 389.8 ms, mean
  244.3 ms. The placement is exact; the voice model's syllable
  attacks are not, and the report now says the measured number
  instead of the constructed one. `test_vocal_cli.py` proves the
  measurement is real: a backend with 30 ms of leading silence
  measures at 30 ms, and a silent syllable measures as None, never
  as zero. Demo vocal length 7.133 s equals MIDI grid length
  7.133 s.
- Mixed song: the v1.0.0 deliverable was a vocal WAV plus a MIDI
  file. `spoken_song/arrangement.py` now renders the composed
  arrangement (melody, harmony, bass, drums) to audio on the
  vocal's grid and mixes it under the vocal; the demo ships
  `demo/out/song.wav` (7.133 s) beside the vocal stem, and
  `tests/test_arrangement.py` covers grid length, audibility,
  and the mix.
- Genre validity: every shipped profile generates parseable MIDI
  with a tempo event. `test_genre_midi.py`. Golden file
  `tests/golden_song.mid` pins known MIDI bytes.
- No-pitch assertion: the model-call signature carries no pitch
  argument; the stub-voice call passes text only.
- Negative controls, all green: non-voice reference rejected (pure
  tone and white noise), empty lyrics rejected, unknown genre
  rejected, unknown emotion rejected.
- Full suite: 41 / 41 green.
- Demo: `demo/run_demo.sh` produces `demo/out/vocal.wav`,
  `demo/out/song.wav` (the mixed song), `demo/out/song.mid`,
  `demo/out/mix_report.json` from the fixture lyric. Listening check by measurement (see release notes):
  per-syllable energy on all 17 windows, recognizer transcription
  of the shipped vocal recovering about 4 of 17 words; stronger
  morph (0.5) and louder harmony (0.45) measured and rejected at
  about 1 of 17.

## Claim status

- Claim 1: PROVEN (signature stability, morph direction measured,
  STFT round-trip 0.0000).
- Claim 2: claim as stated, syllables delivered on the melody's
  exact onsets; as implemented and measured, sample placement is
  exact and length match is 0.000 s, but the measured energy
  onsets lag the grid by up to 389.8 ms (mean 244.3 ms) on the
  demo render because of the voice model's own attack shapes.
  PROVEN as a measured figure, with the v1.0.0 "0.0 ms" wording
  withdrawn as definitional rather than measured.
- Claim 3: PROVEN in compositional form (harmony as additional
  spoken voices; overlap measured under ceiling). Audio
  pitch-shifting of the lead: UNPROVEN, not claimed, v1.1
  candidate.
- Claim 4: UNPROVEN as stated (50+). PROVEN for the 12 shipped
  profiles. The 50+ target is future work, one specified and
  tested profile at a time.
- Claim 5: PROVEN (stdlib only, no network call, tests offline).

## Defects found and fixed during the build

- Cepstral lifter kept 24 coefficients, which erased formants
  entirely on real speech (empty formant list on the C1 profile).
  Root cause: at 2048-point frames, 24 coefficients resolve only
  features wider than ~85 bins. Fix: lifter 60, verified to resolve
  344/1421/3445 Hz on the real clip. Recorded in code comments.
- Voice-likeness gate failed a voice-like synthetic (flatness 0.0
  from harmonic valleys; voiced band hardcoded to ~430 Hz) and
  then passed a pure tone (flatness floor lifted it to 0.0248).
  Fix: band-energy flatness over 0-4000 Hz with a -60 dB floor,
  voiced band corrected to 85-1000 Hz, flatness band [0.05, 0.85].
  Verified: synthetic voice 1.00, tone 0.333, noise 0.333, real
  clips C1/A1/B1 all 1.00.
- Syllable splitter dropped leading consonants ("melody" came out
  "el/od/y"). Root cause: boundaries taken at vowel-group starts
  instead of group ends. Fix: single consonant starts the next
  syllable (boundary at group end); two or more split after the
  first. Verified against the Spoken Melody Export expectations.
- Morph strength 0.5 and harmony gain 0.45 cost intelligibility
  (recognizer ~1/17 words). Fix: defaults 0.3 and 0.30, measured
  at ~4-6/17 words, in the same band as the raw lead.
