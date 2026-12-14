"""Minimal Standard MIDI File reader for assertions in tests."""

import struct


def read_midi(data: bytes) -> dict:
    """Parse a single-track SMF into header fields and (tick, event) tuples.

    Events: ("tempo", us), ("cc", ctrl, value), ("note_on", key, vel),
    ("note_off", key, vel), ("bend", signed_value), ("eot",).
    """
    assert data[:4] == b"MThd", "missing MThd"
    length, fmt, ntracks, division = struct.unpack(">IHHH", data[4:14])
    pos = 8 + length
    assert data[pos : pos + 4] == b"MTrk", "missing MTrk"
    (track_len,) = struct.unpack(">I", data[pos + 4 : pos + 8])
    pos += 8
    end = pos + track_len
    assert end == len(data), "trailing bytes after track"

    def varlen() -> int:
        nonlocal pos
        value = 0
        while True:
            byte = data[pos]
            pos += 1
            value = (value << 7) | (byte & 0x7F)
            if not byte & 0x80:
                return value

    events = []
    tick = 0
    while pos < end:
        tick += varlen()
        status = data[pos]
        pos += 1
        if status == 0xFF:
            meta = data[pos]
            pos += 1
            size = varlen()
            body = data[pos : pos + size]
            pos += size
            if meta == 0x51:
                events.append((tick, ("tempo", int.from_bytes(body, "big"))))
            elif meta == 0x2F:
                events.append((tick, ("eot",)))
            continue
        kind = status & 0xF0
        a, b = data[pos], data[pos + 1]
        pos += 2
        if kind == 0x90:
            events.append((tick, ("note_on", a, b)))
        elif kind == 0x80:
            events.append((tick, ("note_off", a, b)))
        elif kind == 0xB0:
            events.append((tick, ("cc", a, b)))
        elif kind == 0xE0:
            events.append((tick, ("bend", (a | (b << 7)) - 8192)))
        else:
            raise AssertionError(f"unexpected status 0x{status:02X}")
    assert events and events[-1][1] == ("eot",), "track must end with end-of-track"
    return {"format": fmt, "ntracks": ntracks, "division": division, "events": events}


def notes_of(midi: dict) -> list[tuple[int, int, int]]:
    """(on_tick, key, velocity) for each note-on, in order."""
    return [(t, e[1], e[2]) for t, e in midi["events"] if e[0] == "note_on"]
