"""Standard MIDI File encoding (format 0, 480 PPQ, fixed 120 BPM)."""

import math
import struct

from .types import InvalidConfigError, MidiOptions, MidiReport, Note, PitchCurve

PPQ = 480
TEMPO_US_PER_QUARTER = 500_000  # 120 BPM
TICKS_PER_SECOND = PPQ * 1_000_000 / TEMPO_US_PER_QUARTER  # 960
CHANNEL = 0  # MIDI channel 1
BEND_MAX = 8191
BEND_CENTER = 8192

# Ordering of events that share a tick.
_NOTE_OFF, _BEND_RESET, _SETUP, _BEND, _NOTE_ON = range(5)


def seconds_to_ticks(seconds: float) -> int:
    return int(round(seconds * TICKS_PER_SECOND))


def pitch_bend_value(deviation_cents: float, bend_range: int) -> tuple[int, bool]:
    """Signed bend value for a deviation, and whether it had to be clamped."""
    limit = bend_range * 100.0
    clamped = abs(deviation_cents) > limit
    value = int(round(deviation_cents / limit * BEND_MAX))
    return max(-BEND_MAX, min(BEND_MAX, value)), clamped


def _varlen(value: int) -> bytes:
    out = [value & 0x7F]
    value >>= 7
    while value:
        out.append((value & 0x7F) | 0x80)
        value >>= 7
    return bytes(reversed(out))


def _bend_bytes(value: int) -> bytes:
    raw = value + BEND_CENTER
    return bytes([0xE0 | CHANNEL, raw & 0x7F, (raw >> 7) & 0x7F])


def _cc(control: int, value: int) -> bytes:
    return bytes([0xB0 | CHANNEL, control, value])


def encode_midi(
    notes: list[Note], curve: PitchCurve, opts: MidiOptions = MidiOptions()
) -> tuple[bytes, MidiReport]:
    if not 1 <= opts.bend_range <= 24:
        raise InvalidConfigError(f"bend range must be 1-24 semitones, got {opts.bend_range}")

    # (tick, order, sequence, payload)
    events: list[tuple[int, int, int, bytes]] = []

    def add(tick: int, order: int, payload: bytes) -> None:
        events.append((tick, order, len(events), payload))

    add(0, _SETUP, b"\xff\x51\x03" + TEMPO_US_PER_QUARTER.to_bytes(3, "big"))
    clamped_frames = 0
    if opts.pitch_bend:
        for control, value in ((101, 0), (100, 0), (6, opts.bend_range), (38, 0)):
            add(0, _SETUP, _cc(control, value))

    for note in notes:
        on_tick = seconds_to_ticks(note.start_s)
        off_tick = seconds_to_ticks(note.end_s)
        add(on_tick, _NOTE_ON, bytes([0x90 | CHANNEL, note.pitch, note.velocity]))
        add(off_tick, _NOTE_OFF, bytes([0x80 | CHANNEL, note.pitch, 0]))
        if not opts.pitch_bend:
            continue
        # Frames sit at i * hop_s, so the note's frames are a contiguous index range.
        first = max(0, math.ceil(note.start_s / curve.hop_s - 1e-9))
        last = min(len(curve.frames), math.ceil(note.end_s / curve.hop_s - 1e-9) + 1)
        for frame in curve.frames[first:last]:
            if not note.start_s <= frame.time_s < note.end_s or frame.midi_cents is None:
                continue
            value, clamped = pitch_bend_value(frame.midi_cents - note.pitch * 100.0, opts.bend_range)
            clamped_frames += clamped
            add(max(on_tick, seconds_to_ticks(frame.time_s)), _BEND, _bend_bytes(value))
        add(off_tick, _BEND_RESET, _bend_bytes(0))

    events.sort()
    track = bytearray()
    last_tick = 0
    for tick, _, _, payload in events:
        track += _varlen(tick - last_tick) + payload
        last_tick = tick
    track += _varlen(0) + b"\xff\x2f\x00"

    header = b"MThd" + struct.pack(">IHHH", 6, 0, 1, PPQ)
    data = header + b"MTrk" + struct.pack(">I", len(track)) + bytes(track)
    return data, MidiReport(clamped_frames=clamped_frames)
