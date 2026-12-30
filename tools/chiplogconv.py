#!/usr/bin/env python3
"""Convert OPL recordings to CHIPLOG text files (format in docs/chiplog.md), and back to PicoMEM logs.

  python chiplogconv.py OPL00001.LOG                      -> OPL00001.chiplog
  python chiplogconv.py dosbox.vgm                        -> dosbox.chiplog (.vgz too)
  python chiplogconv.py OPL00001.chiplog -o copy.LOG      -> PicoMEM log

A PicoMEM log keeps everything on the way: converting it back gives the same file.
"""
import argparse
import datetime
import glob
import gzip
import sys
from pathlib import Path

import chiplog
import oplcompare
from opllog2vgm import LOG_HEADER, LOG_RECORD, REC_END, REC_LOST, REC_TIMEHIGH

SOURCES = ("388", "sb+0", "sb+8")            # Ports of the log record types 0 to 2, for @via
GD3_KEYS = ("title", "title_jp", "game_title", "game_title_jp", "system", None, "author", "author_jp",
            "date", None, "notes")


def fat_to_text(stamp):
    """A FAT date and time as text, or None if it is not a date."""
    date, time = stamp >> 16, stamp & 0xFFFF
    try:
        return datetime.datetime(1980 + (date >> 9), date >> 5 & 15, date & 31,
                                 time >> 11, time >> 5 & 63, (time & 31) * 2).isoformat()
    except ValueError:
        return None


def text_to_fat(text):
    if not text:
        return 0
    d = datetime.datetime.fromisoformat(text)
    if not 1980 <= d.year <= 2107:
        raise ValueError(f"the date {text} can't be stored in a log")
    return ((d.year - 1980) << 9 | d.month << 5 | d.day) << 16 | d.hour << 11 | d.minute << 5 | d.second // 2


def from_log(data, name=""):
    """PicoMEM log to CHIPLOG."""
    if len(data) < LOG_HEADER.size or data[:8] != b"PMOPLLOG":
        raise ValueError("not a PicoMEM OPL log")
    _, version, header_size, record_size, sb_port, tick_hz, stamp, _ = LOG_HEADER.unpack_from(data)
    if version != 1 or record_size != LOG_RECORD.size or not tick_hz:
        raise ValueError(f"log format version {version} is not supported")
    events, high, last, source, opl3 = [], 0, 0, 0, False
    for pos in range(header_size, len(data) - record_size + 1, record_size):
        low, b0, b1, b2, kind = LOG_RECORD.unpack_from(data, pos)
        time, number = high << 32 | low, b0 | b1 << 8 | b2 << 16
        if kind == REC_TIMEHIGH:
            high = number
            continue
        if kind == REC_LOST:
            events.append(("lost", time, number))
        elif kind == REC_END:
            events.append(("end", time))
            break
        elif kind < len(SOURCES):
            if kind != source:
                events.append(("via", time, SOURCES[kind]))
                source = kind
            events.append(("w", time, 0, b0 | (b1 & 1) << 8, b2))
            opl3 = opl3 or bool(b1 & 1)
        last = time
    header = {"chip": "ymf262" if opl3 else "ym3812", "clock": tick_hz,
              "source": f"PicoMEM log{' ' + name if name else ''}, times measured by the card"}
    if not events or events[-1][0] != "end":
        events.append(("end", last))
        header["ends"] = "broken"
    if fat_to_text(stamp):
        header["recorded"] = fat_to_text(stamp)
    if sb_port:
        header["sb_port"] = f"{sb_port:X}"
    return chiplog.Log(header, events)


def to_log(log):
    """CHIPLOG to PicoMEM log. Return (data, kinds of events that a log can't store)."""
    if log.chips not in (["ym3812"], ["ymf262"], ["ym3812", "ym3812"]):
        raise ValueError(f"a PicoMEM log can't store {', '.join(log.chips)}")
    if log.clock >= 1 << 32:
        raise ValueError("the clock is too fast for a PicoMEM log")
    out = bytearray(LOG_HEADER.pack(b"PMOPLLOG", 1, LOG_HEADER.size, LOG_RECORD.size,
                                    int(log.header.get("sb_port", "0"), 16), log.clock,
                                    text_to_fat(log.header.get("recorded")), bytes(8)))
    high, source, dropped = 0, 0, set()

    def record(time, kind, number=0):
        nonlocal high
        if time >> 32 != high:
            high = time >> 32
            record(time, REC_TIMEHIGH, high)
        out.extend(LOG_RECORD.pack(time & 0xFFFFFFFF, number & 0xFF, number >> 8 & 0xFF, number >> 16 & 0xFF, kind))

    for kind, time, *rest in log.events:
        if kind == "w":
            chip, reg, value = rest
            record(time, source, chip << 8 | reg | value << 16)
        elif kind == "via" and rest[0] in SOURCES:
            source = SOURCES.index(rest[0])
        elif kind == "lost":
            record(time, REC_LOST, min(rest[0], 0xFFFFFF))
        elif kind == "end":
            if log.header.get("ends") != "broken":
                record(time, REC_END)
        else:
            dropped.add(kind)
    return bytes(out), dropped


def gd3_tags(data):
    pos = int.from_bytes(data[0x14:0x18], "little") + 0x14
    if pos == 0x14 or data[pos:pos + 4] != b"Gd3 ":
        return {}
    size = int.from_bytes(data[pos + 8:pos + 12], "little")
    fields = data[pos + 12:pos + 12 + size].decode("utf-16-le", "replace").split("\0")
    return {key: text for key, text in zip(GD3_KEYS, fields) if key and text}


def from_vgm(data, name=""):
    """VGM to CHIPLOG. Return (log, number of commands for other chips, that are left out)."""
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    writes, loop, end, ignored = oplcompare.read_vgm_events(data)
    commands = {command for _, command, _, _ in writes}
    if not commands:
        raise ValueError("no OPL2 or OPL3 music in this file")
    opl2, opl3 = commands & {0x5A, 0xAA}, commands & {0x5E, 0x5F}
    if opl2 and opl3:
        raise ValueError("files with both an OPL2 and an OPL3 are not supported")
    dual = 0xAA in commands
    field = 0x50 if opl2 else 0x5C
    clock = int.from_bytes(data[field:field + 4], "little") & 0x3FFFFFFF
    chip = "ym3812" if opl2 else "ymf262"
    header = {"chip": [chip, chip] if dual else chip, "clock": oplcompare.VGM_RATE}
    if clock and clock != chiplog.CHIPS[chip][3]:
        header["chip_clock"] = clock
    header["source"] = f"VGM file{' ' + name if name else ''}, times in 1/44100 s"
    if loop:
        header["ends"] = "looped"
    header.update(gd3_tags(data))
    events = []
    for i, (time, command, reg, value) in enumerate(writes):
        if loop and loop[1] == i:
            events.append(("loop", loop[0]))
        second = oplcompare.OPL_COMMANDS[command]
        events.append(("w", time, 1, reg, value) if dual and second else ("w", time, 0, second | reg, value))
    if loop and loop[1] == len(writes):
        events.append(("loop", loop[0]))
    return chiplog.Log(header, events + [("end", end)]), ignored


def convert(path, output, comments):
    data = path.read_bytes()
    notes = []
    if data.startswith(tuple(magic.encode() for magic in chiplog.MAGICS)):
        output = output or path.with_suffix(".LOG")
        result, dropped = to_log(chiplog.parse(data.decode("utf-8")))
        if dropped:
            notes.append(f"a PicoMEM log can't store these, left out: {', '.join(sorted(dropped))}")
    else:
        output = output or path.with_suffix(".chiplog")
        if data[:8] == b"PMOPLLOG":
            log = from_log(data, path.name)
        else:
            log, ignored = from_vgm(data, path.name)
            if ignored:
                notes.append(f"left out {ignored} commands for other chips")
        text = chiplog.dumps(log, comments)
        result = text.encode("utf-8")
        if chiplog.parse(text) != log:
            raise ValueError("the text does not read back the same, please report this")
        if data[:8] == b"PMOPLLOG" and to_log(log)[0] != data:
            notes.append("the log has data that the text does not keep (cut or unknown records, or a wrong date)")
    if output.exists() and output.samefile(path):
        raise ValueError("the output would replace the input")
    output.write_bytes(result)
    print(output)
    for note in notes:
        print(f"  Note: {note}")


def main():
    parser = argparse.ArgumentParser(description="Convert OPL recordings to CHIPLOG text files, and back")
    parser.add_argument("files", type=Path, nargs="+", metavar="file", help=".LOG, .vgm, .vgz or .chiplog file")
    parser.add_argument("-o", "--output", type=Path, help="output file")
    parser.add_argument("--no-comments", action="store_true", help="do not tell the notes in comments")
    args = parser.parse_args()
    files = []
    for path in args.files:                        # The Windows command line does not expand OPL*.LOG
        files += [path] if path.exists() else [Path(p) for p in sorted(glob.glob(str(path)))] or [path]
    if args.output and len(files) > 1:
        parser.error("-o needs a single file to convert")
    failed = False
    for path in files:
        try:
            convert(path, args.output, not args.no_comments)
        except (OSError, EOFError, ValueError) as error:
            print(f"{path}: {error}", file=sys.stderr)
            failed = True
    sys.exit(failed)


if __name__ == "__main__":
    main()
