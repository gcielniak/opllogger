#!/usr/bin/env python3
"""Convert PicoMEM OPL logs (OPLnnnnn.LOG, format in docs/log-format.md) to VGM files.

  python opllog2vgm.py OPL00001.LOG                  -> OPL00001.vgm
  python opllog2vgm.py OPL00001.LOG -o prince.vgz    -> compressed VGM
  python opllog2vgm.py --check OPL*.LOG              -> only check the logs

Each conversion also reports the lost writes, the odd gaps and how steady the clock is.
"""
import argparse
import cmath
import glob
import gzip
import math
import struct
import sys
from pathlib import Path

LOG_HEADER = struct.Struct("<8sHHHHII8s")
LOG_RECORD = struct.Struct("<I4B")           # time, register, bank, value, type
SRC_388, SRC_SB, SRC_SB8 = 0x00, 0x01, 0x02
REC_TIMEHIGH, REC_LOST, REC_END = 0x80, 0x81, 0x82

VGM_RATE = 44100
VGM_VERSION = 0x151
VGM_HEADER_SIZE = 0x80
OPL2_CLOCK, OPL3_CLOCK = 3579545, 14318180
CMD_OPL2, CMD_OPL3_BANK0, CMD_OPL3_BANK1 = 0x5A, 0x5E, 0x5F
CMD_WAIT, CMD_END = 0x61, 0x66
TIMER_REGS = (0x02, 0x03, 0x04)              # Bank 0. No effect on the sound


def read_log(data):
    """Return (writes, lost, tick_hz), with writes a list of (time, source, register, value).
    Bit 8 of the register is the bank. The time is in units of 1/tick_hz second."""
    writes, lost_at, _, tick_hz = read_full_log(data)
    return writes, sum(count for _, count in lost_at), tick_hz


def read_full_log(data):
    """Return (writes, lost_at, complete, tick_hz). lost_at: (time, number) of the lost writes.
    complete: the log has its end record."""
    if len(data) < LOG_HEADER.size:
        raise ValueError("not a PicoMEM OPL log")
    magic, version, header_size, record_size, _, tick_hz, _, _ = LOG_HEADER.unpack_from(data)
    if magic != b"PMOPLLOG":
        raise ValueError("not a PicoMEM OPL log")
    if version != 1 or record_size != LOG_RECORD.size or not tick_hz:
        raise ValueError(f"log format version {version} is not supported")

    writes, lost_at, complete, high = [], [], False, 0
    for pos in range(header_size, len(data) - record_size + 1, record_size):
        time, b0, b1, b2, kind = LOG_RECORD.unpack_from(data, pos)
        if kind == REC_TIMEHIGH:
            high = b0 | b1 << 8 | b2 << 16
        elif kind == REC_LOST:
            lost_at.append((high << 32 | time, b0 | b1 << 8 | b2 << 16))
        elif kind == REC_END:
            complete = True
            break
        elif kind in (SRC_388, SRC_SB, SRC_SB8):
            writes.append((high << 32 | time, kind, b0 | (b1 & 1) << 8, b2))
    return writes, lost_at, complete, tick_hz


def is_opl3(writes):
    """OPL3 programs switch the chip to OPL3 mode with bit 0 of register 105h."""
    return any(reg == 0x105 and value & 1 for _, _, reg, value in writes)


def first_note_time(writes):
    """Time of the first key on (melodic or percussion), or of the first write if none."""
    for time, _, reg, value in writes:
        if 0xB0 <= reg & 0xFF <= 0xB8 and value & 0x20 or reg == 0xBD and value & 0x20 and value & 0x1F:
            return time
    return writes[0][0]


def wait_commands(samples):
    out = bytearray()
    while samples:
        n = min(samples, 0xFFFF)
        out += struct.pack("<BH", CMD_WAIT, n)
        samples -= n
    return out


def gd3_tag(title, game):
    # English/Japanese pairs: track, game, system, author. Then date, converter, notes
    fields = [title, "", game, "", "IBM PC/AT", "", "", "", "", "opllog2vgm", ""]
    text = "".join(f + "\0" for f in fields).encode("utf-16-le")
    return b"Gd3 " + struct.pack("<II", 0x100, len(text)) + text


def make_vgm(writes, tick_hz, opl3, start, tail, title="", game=""):
    """The writes before "start" are kept, all at time 0, as they can prepare the chip."""
    body = bytearray()
    now = 0
    for time, _, reg, value in writes:
        # Convert the absolute time, so that the rounding errors do not add up
        sample = (max(time - start, 0) * VGM_RATE + tick_hz // 2) // tick_hz
        body += wait_commands(sample - now)
        now = sample
        if opl3:
            body += bytes((CMD_OPL3_BANK1 if reg & 0x100 else CMD_OPL3_BANK0, reg & 0xFF, value))
        else:
            body += bytes((CMD_OPL2, reg & 0xFF, value))
    end = round(tail * VGM_RATE)
    body += wait_commands(end)
    now += end
    body.append(CMD_END)

    gd3 = gd3_tag(title, game)
    gd3_pos = VGM_HEADER_SIZE + len(body)
    header = bytearray(VGM_HEADER_SIZE)
    header[0:4] = b"Vgm "
    for offset, value in (
        (0x04, gd3_pos + len(gd3) - 0x04),   # File size
        (0x08, VGM_VERSION),
        (0x14, gd3_pos - 0x14),
        (0x18, now),                         # Length in samples
        (0x34, VGM_HEADER_SIZE - 0x34),      # Start of the data
        (0x5C, OPL3_CLOCK) if opl3 else (0x50, OPL2_CLOCK),
    ):
        struct.pack_into("<I", header, offset, value)
    return bytes(header + body + gd3), now / VGM_RATE


# ---- Log check ----
#
# DOS music drivers run from the PC timer, so the writes come in groups that start on the
# steps of a regular clock. A group that is off these steps was sent late by the program, or
# was recorded at the wrong time.

GROUP_PAUSE = 0.001                          # Seconds without a write before a new group
MIN_GROUPS = 24                              # Needed to find the timer
WINDOW = 48                                  # Groups used at once to find the timer
RATE_MIN, RATE_MAX = 15, 1000                # Hz
BIOS_RATE = 14318180 / 12 / 65536            # Hz, the default rate of the PC timer


def group_times(writes, tick_hz):
    times, last = [], None
    for time, *_ in writes:
        if last is None or time - last > GROUP_PAUSE * tick_hz:
            times.append(time / tick_hz)
        last = time
    return times


def phase(times, rate):
    """Time of a step of a clock of this rate, and how well the times match it (0 to 1)."""
    total = sum(cmath.exp(2j * math.pi * rate * (t - times[0])) for t in times)
    return times[0] + cmath.phase(total) / (2 * math.pi * rate), abs(total) / len(times)


def typical_error(times, rate):
    start, _ = phase(times, rate)
    return sorted(abs(((t - start) * rate + 0.5) % 1 - 0.5) / rate for t in times)[len(times) // 2]


def candidate_rates(times):
    step = 1 / (6 * (times[-1] - times[0]))
    rates = (RATE_MIN + i * step for i in range(int((RATE_MAX - RATE_MIN) / step)))
    for _, rate in sorted(((phase(times, r)[1], r) for r in rates), reverse=True)[:40]:
        delta = step / 2
        while delta > step / 100:
            rate = max((rate - delta, rate, rate + delta), key=lambda r: phase(times, r)[1])
            delta /= 2
        yield rate


def find_rate(times):
    """Rate of the slowest clock that explains the times, or None."""
    windows = [times[i:i + WINDOW] for i in range(0, len(times) - WINDOW + 1, WINDOW)] or [times]
    windows.sort(key=lambda w: w[-1] - w[0])       # The longest ones have the pauses between tunes
    windows = windows[:max(5, len(windows) * 3 // 4)]
    windows = windows[::max(1, len(windows) // 5)]
    found = []
    for window in windows:
        for rate in candidate_rates(window):
            errors = sorted(min(typical_error(w, rate * (1 + d * 1e-5)) for d in (-1, 0, 1)) for w in windows)
            error = errors[len(errors) // 2]
            if error < 1 / rate / 40:              # Else it can be chance
                found.append((error, rate))
    if not found:
        return None
    limit = min(found)[0] * 1.5 + 8e-6             # A multiple of the rate fits as well
    return min(rate for error, rate in found if error <= limit)


def fit_line(steps, times):
    """Return (start, period) of the clock with the smallest errors."""
    n = len(steps)
    mean_step, mean_time = sum(steps) / n, sum(times) / n
    period = (sum((s - mean_step) * (t - mean_time) for s, t in zip(steps, times))
              / sum((s - mean_step) ** 2 for s in steps))
    return mean_time - period * mean_step, period


def follow_timer(times):
    """Return (rate, errors, off, jumps), or None if the writes do not follow a timer.
    errors: (time, error) of the groups on a step. off: times of the single groups that are
    not. jumps: (time, size) where the clock moved and then went on from the new position."""
    rate = find_rate(times) if len(times) >= MIN_GROUPS else None
    if not rate:
        return None
    limit = min(1 / rate / 6, 0.004)
    errors, off, jumps, rates = [], [], [], []
    before = None                                  # Clock before the jump
    i = 0
    while len(times) - i >= 8:
        start, match = phase(times[i:i + 12], rate)
        if match < 0.8:
            off.append(times[i])
            i += 1
            continue
        steps, good, bad = [], [], []
        step, period, missed, j = 0, 1 / rate, 0, i
        while j < len(times) and missed < 8:
            n = round((times[j] - start) / period)
            error = times[j] - start - n * period
            if abs(error) <= limit:
                step += n
                steps.append(step)
                good.append(times[j])
                missed = 0
                start += n * period + 0.2 * error
                if len(steps) % 16 == 0:
                    zero, period = fit_line(steps[-200:], good[-200:])
                    start = zero + period * step
            else:
                bad.append(times[j])
                missed += 1
            j += 1
        if len(set(steps)) < 8:
            off.append(times[i])
            i += 1
            continue
        if missed:
            del bad[-missed:]                      # They start the next part
        i = j - missed
        zero, period = fit_line(steps, good)
        if before:
            moved = (good[0] - before[0]) / before[1]
            jumps.append((good[0], (moved - round(moved)) * before[1]))
        before = zero, period
        errors += [(t, t - zero - period * s) for s, t in zip(steps, good)]
        off += bad
        rates.append((len(good), 1 / period))
    if len(errors) < len(times) * 0.6:
        return None
    return max(rates)[1], errors, sorted(off + times[i:]), jumps


def odd_gaps(writes, tick_hz):
    """Return (longest, odd): the longest time without a write, and the ones that are at least
    1 second and much longer than usual in this log, while a note is on. As (length, time)."""
    held, last, gaps = set(), None, []
    for time, _, reg, value in writes:
        if last is not None and time - last > GROUP_PAUSE * tick_hz:
            gaps.append(((time - last) / tick_hz, last / tick_hz, bool(held)))
        last = time
        if 0xB0 <= reg & 0xFF <= 0xB8:
            (held.add if value & 0x20 else held.discard)(reg)
    if not gaps:
        return (0, 0), []
    usual = sorted(gaps)[len(gaps) * 95 // 100][0]
    return max(gaps)[:2], [gap[:2] for gap in gaps if gap[2] and gap[0] >= max(1, 10 * usual)]


def clock_text(seconds):
    return f"{int(seconds) // 60}:{seconds % 60:05.2f}"


def places(items, count=5):
    return ", ".join(items[:count]) + (f" and {len(items) - count} more" if len(items) > count else "")


def check_report(writes, lost_at, complete, tick_hz):
    """Return the lines to show. The writes are all those of the log."""
    lines = []
    if lost_at:
        lines.append(f"WARNING, lost writes: {sum(n for _, n in lost_at)}, at "
                     + places([f"{clock_text(t / tick_hz)} ({n})" for t, n in lost_at]))
    else:
        lines.append("Lost writes: none")
    if not complete:
        lines.append("End of the log: missing (power cut?), up to the last 2 seconds or so are not there")

    longest, odd = odd_gaps(writes, tick_hz)
    if odd:
        lines.append("Odd gaps: " + places([f"{size:.1f} s at {clock_text(t)}" for size, t in odd])
                     + ", with a note on")
    else:
        lines.append(f"Odd gaps: none (longest pause {longest[0]:.1f} s at {clock_text(longest[1])})")

    times = group_times(writes, tick_hz)
    timer = follow_timer(times)
    if not timer:
        lines.append("Clock: can't tell, " + ("the log is too short" if len(times) < MIN_GROUPS
                                             else "the writes do not follow a regular timer"))
        return lines
    rate, errors, off, jumps = timer
    sizes = sorted(abs(e) * 1e6 for _, e in errors)
    worst_time, worst = max(errors, key=lambda e: abs(e[1]))
    lines.append(f"Clock: {len(errors)} of {len(times)} groups of writes are on the steps of a {rate:.3f} Hz timer")
    lines.append(f"  Error: {sizes[len(sizes) // 2]:.0f} us typical, {sizes[len(sizes) * 99 // 100]:.0f} us for 99%, "
                 f"{abs(worst) * 1e6:.0f} us at worst ({clock_text(worst_time)})")
    if abs(rate / BIOS_RATE - 1) < 5e-4:
        lines.append(f"  Speed: {(rate / BIOS_RATE - 1) * 1e6:+.0f} ppm from the standard PC timer")
    if off:
        lines.append("  Off the steps: " + places([clock_text(t) for t in off])
                     + " (normal for the setup, and for sounds started by a key)")
    if jumps:
        lines.append("  Clock moved: " + places([f"{size * 1000:+.1f} ms at {clock_text(t)}" for t, size in jumps])
                     + " (normal when a program starts its timer again, such as between two tunes)")
    return lines


def check(log, args):
    writes, lost_at, complete, tick_hz = read_full_log(log.read_bytes())
    print(f"{log}: {len(writes)} writes")
    for line in check_report(writes, lost_at, complete, tick_hz):
        print("  " + line)


def convert(log, args):
    writes, _, tick_hz = read_log(log.read_bytes())
    opl3 = is_opl3(writes) if args.chip == "auto" else args.chip == "opl3"
    if not opl3:
        # On an OPL2 card, the Sound Blaster ports +0 to +3 are the CMS chips. There is no bank 1
        kept = [w for w in writes if w[1] != SRC_SB and not w[2] & 0x100]
        if len(kept) != len(writes):
            print(f"Note: ignored {len(writes) - len(kept)} writes that are not for an OPL2 (try --chip opl3)")
        writes = kept
    writes = [w for w in writes if w[2] not in TIMER_REGS]
    if not writes:
        raise ValueError("no OPL music in this log")

    start = 0 if args.keep_silence else first_note_time(writes)
    vgm, seconds = make_vgm(writes, tick_hz, opl3, start, args.tail, args.title, args.game)
    output = args.output or log.with_suffix(".vgm")
    output.write_bytes(gzip.compress(vgm) if output.suffix.lower() == ".vgz" else vgm)
    print(f"{output}: {'OPL3' if opl3 else 'OPL2'}, {len(writes)} writes, {int(seconds) // 60}:{seconds % 60:04.1f}")
    check(log, args)


def main():
    parser = argparse.ArgumentParser(description="Convert PicoMEM OPL logs to VGM, and check them")
    parser.add_argument("logs", type=Path, nargs="+", metavar="log")
    parser.add_argument("-o", "--output", type=Path, help="output file, compressed if it ends with .vgz")
    parser.add_argument("--check", action="store_true", help="only check the logs, do not convert them")
    parser.add_argument("--chip", choices=("auto", "opl2", "opl3"), default="auto")
    parser.add_argument("--keep-silence", action="store_true", help="keep the silence before the first note")
    parser.add_argument("--tail", type=float, default=1.0, help="seconds to add after the last write (default: 1)")
    parser.add_argument("--title", default="", help="track name to store in the file")
    parser.add_argument("--game", default="", help="game name to store in the file")
    args = parser.parse_args()
    if args.tail < 0:
        parser.error("--tail can't be negative")

    logs = []
    for log in args.logs:                          # The Windows command line does not expand OPL*.LOG
        names = [] if log.exists() else sorted(glob.glob(str(log)))
        logs += [Path(name) for name in names] or [log]
    if args.output and (len(logs) > 1 or args.check):
        parser.error("-o needs a single log to convert")

    failed = False
    for log in logs:
        try:
            (check if args.check else convert)(log, args)
        except (OSError, ValueError) as error:
            print(f"{log}: {error}", file=sys.stderr)
            failed = True
    sys.exit(failed)


if __name__ == "__main__":
    main()
