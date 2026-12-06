#!/bin/sh
# Demo walkthrough for Spoken Song Studio v1.0.0.
# A fixture lyric plus an emotion plus a genre, run through
# spoken-song, producing the spoken vocal WAV, the mixed song
# WAV, the MIDI composition, and the JSON mix report.
#
# Usage: sh demo/run_demo.sh [genre] [emotion]
# Defaults: trap / triumphant. Needs the voice model
# (pip install "spoken-song-studio[voice]") and the
# aries-voice-tts model at ../aries-voice-tts/model/aries-hilton.onnx.
set -e
cd "$(dirname "$0")/.."
GENRE="${1:-trap}"
EMOTION="${2:-triumphant}"

# Prefer a venv that has piper-tts installed, else system python.
if [ -x ../.venvs/spoken-song-studio/bin/python ]; then
  PY=../.venvs/spoken-song-studio/bin/python
else
  PY=python3
fi

echo "== Spoken Song Studio demo =="
echo "lyrics: demo/lyrics.txt"
echo "genre:  $GENRE"
echo "emotion: $EMOTION"
echo

$PY -m spoken_song profile build \
  ../aries-voice-tts/corpus/C1.wav \
  -o demo/voice-profile.json

$PY -m spoken_song --input demo/lyrics.txt \
  --emotion "$EMOTION" --tempo 120 --genre "$GENRE" \
  --profile demo/voice-profile.json \
  --output-dir demo/out

echo
echo "== Outputs =="
ls -l demo/out/
echo
echo "== Mix report =="
cat demo/out/mix_report.json
