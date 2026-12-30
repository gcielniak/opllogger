#!/usr/bin/env python3
"""Compare the OPL music in two recordings of the same tune, for example one
made in DOSBox and one made on a real PC. Each can be a .vgm, .vgz, .LOG or .chiplog file.

  python oplcompare.py dosbox.vgm OPL00001.LOG

The recordings can start and stop at different places. Every note is compared:
channel, pitch, instrument and volume, then its time. Pitch and volume changes
while a note sounds are not compared.
"""
import argparse
import difflib
import gzip
import sys
from pathlib import Path

import chiplog
import opllog2vgm

VGM_RATE = 44100
OPL_COMMANDS = {0x5A: 0, 0x5E: 0, 0x5F: 0x100, 0xAA: 0x100}
OP1 = (0x00, 0x01, 0x02, 0x08, 0x09, 0x0A, 0x10, 0x11, 0x12)    # First operator of each channel


def command_size(command):
    """Number of bytes of a VGM command that is not for an OPL, from the VGM specification."""
    if command in (0x62, 0x63, 0x66) or 0x70 <= command <= 0x8F:
        return 1
    for last, size in ((0x3F, 2), (0x4E, 3), (0x50, 2), (0x61, 3), (0x8F, 1), (0x93, 0), (0x95, 0),
                       (0xBF, 3), (0xDF, 4), (0xFF, 5)):
        if command <= last:
            return size or {0x90: 5, 0x91: 5, 0x92: 6, 0x93: 11, 0x94: 2, 0x95: 5}[command]


def read_vgm_events(data):
    """Return (writes, loop, end, ignored), with writes a list of (sample, command, register, value).
    loop: (sample, number of writes before it), or None. ignored: commands for other chips."""
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    if len(data) < 0x40 or data[:4] != b"Vgm ":
        raise ValueError("not a VGM file")
    version = int.from_bytes(data[8:12], "little")
    offset = int.from_bytes(data[0x34:0x38], "little") if version >= 0x150 else 0
    loop_pos = int.from_bytes(data[0x1C:0x20], "little") + 0x1C
    pos, now, writes, loop, ignored = 0x34 + offset if offset else 0x40, 0, [], None, 0
    while pos < len(data) and data[pos] != 0x66:
        if pos == loop_pos:
            loop = now, len(writes)
        command = data[pos]
        if command == 0x67:                                      # Data block
            pos += 7 + (int.from_bytes(data[pos + 3:pos + 7], "little") & 0x7FFFFFFF)
            ignored += 1
            continue
        if command == 0x68:                                      # PCM RAM write
            pos += 12
            ignored += 1
            continue
        size = command_size(command)
        if pos + size > len(data):
            break
        if command in OPL_COMMANDS:
            writes.append((now, command, data[pos + 1], data[pos + 2]))
        elif command == 0x61:
            now += data[pos + 1] | data[pos + 2] << 8
        elif command in (0x62, 0x63):
            now += 735 if command == 0x62 else 882
        elif 0x70 <= command <= 0x7F:
            now += command - 0x6F
        else:
            ignored += 1
            if 0x80 <= command <= 0x8F:
                now += command - 0x80
        pos += size
    return writes, loop, now, ignored


def read_vgm(data):
    """Return [(seconds, register, value)]. Bit 8 of the register is the bank or second chip."""
    return [(time / VGM_RATE, OPL_COMMANDS[command] | reg, value)
            for time, command, reg, value in read_vgm_events(data)[0]]


def read_chiplog(data):
    log = chiplog.parse(data.decode("utf-8"))
    if not all(chip in chiplog.OPL_CHIPS for chip in log.chips) or len(log.chips) > 2:
        raise ValueError(f"not an OPL recording: {', '.join(log.chips)}")
    lost = sum(event[2] for event in log.events if event[0] == "lost")
    if lost:
        print(f"Warning: {lost} writes were lost during the recording")
    return [(event[1] / log.clock, event[2] << 8 | event[3], event[4]) for event in log.events if event[0] == "w"]


def read_log(data):
    writes, lost, tick_hz = opllog2vgm.read_log(data)[:3]
    if lost:
        print(f"Warning: {lost} writes were lost during the recording")
    if not opllog2vgm.is_opl3(writes):
        # The Sound Blaster ports +0 to +3 are the CMS chips on an OPL2 card
        writes = [w for w in writes if w[1] != opllog2vgm.SRC_SB and not w[2] & 0x100]
    return [(time / tick_hz, reg, value) for time, _, reg, value in writes]


def read_file(path):
    data = Path(path).read_bytes()
    if data.startswith(tuple(magic.encode() for magic in chiplog.MAGICS)):
        return read_chiplog(data)
    return read_log(data) if data[:8] == b"PMOPLLOG" else read_vgm(data)


def notes(writes):
    """Return [(seconds, note)] for each key on, with note holding all that shapes its sound.
    Key ons without a pitch, which drivers use to reset the chip, are left out."""
    regs, result = {}, []
    for time, reg, value in writes:
        old = regs.get(reg, 0)
        regs[reg] = value
        bank, low = reg & 0x100, reg & 0xFF

        def patch(ch):
            op = OP1[ch]
            slots = [bank | base + op + n for n in (0, 3) for base in (0x20, 0x40, 0x60, 0x80, 0xE0)]
            return tuple(regs.get(r, 0) for r in slots + [bank | 0xC0 + ch, bank | 0xA0 + ch])

        if 0xB0 <= low <= 0xB8 and value & 0x20 and not old & 0x20:
            ch = low & 15
            if value & 3 or regs.get(bank | 0xA0 + ch, 0):
                result.append((time, (bank | ch, value & 0x3F, patch(ch))))
        elif low == 0xBD and value & 0x20:
            pressed = value & 0x1F & ~(old & 0x1F if old & 0x20 else 0)
            if pressed:
                state = tuple(patch(ch) + (regs.get(bank | 0xB0 + ch, 0) & 0x1F,) for ch in (6, 7, 8))
                result.append((time, (bank | 0xBD, pressed, state)))
    return result


def align(a, b):
    """Return [(index in a, index in b)] of the notes that are the same in both.
    First try a plain shift, as recordings of one tune start and stop at different places."""
    best = (0, 0, 0)
    for i, j in [(0, 0)] + [(i, 0) for i in range(1, len(a))] + [(0, j) for j in range(1, len(b))]:
        n = 0
        while i + n < len(a) and j + n < len(b) and a[i + n] == b[j + n]:
            n += 1
        if n > best[0]:
            best = n, i, j
    n, i, j = best
    if n and (i + n == len(a) or j + n == len(b)):
        return [(i + k, j + k) for k in range(n)]
    pairs = []
    for i, j, n in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        pairs += [(i + k, j + k) for k in range(n)]
    return pairs


def fit(xs, ys):
    """Least squares line: return (offset, slope) with y = offset + slope * x."""
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    var = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / var if var else 1.0
    return my - slope * mx, slope


def compare(first, second):
    """Compare two lists of writes. Return a dict of results."""
    a, b = notes(first), notes(second)
    if not a or not b:
        raise ValueError("no notes in one of the recordings")
    pairs = align([n for _, n in a], [n for _, n in b])
    channels = True
    if len(pairs) < min(len(a), len(b)):
        # Drivers that share out the channels can start from another one, which sounds the same
        others = align([n[1:] for _, n in a], [n[1:] for _, n in b])
        if len(others) > len(pairs):
            pairs, channels = others, False
    result = {"notes": (len(a), len(b)), "same": len(pairs), "different": 0, "channels": channels}
    if not pairs:
        result["different"] = min(len(a), len(b))
        return result
    # Notes before and after the shared part are not differences
    (i0, j0), (i1, j1) = pairs[0], pairs[-1]
    start, end = min(i0, j0), min(len(a) - 1 - i1, len(b) - 1 - j1)
    result["different"] = start + end + max(i1 - i0, j1 - j0) + 1 - len(pairs)
    xs, ys = [a[i][0] for i, _ in pairs], [b[j][0] for _, j in pairs]
    result["seconds"] = xs[-1] - xs[0]
    offset, slope = fit(xs, ys)
    result["speed"] = slope - 1
    errors = sorted(abs(y - offset - slope * x) for x, y in zip(xs, ys))
    result["typical"], result["worst"] = errors[len(errors) // 2], errors[-1]
    result["lag"] = max(abs((y - ys[0]) - (x - xs[0])) for x, y in zip(xs, ys))
    return result


def main():
    parser = argparse.ArgumentParser(description="Compare the OPL music in two recordings of the same tune")
    parser.add_argument("first", type=Path, help=".vgm, .vgz, .LOG or .chiplog file")
    parser.add_argument("second", type=Path, help=".vgm, .vgz, .LOG or .chiplog file")
    args = parser.parse_args()
    recordings = []
    for path in (args.first, args.second):
        try:
            recordings.append(read_file(path))
        except (OSError, EOFError, ValueError) as error:
            sys.exit(f"{path}: {error}")
    try:
        r = compare(*recordings)
    except ValueError as error:
        sys.exit(f"oplcompare: {error}")

    print(f"Notes:  {r['notes'][0]} in the first, {r['notes'][1]} in the second")
    print(f"Same:   {r['same']}" + (f" over {r['seconds']:.1f} s" if r["same"] else ""))
    print(f"Differ: {r['different']}")
    if not r["channels"]:
        print("Note:   the notes are played on other channels")
    if r["same"] > 1:
        print(f"Speed:  the second is {abs(r['speed']) * 100:.4f}% {'slower' if r['speed'] > 0 else 'faster'}")
        print(f"Time:   typically {r['typical'] * 1000:.2f} ms apart, {r['worst'] * 1000:.2f} ms at worst, "
              "without the speed difference")
        print(f"        {r['lag'] * 1000:.2f} ms at worst with it, counted from the first shared note")
    sys.exit(1 if r["different"] or not r["same"] else 0)


if __name__ == "__main__":
    main()
