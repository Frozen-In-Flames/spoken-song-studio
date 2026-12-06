"""Spoken Song Studio command line.

    spoken-song --input lyrics.txt --emotion triumphant --tempo 120 --genre trap

Outputs a spoken vocal WAV (timbre-morphed, in Aries's own voice),
a genre-aware MIDI composition, a mixed song WAV (the arrangement
rendered to audio under the vocal), and a JSON mix report whose
onset figures are measured from the rendered audio. The vocal
is spoken, never sung: the voice model is a speech model with no
pitch input.

    spoken-song profile build <reference.wav> [-o profile.json]

Builds a versioned voice-profile JSON from a reference recording
of Aries's own voice. A reference that is not a voice is rejected.
"""

import argparse
import json
import sys
import time
from pathlib import Path

from . import __version__, midi
from .arrangement import mix_song, render_arrangement
from .compose import compose_song
from .emotion import detect_emotion, get_emotion
from .genre import PROFILE_COUNT, get_genre, list_genres
from .harmony import HARMONY_GAIN, apply_echo, mix_voices
from .timbre import VoiceTimbreCloner, build_profile, load_profile
from .vocal import PiperVoiceBackend, SAMPLE_RATE, render_spoken_track
from . import dsp

DEFAULT_MODEL = (
    Path(__file__).resolve().parent.parent.parent
    / "aries-voice-tts" / "model" / "aries-hilton.onnx")


def _read_lyrics(path):
    text = Path(path).read_text(encoding="utf-8")
    if not text.strip():
        raise ValueError("lyrics file %s is empty" % path)
    return text


def cmd_song(args):
    lyrics = _read_lyrics(args.input)
    emotion = get_emotion(args.emotion) if args.emotion \
        else get_emotion(detect_emotion(lyrics))
    profile_genre = get_genre(args.genre)
    song = compose_song(lyrics, profile_genre, emotion, tempo=args.tempo)

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    midi_path = out_dir / "song.mid"
    midi.write_midi(song["tracks"], song["bpm"], midi_path)

    report = {
        "studio": "Spoken Song Studio",
        "version": __version__,
        "vocal": "spoken, not sung",
        "genre": song["genre"],
        "emotion": song["emotion"],
        "bpm": song["bpm"],
        "bars": song["bars"],
        "syllables": len(song["syllables"]),
        "total_seconds": round(song["total_seconds"], 3),
        "genre_profiles_shipped": PROFILE_COUNT,
        "midi": str(midi_path),
    }

    if args.midi_only:
        report["vocal_wav"] = None
        report["note"] = ("MIDI only: no vocal rendered. Run without "
                          "--midi-only to render the spoken vocal.")
    else:
        backend = PiperVoiceBackend(args.model)
        started = time.time()
        lead, vocal_report = render_spoken_track(
            song["syllables"], song["melody"], song["bpm"], backend)
        report["render_seconds"] = round(time.time() - started, 2)
        report["vocal"] = vocal_report

        # Harmony voices: the same syllables at the third and fifth
        # onsets, each rendered as its own spoken voice.
        harmony_voices = {}
        for role in ("third", "fifth"):
            notes = [n for n in song["harmony"] if n["role"] == role]
            voice, _ = render_spoken_track(
                song["syllables"], notes, song["bpm"], backend)
            harmony_voices[role] = (voice, HARMONY_GAIN)
        mixed, mix_report = mix_voices(lead, harmony_voices, SAMPLE_RATE)
        report["harmony"] = mix_report

        # Timbre morph, if a voice profile was supplied.
        if args.profile:
            profile = load_profile(args.profile)
            cloner = VoiceTimbreCloner(
                profile, morph_strength=profile.get("morph_strength", 0.5))
            morph_started = time.time()
            mixed, morph_report = cloner.morph(mixed, SAMPLE_RATE)
            morph_report["morph_seconds"] = round(
                time.time() - morph_started, 2)
            report["timbre_morph"] = morph_report
            report["voice_profile"] = str(args.profile)

        # Reverb emphasis from the emotion, as a multi-tap echo.
        mixed = apply_echo(mixed, SAMPLE_RATE, emotion["reverb_wet"])
        report["reverb"] = {"wet": emotion["reverb_wet"],
                            "effect": "multi-tap echo"}
        report["vocal_energy"] = round(emotion["energy"], 2)

        wav_path = out_dir / "vocal.wav"
        dsp.write_wav_mono(wav_path, mixed, SAMPLE_RATE)
        report["vocal_wav"] = str(wav_path)
        report["vocal_length_seconds"] = round(len(mixed) / SAMPLE_RATE, 3)
        report["grid_length_seconds"] = round(song["total_seconds"], 3)
        report["length_match_seconds"] = round(
            abs(len(mixed) / SAMPLE_RATE - song["total_seconds"]), 3)

        # The mixed song: the composed arrangement rendered to
        # audio and mixed under the vocal, so the deliverable is a
        # song, not a vocal stem plus a score. Onset figures in
        # this report are measured on the rendered vocal track
        # (report["vocal"]); the mix is where they are heard.
        arrangement = render_arrangement(song, SAMPLE_RATE)
        song_mix = mix_song(mixed, arrangement)
        song_path = out_dir / "song.wav"
        dsp.write_wav_mono(song_path, song_mix, SAMPLE_RATE)
        report["song_wav"] = str(song_path)
        report["song_length_seconds"] = round(
            len(song_mix) / SAMPLE_RATE, 3)
        report["mixed_song"] = {
            "arrangement": ("melody, harmony, bass, and drums "
                            "rendered from the composed note lists "
                            "by spoken_song/arrangement.py (plain "
                            "synthesized voices, not samples)"),
            "vocal_onsets": ("measured on the rendered vocal "
                             "track; see report['vocal']"),
        }

    report_path = out_dir / "mix_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("Spoken Song Studio v%s" % __version__)
    print("genre: %s  emotion: %s  tempo: %d bpm"
          % (song["genre"], song["emotion"], song["bpm"]))
    print("vocal: spoken, not sung")
    print("MIDI: %s" % midi_path)
    if report.get("vocal_wav"):
        print("vocal WAV: %s" % report["vocal_wav"])
    if report.get("song_wav"):
        print("song WAV: %s" % report["song_wav"])
    print("mix report: %s" % report_path)
    return 0


def cmd_profile(args):
    if args.profile_command == "build":
        started = time.time()
        profile = build_profile(args.reference, args.output)
        formants = ", ".join("%d Hz" % f for f, _ in profile["formants"])
        print("voice profile built from %s" % args.reference)
        print("formants: %s" % formants)
        print("dynamic range: %s dB" % profile["dynamic_range_db"])
        print("frames analysed: %d (%.2fs)"
              % (profile["frames"], time.time() - started))
        if args.output:
            print("profile: %s" % args.output)
        return 0
    raise SystemExit("unknown profile command")


def build_parser():
    parser = argparse.ArgumentParser(
        prog="spoken-song",
        description="Offline studio: lyrics and an emotion in, a spoken "
                    "song in Aries Hilton's own voice out. Spoken, not sung.")
    parser.add_argument("--version", action="version",
                        version="spoken-song " + __version__)
    # Top-level song arguments: `spoken-song --input lyrics.txt
    # --emotion triumphant --tempo 120 --genre trap` works with no
    # subcommand. The `song` subcommand takes the same options.
    parser.add_argument("--input", default=None,
                        help="lyrics text file")
    parser.add_argument("--emotion", default=None,
                        help="tender, haunted, triumphant, hopeful, defiant "
                             "(default: detected from the lyrics)")
    parser.add_argument("--tempo", type=int, default=None,
                        help="requested tempo in bpm (clamped to the genre)")
    parser.add_argument("--genre", default="trap",
                        help="genre profile (default: trap)")
    parser.add_argument("--model", default=str(DEFAULT_MODEL),
                        help="path to the aries-hilton.onnx voice model")
    parser.add_argument("--profile", default=None,
                        help="voice profile JSON for timbre morphing")
    parser.add_argument("--output-dir", default="out",
                        help="where to write vocal.wav, song.mid, "
                             "mix_report.json (default: out)")
    parser.add_argument("--midi-only", action="store_true",
                        help="compose the MIDI only, render no vocal")
    sub = parser.add_subparsers(dest="command")

    song = sub.add_parser("song", help="render a spoken song")
    song.add_argument("--input", required=True, help="lyrics text file")
    song.add_argument("--emotion", default=None,
                      help="tender, haunted, triumphant, hopeful, defiant "
                           "(default: detected from the lyrics)")
    song.add_argument("--tempo", type=int, default=None,
                      help="requested tempo in bpm (clamped to the genre)")
    song.add_argument("--genre", default="trap",
                      help="genre profile (default: trap)")
    song.add_argument("--model", default=str(DEFAULT_MODEL),
                      help="path to the aries-hilton.onnx voice model")
    song.add_argument("--profile", default=None,
                      help="voice profile JSON for timbre morphing")
    song.add_argument("--output-dir", default="out",
                      help="where to write vocal.wav, song.mid, "
                           "mix_report.json (default: out)")
    song.add_argument("--midi-only", action="store_true",
                      help="compose the MIDI only, render no vocal")
    song.set_defaults(func=cmd_song)

    prof = sub.add_parser("profile", help="voice profile commands")
    prof_sub = prof.add_subparsers(dest="profile_command")
    build = prof_sub.add_parser("build", help="build a voice profile")
    build.add_argument("reference", help="reference WAV of Aries's voice")
    build.add_argument("-o", "--output", default=None,
                       help="where to write the profile JSON")
    build.set_defaults(func=cmd_profile)

    listp = sub.add_parser("genres", help="list shipped genre profiles")
    listp.set_defaults(func=lambda a: _list_genres())
    return parser


def _list_genres():
    for p in list_genres():
        print("%-10s %3d-%3d bpm  %s" % (p.name, p.tempo_min,
                                         p.tempo_max, p.description))
    print("%d genre profiles shipped" % PROFILE_COUNT)
    return 0


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if not hasattr(args, "func"):
        if args.command is None and args.input:
            # Bare `spoken-song --input ...` form: a song render.
            args.func = cmd_song
        else:
            parser.print_help()
            return 2
    try:
        return args.func(args)
    except (ValueError, FileNotFoundError) as exc:
        print("spoken-song: %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
