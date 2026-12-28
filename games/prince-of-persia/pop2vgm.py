#!/usr/bin/env python3
"""pop2vgm.py - turn the Prince of Persia (DOS) music into VGM files.

Reads the tunes from your own copy of the game (PRINCE.DAT, MIDISND1.DAT,
MIDISND2.DAT) and plays them the way the game's own AdLib driver does: same
timer, same tempo rounding, same voice allocation, same register writes.
Worked out from PRINCE.EXE version 1.3. Python 3, no extra packages.

    python pop2vgm.py C:\\GAMES\\PRINCE -o vgm
    python pop2vgm.py C:\\GAMES\\PRINCE --list
    python pop2vgm.py C:\\GAMES\\PRINCE --tune 54 --true-tempo
"""
import argparse
import os
import struct
import sys

# What each tune is for, going by the sound names in the SDLPoP project.
NAMES = {
    24: "death", 25: "presentation", 26: "embrace", 27: "cutscene 2 4 6 12",
    28: "death in fight", 29: "meet Jaffar", 30: "big potion",
    32: "shadow", 33: "small potion", 35: "cutscene 8 9", 36: "out of time",
    37: "victory", 39: "low weight", 40: "cutscene 12 short time",
    41: "end of level", 43: "victory over Jaffar", 50: "story 2 princess",
    52: "story 4 Jaffar leaves", 53: "story 3 Jaffar comes",
    54: "main theme", 55: "story 1 absence", 56: "ending",
}

PIT_HZ = 14318180 / 12      # input clock of the PC's timer
PIT_DIVISOR = 1193181 // 240            # the sequencer asks for 240 Hz
TICK_SECONDS = PIT_DIVISOR / PIT_HZ
WRITE_SECONDS = 19e-6       # one register write, measured on a real PC
OPL_CLOCK = 3579545
VGM_RATE = 44100
DEFAULT_TEMPO = 500000


class PopError(Exception):
    pass


# ---------------------------------------------------------------- game files

def read_dat(path):
    """Return {resource id: data} for one of the game's .DAT files."""
    with open(path, "rb") as f:
        b = f.read()
    if len(b) < 8:
        raise PopError(f"{path}: too short for a game .DAT file")
    table, size = struct.unpack_from("<IH", b, 0)
    if table + size > len(b) or size < 2:
        raise PopError(f"{path}: not a Prince of Persia .DAT file")
    count = struct.unpack_from("<H", b, table)[0]
    if 2 + 8 * count > size:
        raise PopError(f"{path}: damaged resource table")
    res = {}
    for i in range(count):
        rid, off, n = struct.unpack_from("<HIH", b, table + 2 + 8 * i)
        raw = b[off:off + 1 + n]
        if len(raw) != n + 1:
            raise PopError(f"{path}: resource {rid} is cut off")
        if sum(raw) & 0xFF != 0xFF:
            raise PopError(f"{path}: resource {rid} has a wrong checksum")
        res[rid] = raw[1:]
    return res


def find_file(folder, name):
    for f in os.listdir(folder):
        if f.lower() == name.lower():
            return os.path.join(folder, f)
    raise PopError(f"{name} not found in {folder}")


def load_game(folder):
    prince = read_dat(find_file(folder, "PRINCE.DAT"))
    if 1 not in prince:
        raise PopError("PRINCE.DAT has no AdLib instruments (resource 1)")
    tunes = {}
    for name in ("MIDISND1.DAT", "MIDISND2.DAT"):
        for rid, data in read_dat(find_file(folder, name)).items():
            if data[1:5] == b"MThd":
                tunes[rid - 10000] = data[1:]
    return prince[1], dict(sorted(tunes.items()))


# -------------------------------------------------------------- AdLib driver

class AdlibDriver:
    """The game's AdLib driver. out(reg, value) receives every write."""
    VOICES = 9
    OPS = ((0, 3), (1, 4), (2, 5), (8, 11), (9, 12), (10, 13),
           (16, 19), (17, 20), (18, 21))
    FNUM = (0x1E3, 0x200, 0x21E, 0x23F, 0x261, 0x285, 0x2AB, 0x2D4,
            0x300, 0x32E, 0x35E, 0x390, 0x3C7, 0x3FF)   # FNUM[1] is C
    DRUM_OP = (0, 0x14, 0x12, 0x15, 0x11)      # by drum number 1-4
    DRUM_CHAN = (0, 7, 8, 8, 7)
    DRUM_BIT = (0x10, 8, 4, 2, 1)

    def __init__(self, out):
        self.out = out
        self.reg = bytearray(256)
        self.next_voice = 0
        self.keyreg = [0] * self.VOICES        # last value written to B0-B8
        self.instruments = [bytes(16)] * 256
        self.count = 1
        self.write(0x01, 0x00)
        self.write(0xBD, 0x00)
        self.write(0x01, 0x20)
        self.reset()

    def write(self, reg, value):
        self.reg[reg] = value
        self.out(reg, value)

    def set_instruments(self, data):
        self.count = data[0]
        self.instruments = [data[1 + 16 * i:17 + 16 * i].ljust(16, b"\0")
                            for i in range(256)]
        self.default_programs()

    def default_programs(self):
        self.enabled = 0xFFFF
        self.transpose = 0
        self.program = [i if i < self.count else 0 for i in range(16)]

    def reset(self):
        for v in range(self.VOICES):
            self.write(0xA0 + v, 0)
            self.write(0xB0 + v, 0)
        self.default_programs()
        self.note = [0] * self.VOICES          # 0 = voice is free
        self.owner = [0] * self.VOICES

    def event(self, status, d1, d2):
        kind, ch = status & 0xF0, status & 0x0F
        if kind == 0x90 and d2:
            self.note_on(ch, d1, d2)
        elif kind in (0x80, 0x90):
            self.note_off(ch, d1)
        elif kind == 0xC0:
            if d1 < self.count:
                self.program[ch] = d1
        elif kind == 0xE0:
            raise PopError("pitch bend is not supported (no tune uses it)")

    def sysex(self, d):
        """The game's own messages: transpose, switch a channel off or on."""
        if d[:3] != b"\0\0\x34" or len(d) < 6 or d[3] > 1:
            return
        if d[4] == 0:
            self.transpose = (d[5] & 0x3F) - (d[5] & 0x40)
        elif d[4] == 1:
            self.enabled &= ~(1 << (d[5] & 15))
        elif d[4] == 2:
            self.enabled |= 1 << (d[5] & 15)

    def note_on(self, ch, note, velocity):
        if not self.enabled >> ch & 1:
            return
        if self.program[ch] >= self.count:
            return
        ins = self.instruments[self.program[ch]]
        if ins[13]:
            self.drum(ins, ins[13], velocity)
            return
        n = self.VOICES
        v = next((x % n for x in range(self.next_voice, self.next_voice + n)
                  if not self.note[x % n]), None)
        self.next_voice = (self.next_voice + 1) % n
        if v is None:
            return                             # all nine busy: note is lost
        self.load_voice(v, ins, velocity)
        self.owner[v] = ch
        self.note[v] = note
        self.set_pitch(v)

    def note_off(self, ch, note):
        for v in range(self.VOICES):
            if self.note[v] == note and self.owner[v] == ch:
                self.note[v] = 0
                self.write(0xB0 + v, self.keyreg[v] & 0xDF)
                return
        drum = self.instruments[self.program[ch]][13]
        if drum:
            self.write(0xBD, self.reg[0xBD] & ~self.DRUM_BIT[drum - 1] & 0xFF)

    def drum(self, ins, drum, velocity):
        if drum == 1:
            self.load_voice(6, ins, velocity)
            chan = 6
        else:
            self.load_op(self.DRUM_OP[drum - 1], ins[8:13], True, velocity)
            chan = self.DRUM_CHAN[drum - 1]
        self.write(0xA0 + chan, ins[0])
        self.write(0xB0 + chan, ins[1] & 0xDF)
        if drum != 1:
            self.write(0xC0 + chan, ins[2])
        self.write(0xBD, self.reg[0xBD] | self.DRUM_BIT[drum - 1])

    def load_voice(self, v, ins, velocity):
        self.write(0xC0 + v, ins[2])
        self.load_op(self.OPS[v][0], ins[3:8], ins[2] & 1, velocity)
        self.load_op(self.OPS[v][1], ins[8:13], True, velocity)

    def load_op(self, op, d, audible, velocity):
        level = d[1]
        if audible:                            # a softer note is attenuated
            tl = ((level & 0x3F) + 0x40) * 0xE1 // (velocity + 0xA1)
            tl = min(max(tl, 0x40), 0x7F) - 0x40
            level = level & 0xC0 | tl
        self.write(0x20 + op, d[0])
        self.write(0x40 + op, level)
        self.write(0x60 + op, d[2])
        self.write(0x80 + op, d[3])
        self.write(0xE0 + op, d[4])

    def set_pitch(self, v):
        note = self.note[v] - 0x1F + self.transpose
        while note < 0:
            note += 12
        block, semi = divmod(note, 12)
        f = self.FNUM[1 + semi]
        self.write(0xA0 + v, f & 0xFF)
        self.keyreg[v] = (block << 2 | f >> 8 | 0x20) & 0xFF
        self.write(0xB0 + v, self.keyreg[v])


# ----------------------------------------------------------------- sequencer

class Track:
    def __init__(self, pos):
        self.pos = pos
        self.status = 0
        self.wait = 0


class Sequencer:
    """Plays one MIDI file in steps of one timer tick, as the game does."""
    NEVER = 0x7FFFFFFF

    def __init__(self, midi, driver, true_tempo=False):
        if midi[:4] != b"MThd":
            raise PopError("not a MIDI file")
        size, fmt, count, self.division = struct.unpack_from(">IHHH", midi, 4)
        if fmt > 1 or not count or not 0 < self.division < 0x8000:
            raise PopError("a kind of MIDI file the game can't play")
        self.midi = midi
        self.driver = driver
        self.true_tempo = true_tempo
        self.playing = True
        self.fraction = 0
        driver.reset()
        self.set_tempo(DEFAULT_TEMPO, swapped=False)
        self.tracks = []
        pos = 8 + size
        while len(self.tracks) < count:
            if pos + 8 > len(midi):
                raise PopError("the tune's MIDI data is cut off")
            kind, size = struct.unpack_from(">4sI", midi, pos)
            if kind == b"MTrk":
                track = Track(pos + 8)
                self.tracks.append(track)
                track.wait = self.varlen(track)
                if track.wait == 0:
                    self.run_events(track)
            pos += 8 + size

    def set_tempo(self, tempo, swapped=True):
        """The game reads the last two bytes of a tempo the wrong way round,
        so 750000 (0B 71 B0) plays as 766065 (0B B0 71)."""
        if swapped and not self.true_tempo:
            tempo = tempo & 0xFF0000 | (tempo & 0xFF) << 8 | tempo >> 8 & 0xFF
        # MIDI ticks per timer tick, 16.16 fixed point, rounded as in the game
        midi_tick = (tempo << 8) // self.division
        timer_tick = (1000000 << 8) // 240
        self.step = (timer_tick << 16) // midi_tick

    def varlen(self, track):
        value = 0
        while True:
            c = self.midi[track.pos]
            track.pos += 1
            value = value << 7 | c & 0x7F
            if c < 0x80:
                return value

    def data(self, track):
        n = self.varlen(track)
        track.pos += n
        return self.midi[track.pos - n:track.pos]

    def tick(self):
        self.fraction += self.step
        passed, self.fraction = self.fraction >> 16, self.fraction & 0xFFFF
        if not passed:
            return
        for track in self.tracks:
            track.wait -= passed
            if track.wait <= 0:
                self.run_events(track)
                if not self.playing:
                    self.driver.reset()
                    return

    def run_events(self, track):
        first = track is self.tracks[0]
        while track.wait <= 0:
            c = self.midi[track.pos]
            if c == 0xFF:
                kind = self.midi[track.pos + 1]
                if kind == 0x2F:               # only track 1 ends the tune
                    if first:
                        self.playing = False
                    else:
                        track.wait = self.NEVER
                    return
                track.pos += 2
                data = self.data(track)
                if kind == 0x51 and first:
                    self.set_tempo(int.from_bytes(data[:3], "big"))
            elif c >= 0xF0:
                track.pos += 1
                self.driver.sysex(self.data(track))
            else:
                if c >= 0x80:
                    track.status = c
                    track.pos += 1
                two = track.status & 0xE0 != 0xC0
                d1 = self.midi[track.pos]
                d2 = self.midi[track.pos + 1] if two else 0
                track.pos += 1 + two
                self.driver.event(track.status, d1, d2)
            track.wait += self.varlen(track)


def render(midi, instruments, true_tempo=False, driver=None):
    """Return ([(tick, register, value)], total ticks) for one tune."""
    writes = []
    now = 0
    if driver is None:
        driver = AdlibDriver(lambda r, v: writes.append((now, r, v)))
        driver.set_instruments(instruments)
    else:
        driver.out = lambda r, v: writes.append((now, r, v))
    try:
        seq = Sequencer(midi, driver, true_tempo)
        while seq.playing:
            now += 1
            seq.tick()
    except IndexError:
        raise PopError("the tune's MIDI data is damaged")
    return writes, now


# ---------------------------------------------------------------- VGM output

def gd3(title):
    fields = [title, "", "Prince of Persia", "", "IBM PC/AT", "", "", "",
              "", "pop2vgm.py", ""]
    text = "".join(f + "\0" for f in fields).encode("utf-16-le")
    return b"Gd3 " + struct.pack("<II", 0x100, len(text)) + text


def make_vgm(writes, ticks, title):
    out = bytearray()
    sample = 0

    def wait_until(target):
        nonlocal sample
        n = target - sample
        while n > 0:
            step = min(n, 65535)
            out.extend(struct.pack("<BH", 0x61, step))
            n -= step
            sample += step

    free_at = 0.0
    for tick, reg, value in writes:
        at = max(tick * TICK_SECONDS, free_at)
        free_at = at + WRITE_SECONDS
        wait_until(round(at * VGM_RATE))
        out.extend((0x5A, reg, value))
    wait_until(round(ticks * TICK_SECONDS * VGM_RATE))
    out.append(0x66)

    head = bytearray(0x80)
    tag = gd3(title)
    size = len(head) + len(out)
    head[0:4] = b"Vgm "
    struct.pack_into("<II", head, 0x04, size + len(tag) - 4, 0x151)
    struct.pack_into("<II", head, 0x14, size - 0x14, sample)
    struct.pack_into("<I", head, 0x34, len(head) - 0x34)
    struct.pack_into("<I", head, 0x50, OPL_CLOCK)
    return bytes(head + out) + tag


def main():
    ap = argparse.ArgumentParser(
        description="Turn the Prince of Persia (DOS) tunes into VGM files.")
    ap.add_argument("game", help="folder with PRINCE.DAT, MIDISND1.DAT and "
                    "MIDISND2.DAT")
    ap.add_argument("-o", "--output", default=".", help="folder for the VGMs")
    ap.add_argument("--tune", type=int, action="append", metavar="N",
                    help="only this tune (can be given more than once)")
    ap.add_argument("--list", action="store_true", help="only list the tunes")
    ap.add_argument("--true-tempo", action="store_true",
                    help="use the tempos written in the music files, without "
                    "the game's tempo mistake")
    args = ap.parse_args()
    try:
        instruments, tunes = load_game(args.game)
        for n in args.tune or []:
            if n not in tunes:
                raise PopError(f"no tune {n}; there are "
                               + ", ".join(map(str, tunes)))
        if not args.list:
            os.makedirs(args.output, exist_ok=True)
        for n in args.tune or tunes:
            title = NAMES.get(n, "unknown")
            writes, ticks = render(tunes[n], instruments, args.true_tempo)
            print(f"{n}  {ticks * TICK_SECONDS:6.1f} s  {title}")
            if not args.list:
                path = os.path.join(args.output, f"{n} {title}.vgm")
                with open(path, "wb") as f:
                    f.write(make_vgm(writes, ticks, title))
    except (PopError, OSError, struct.error) as e:
        sys.exit(f"pop2vgm: {e}")


if __name__ == "__main__":
    main()
