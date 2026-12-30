#!/usr/bin/env python3
"""Cut a recording of a tune to its start and its loop, for a VGM pack.

  python oplpack.py TUNE02.vgm -o "02 Mission 1.vgz" --title "Mission 1" --game "Laser Squad"
  python oplpack.py OPL00002.LOG -o "02 Mission 1.vgz"

The recording can be a .vgm, .vgz or .LOG file, and must hold one tune only. It has to go on
for a while after the tune starts to repeat: the loop is found by looking for the same writes
again. What comes before the first note is replaced by the state of the chip at that note, so
a DOSBox recording and a log from a real PC of the same tune give the same writes.
"""
import argparse
import gzip
import struct
import sys
from pathlib import Path

import oplcompare
import opllog2vgm

RATE = opllog2vgm.VGM_RATE
RUN = 12                # Notes in a row that must be the same to look for a loop there
FADE = 5                # Seconds at the end that can be different
PASS_ERROR = 0.04       # Seconds that a given pass length can be wrong
QUIET = 0.5             # Seconds to keep after a tune is silenced


def longest_run(items, lag):
    """Return (start, length) of the longest part that is the same as the one "lag" later."""
    best, start = (0, 0), 0
    for i in range(len(items) - lag + 1):
        if i == len(items) - lag or items[i] != items[i + lag]:
            best = max(best, (i - start, -start))
            start = i + 1
    return -best[1], best[0]


def key_ons(writes):
    """Return [(number of the write, note)] for each note of oplcompare.notes()."""
    return oplcompare.notes([(n, reg, value) for n, (_, reg, value) in enumerate(writes)])


def can_be_heard(note):
    """False if the second operator has no attack or the lowest level: some drivers play such
    notes as a silence."""
    return note[0] & 0xFF == 0xBD or (note[2][7] >> 4 != 0 and note[2][6] & 0x3F != 0x3F)


def state_after(writes):
    state = [0] * 512
    for _, reg, value in writes:
        state[reg] = value
    return state


def group_start(writes, n):
    """The first write of the group that write n is in."""
    while n and writes[n][0] - writes[n - 1][0] < opllog2vgm.GROUP_PAUSE:
        n -= 1
    return n


def find_loop(writes, min_repeat):
    """Return (start, end), the numbers of the first write in the loop and of the first one after
    it, or None. The same notes follow at both."""
    found = key_ons(writes)
    ids = {}
    items = [ids.setdefault(note, len(ids)) for _, note in found]
    times = [writes[n][0] for n, _ in found]
    seen, lags = {}, set()
    for i in range(len(items) - RUN + 1):
        places = seen.setdefault(tuple(items[i:i + RUN]), [])
        # Parts repeated inside the tune match too, but not up to the end of the recording, or for
        # a shorter time. The last seconds can be a fade, when the program was stopped
        if times[i + RUN - 1] >= times[-1] - FADE:
            lags.update(i - j for j in places)
        places.append(i)
    best = None
    for lag in sorted(lags):
        start, length = longest_run(items, lag)
        if length < RUN or times[start + lag + length - 1] < times[-1] - FADE:
            continue
        repeat = times[start + lag + length - 1] - times[start + lag]
        if repeat >= min_repeat and (best is None or (repeat, -lag) > best[0]):
            best = (repeat, -lag), start, length, lag
    if not best:
        return None

    # The chip does not have to be in the same state at both ends: a driver only loads the
    # instruments that change, and some channels start late. But each register that is different
    # must be set in the loop before the next note of its channel.
    _, start, length, lag = best
    numbers = [n for n, _ in found]
    for i in range(start, start + length):
        first, end = group_start(writes, numbers[i]), group_start(writes, numbers[i + lag])
        if i and (first <= numbers[i - 1] or end <= numbers[i + lag - 1]):
            continue                                    # Not the first note of its group
        here, there = state_after(writes[:first]), state_after(writes[:end])
        different = {reg for reg in range(512) if here[reg] != there[reg]}
        for n in range(first, end):
            if not different:
                break
            _, reg, value = writes[n]
            if is_key_on(reg, value) and any(channel(r) == channel(reg) and r != reg for r in different):
                break
            different.discard(reg)
        if not different:
            return first, end
    return None


def find_pass(writes, start, seconds):
    """Return (start, end) for a tune that goes back to its first note after this time."""
    length = lambda n: writes[n][0] - writes[start][0]  # noqa: E731
    groups = [n for n in range(start + 1, len(writes)) if group_start(writes, n) == n]
    end = min(groups, key=lambda n: abs(length(n) - seconds), default=None)
    if end is None or abs(length(end) - seconds) > PASS_ERROR:
        raise ValueError(f"no notes {seconds:.2f} s after the first one, where the tune should start again")
    return start, end


def is_key_on(reg, value):
    return 0xB0 <= reg & 0xFF <= 0xB8 and value & 0x20 != 0 or reg == 0xBD and value & 0x20 and value & 0x1F


def channel(reg):
    """The channel that a register belongs to, or None if it is for the whole chip."""
    bank, low = reg & 0x100, reg & 0xFF
    if 0xA0 <= low <= 0xC8 and low & 0x0F <= 8:
        return bank | low & 0x0F
    if (0x20 <= low <= 0x95 or low >= 0xE0) and low & 0x1F <= 0x15 and low & 7 <= 5:
        return bank | (low & 0x18) // 8 * 3 + (low & 7) % 3
    return None


def cut(writes, min_repeat=10.0, tail=2.0, one_pass=None):
    """Return (writes, loop, end): the writes from the first note on, the number of the first
    write in the loop or None, and the end in seconds. The times are from the first note.
    With one_pass, the seconds until the tune starts again, the loop goes back to the first note."""
    writes = [w for w in writes if w[1] not in opllog2vgm.TIMER_REGS]
    heard = [n for n, note in key_ons(writes) if can_be_heard(note)]
    if not heard:
        raise ValueError("no notes in this recording")
    start = group_start(writes, heard[0])
    loop = find_pass(writes, start, one_pass) if one_pass else find_loop(writes, min_repeat)
    if loop and not any(loop[0] <= n < loop[1] for n in heard):
        loop = None                                     # The tune ends, and the driver repeats a silence
    if loop:
        first, last = loop
        end = writes[last][0]
    else:
        # Stop soon after the driver silences the notes, or else at the end of the tail
        quiet = next((n for n, _ in key_ons(writes) if n > heard[-1]), None)
        end = writes[heard[-1]][0] + tail if quiet is None else writes[quiet][0] + QUIET
        last = next((n for n in range(heard[-1], len(writes)) if writes[n][0] >= end), len(writes))

    # The state of the chip at the first note, with the keys off, then the changes from there on
    zero, state = writes[start][0], state_after(writes[:start])
    for bank in (0, 0x100):
        for reg in range(bank | 0xB0, bank | 0xB9):
            state[reg] &= 0x1F
        state[bank | 0xBD] &= 0xE0
    order = sorted(range(512), key=lambda reg: (reg not in (0x105, 0x104, 0x01), reg))
    result = [(0.0, reg, state[reg]) for reg in order if state[reg]]
    loop_at = None
    for n in range(start, last):
        time, reg, value = writes[n]
        if loop and n == first:
            loop_at = len(result)
            # Writes that change nothing are left out, but it must be so in every pass
            at_end = state_after(writes[:last])
            state = [value if value == at_end[reg] else None for reg, value in enumerate(state)]
        if state[reg] != value:
            result.append((time - zero, reg, value))
            state[reg] = value
    return result, loop_at, (writes[first][0] - zero if loop else None), end - zero


def gd3_tag(tags):
    fields = []
    for name in ("title", "game", "system", "composer"):
        fields += [tags.get(name, ""), ""]              # English, Japanese
    fields += [tags.get(name, "") for name in ("date", "creator", "notes")]
    text = "".join(field + "\0" for field in fields).encode("utf-16-le")
    return b"Gd3 " + struct.pack("<II", 0x100, len(text)) + text


def make_vgm(writes, loop_at, loop_time, end, tags):
    opl3 = any(reg & 0x100 for _, reg, _ in writes)
    size = opllog2vgm.VGM_HEADER_SIZE
    body, now, loop_offset, loop_sample = bytearray(), 0, 0, 0
    for n, (time, reg, value) in enumerate(writes + [(end, None, None)]):
        if n == loop_at:
            loop_sample = round(loop_time * RATE)
            body += opllog2vgm.wait_commands(loop_sample - now)
            now, loop_offset = loop_sample, size + len(body)
        sample = round(time * RATE)
        body += opllog2vgm.wait_commands(sample - now)
        now = sample
        if reg is None:
            body.append(opllog2vgm.CMD_END)
        elif opl3:
            body += bytes((opllog2vgm.CMD_OPL3_BANK1 if reg & 0x100 else opllog2vgm.CMD_OPL3_BANK0, reg & 0xFF, value))
        else:
            body += bytes((opllog2vgm.CMD_OPL2, reg, value))
    gd3 = gd3_tag(tags)
    header = bytearray(size)
    header[0:4] = b"Vgm "
    for offset, value in (
        (0x04, size + len(body) + len(gd3) - 0x04),
        (0x08, opllog2vgm.VGM_VERSION),
        (0x14, size + len(body) - 0x14),
        (0x18, now),
        (0x1C, loop_offset - 0x1C if loop_offset else 0),
        (0x20, now - loop_sample if loop_offset else 0),
        (0x34, size - 0x34),
        (0x5C, opllog2vgm.OPL3_CLOCK) if opl3 else (0x50, opllog2vgm.OPL2_CLOCK),
    ):
        struct.pack_into("<I", header, offset, value)
    return bytes(header + body + gd3)


def length_text(seconds):
    return f"{int(seconds + 0.5) // 60}:{int(seconds + 0.5) % 60:02}"


def pack(source, output, tags, min_repeat=10.0, tail=2.0, one_pass=None):
    """Make the file. Return (writes, loop length in seconds or None, length in seconds)."""
    writes, loop_at, loop_time, end = cut(oplcompare.read_file(source), min_repeat, tail, one_pass)
    vgm = make_vgm(writes, loop_at, loop_time, end, tags)
    output.write_bytes(gzip.compress(vgm, 9, mtime=0) if output.suffix.lower() == ".vgz" else vgm)
    return writes, end - loop_time if loop_at is not None else None, end


def main():
    parser = argparse.ArgumentParser(description="Cut a recording to its start and its loop, for a VGM pack")
    parser.add_argument("recording", type=Path, help=".vgm, .vgz or .LOG file with one tune")
    parser.add_argument("-o", "--output", type=Path, required=True, help="output file, compressed if it ends with .vgz")
    parser.add_argument("--min-repeat", type=float, default=10.0,
                        help="seconds that must be the same after the loop to accept it (default: 10)")
    parser.add_argument("--tail", type=float, default=2.0,
                        help="seconds to keep after the last note of a tune that does not repeat (default: 2)")
    parser.add_argument("--pass", type=float, dest="one_pass", metavar="SECONDS",
                        help="loop to the first note, for a tune that starts again after this time")
    for name in ("title", "game", "system", "composer", "date", "creator", "notes"):
        parser.add_argument("--" + name, default="IBM PC/AT" if name == "system" else "", help="tag to store in the file")
    args = parser.parse_args()
    try:
        writes, loop, length = pack(args.recording, args.output, vars(args), args.min_repeat, args.tail,
                                    args.one_pass)
    except (OSError, EOFError, ValueError) as error:
        sys.exit(f"{args.recording}: {error}")
    print(f"{args.output}: {len(writes)} writes, {length_text(length)}, "
          + (f"loop {loop:.2f} s" if loop else "no loop found"))


if __name__ == "__main__":
    main()
