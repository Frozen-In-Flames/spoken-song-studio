"""MIDI writer and a small reader, stdlib struct packing.

Format 1, one conductor track plus one track per channel, PPQ 480.
The writer follows the struct-packing pattern already proven in
the Audio Ingestion Pipeline. The reader exists so tests can prove
a generated file parses: it returns note events, not a full
sequencer.
"""

import struct

PPQ = 480


def _vlq(value):
    """Encode an integer as a MIDI variable-length quantity."""
    if value < 0:
        raise ValueError("VLQ cannot be negative")
    out = [value & 0x7F]
    value >>= 7
    while value:
        out.append(0x80 | (value & 0x7F))
        value >>= 7
    return bytes(reversed(out))


def _track_header(rendered):
    return b"MTrk" + struct.pack(">I", len(rendered)) + rendered


class MidiTrack:
    """One track: a list of (delta_ticks, bytes) events."""

    def __init__(self):
        self.events = []

    def add(self, delta, data):
        self.events.append((delta, data))

    def meta(self, delta, kind, payload):
        self.add(delta, b"\xff" + bytes([kind]) + _vlq(len(payload))
                 + payload)

    def tempo(self, delta, bpm):
        usec = int(round(60_000_000 / bpm))
        self.meta(delta, 0x51, struct.pack(">I", usec)[1:])

    def program(self, delta, channel, program):
        self.add(delta, bytes([0xC0 | channel, program & 0x7F]))

    def note_on(self, delta, channel, pitch, velocity):
        self.add(delta, bytes([0x90 | channel, pitch & 0x7F,
                               velocity & 0x7F]))

    def note_off(self, delta, channel, pitch, velocity=0):
        self.add(delta, bytes([0x80 | channel, pitch & 0x7F,
                               velocity & 0x7F]))

    def end(self):
        self.add(0, b"\xff\x2f\x00")

    def render(self):
        out = bytearray()
        for delta, data in self.events:
            out += _vlq(delta)
            out += data
        return bytes(out)


def write_midi(tracks, bpm, path):
    """Write a format-1 MIDI file from a list of MidiTrack objects."""
    for track in tracks:
        track.end()
    header = (b"MThd" + struct.pack(">IHHH", 6, 1, len(tracks), PPQ))
    body = header
    for track in tracks:
        body += _track_header(track.render())
    with open(path, "wb") as f:
        f.write(body)
    return path


def write_midi_bytes(tracks):
    """Same as write_midi, but return the bytes (for golden tests)."""
    for track in tracks:
        track.end()
    header = (b"MThd" + struct.pack(">IHHH", 6, 1, len(tracks), PPQ))
    body = bytearray(header)
    for track in tracks:
        body += _track_header(track.render())
    return bytes(body)


# ---------------------------------------------------------------- reader


def parse_midi(data):
    """Parse a MIDI file into a list of (track, event) dicts.

    Only note on/off, program change, and tempo meta events are
    decoded; anything else is skipped by length. Enough to prove a
    generated file is playable and its grid is what we wrote.
    """
    if data[:4] != b"MThd":
        raise ValueError("not a MIDI file (bad MThd header)")
    _hlen, fmt, ntracks, ppq = struct.unpack(">IHHH", data[4:14])
    if fmt not in (0, 1):
        raise ValueError("unsupported MIDI format %d" % fmt)
    pos = 14
    events = []
    for track_no in range(ntracks):
        if data[pos:pos + 4] != b"MTrk":
            raise ValueError("bad MTrk header on track %d" % track_no)
        length = struct.unpack(">I", data[pos + 4:pos + 8])[0]
        pos += 8
        end = pos + length
        tick = 0
        running = None
        while pos < end:
            delta, pos = _read_vlq(data, pos)
            tick += delta
            status = data[pos]
            if status < 0x80:
                status = running
            else:
                pos += 1
                running = status
            kind = status & 0xF0
            channel = status & 0x0F
            if kind in (0x80, 0x90, 0xA0, 0xB0, 0xE0):
                a, b = data[pos], data[pos + 1]
                pos += 2
                if kind == 0x90 and b > 0:
                    events.append({"track": track_no, "tick": tick,
                                   "type": "note_on", "channel": channel,
                                   "pitch": a, "velocity": b})
                elif kind in (0x80, 0x90):
                    events.append({"track": track_no, "tick": tick,
                                   "type": "note_off", "channel": channel,
                                   "pitch": a, "velocity": b})
            elif kind == 0xC0 or kind == 0xD0:
                a = data[pos]
                pos += 1
                events.append({"track": track_no, "tick": tick,
                               "type": "program", "channel": channel,
                               "program": a})
            elif status == 0xFF:
                mtype = data[pos]
                pos += 1
                mlen, pos = _read_vlq(data, pos)
                payload = data[pos:pos + mlen]
                pos += mlen
                if mtype == 0x51 and mlen == 3:
                    usec = struct.unpack(">I", b"\x00" + payload)[0]
                    events.append({"track": track_no, "tick": tick,
                                   "type": "tempo",
                                   "bpm": 60_000_000 / usec})
                elif mtype == 0x2F:
                    break
            elif status in (0xF0, 0xF7):
                mlen, pos = _read_vlq(data, pos)
                pos += mlen
            else:
                raise ValueError("unsupported MIDI status 0x%02x" % status)
        pos = end
    return {"ppq": ppq, "tracks": ntracks, "events": events}


def _read_vlq(data, pos):
    value = 0
    while True:
        byte = data[pos]
        pos += 1
        value = (value << 7) | (byte & 0x7F)
        if not byte & 0x80:
            return value, pos
