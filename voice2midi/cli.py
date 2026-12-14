"""Command-line entry point: `python -m voice2midi <INPUT>`."""

import argparse
import sys
from pathlib import Path

from .core import CoreError, MidiOptions, NoteConfig, PitchConfig
from .decode import load_mono
from .pipeline import OutputWriteError, convert, write_outputs


def _number(kind, low=None, high=None, low_exclusive=False):
    """argparse type accepting numbers in [low, high] (or (low, high] when low_exclusive)."""

    def parse(text: str):
        try:
            value = kind(text)
        except ValueError:
            raise argparse.ArgumentTypeError(f"invalid {kind.__name__} value: {text!r}") from None
        too_low = low is not None and (value <= low if low_exclusive else value < low)
        too_high = high is not None and value > high
        if too_low or too_high:
            lower = "" if low is None else f"{'>' if low_exclusive else '>='} {low}"
            upper = "" if high is None else f"<= {high}"
            raise argparse.ArgumentTypeError(
                f"{text} is out of range (must be {' and '.join(p for p in (lower, upper) if p)})"
            )
        return value

    return parse


def build_parser() -> argparse.ArgumentParser:
    pitch, note, midi = PitchConfig(), NoteConfig(), MidiOptions()
    parser = argparse.ArgumentParser(
        prog="python -m voice2midi",
        description="Convert a monophonic vocal recording to MIDI, CSV pitch curve, and PNG chart.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("input", metavar="INPUT", help="WAV, FLAC, or MP3 file")
    parser.add_argument(
        "-o", "--output-dir", metavar="DIR", default=argparse.SUPPRESS,
        help="directory for outputs (default: next to INPUT)",
    )
    parser.add_argument(
        "--pitch-bend", action="store_true", help="add pitch bend events to keep slides and vibrato"
    )
    parser.add_argument(
        "--bend-range", type=_number(int, 1, 24), default=midi.bend_range, metavar="1-24",
        help="pitch bend range in semitones",
    )
    parser.add_argument(
        "--fmin", type=_number(float, 0, low_exclusive=True), default=pitch.fmin_hz, metavar="HZ",
        help="lowest pitch to detect",
    )
    parser.add_argument(
        "--fmax", type=_number(float, 0, low_exclusive=True), default=pitch.fmax_hz, metavar="HZ",
        help="highest pitch to detect",
    )
    parser.add_argument(
        "--voicing-threshold", type=_number(float, 0, 1), default=note.voicing_threshold,
        metavar="0-1", help="minimum voicing confidence for a frame to count as sung",
    )
    parser.add_argument(
        "--split-cents", type=_number(float, 0, low_exclusive=True), default=note.split_cents,
        metavar="CENTS", help="pitch change that starts a new note",
    )
    parser.add_argument(
        "--min-note-ms", type=_number(float, 0, low_exclusive=True), default=note.min_note_ms,
        metavar="MS", help="shortest note kept, and how long a pitch change must last",
    )
    return parser


def _error(path: Path, reason: object) -> int:
    print(f"error: {path}: {reason}", file=sys.stderr)
    return 1


def _warn(message: str) -> None:
    print(f"warning: {message}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    args = build_parser().parse_args(argv)

    input_path = Path(args.input)
    output_dir = Path(args.output_dir) if "output_dir" in args else input_path.parent
    if not input_path.is_file():
        return _error(input_path, "file not found")
    if not output_dir.is_dir():
        return _error(output_dir, "output directory does not exist")

    try:
        mono, sample_rate = load_mono(str(input_path))
    except (RuntimeError, OSError, ValueError) as exc:
        return _error(input_path, f"cannot decode audio ({exc})")

    midi_options = MidiOptions(pitch_bend=args.pitch_bend, bend_range=args.bend_range)
    try:
        result = convert(
            mono,
            sample_rate,
            PitchConfig(fmin_hz=args.fmin, fmax_hz=args.fmax),
            NoteConfig(
                voicing_threshold=args.voicing_threshold,
                split_cents=args.split_cents,
                min_note_ms=args.min_note_ms,
            ),
            midi_options,
        )
    except CoreError as exc:
        return _error(input_path, exc)

    try:
        written = write_outputs(output_dir, input_path.stem, result)
    except OutputWriteError as exc:
        return _error(exc.path, exc.reason)
    for path in written:
        print(path)
    print(f"notes: {len(result.notes)}")

    report = result.report
    if report.clamped_frames:
        _warn(
            f"{report.clamped_frames} pitch bend frames exceeded +-{midi_options.bend_range} "
            "semitones and were clamped (try a larger --bend-range)"
        )
    if not result.notes:
        _warn("zero notes transcribed")
    return 0
