"""CHIPLOG: a text log of the register writes to any sound chip (format in docs/chiplog.md).

  log = chiplog.load("tune.chiplog")        # or chiplog.parse(text)
  chiplog.save(log, "copy.chiplog")         # or chiplog.dumps(log)

It grew out of WSGLOG, whose files it reads too. The events of a Log are tuples in file order:
  ("tick", time, number)            the sound driver starts its step
  ("w", time, chip, reg, value)     a write. chip: 0 for the first one. reg: number, or a name such as "on"
  ("via", time, text)               the way the next writes took to the chip, such as an I/O port
  ("lost", time, count)             writes missing from the recording at this point
  ("mark", time, text)              a note
  ("loop", time), ("end", time)     loop point, end of the log
"""
import math
import re
from pathlib import Path

MAGIC = "#CHIPLOG 1"
MAGICS = (MAGIC, "#WSGLOG 1")
SECTIONS = ("header", "ticks", "waves", "events")
ENDS = ("finished", "looped", "cut", "broken")

# chip: (number of registers, bits per register, named registers and their bits, usual clock)
CHIPS = {
    "ym3526": (0x100, 8, {}, 3579545),
    "ym3812": (0x100, 8, {}, 3579545),
    "ymf262": (0x200, 8, {}, 14318180),
    "namco-wsg3": (0x20, 4, {"on": 1}, None),
    "namco-15xx": (0x40, 8, {"on": 1}, None),
    "namco-cus30": (0x140, 8, {"on": 1}, None),
}
OPL_CHIPS = {"ym3526": 72, "ym3812": 72, "ymf262": 288}      # Clocks per sample


class LogError(ValueError):
    pass


class Log:
    def __init__(self, header, events, ticks=None, waves=None):
        self.header = header
        self.events = events
        self.ticks = ticks or {}
        self.waves = waves or {}                             # Hex digits by number, and "sha1"

    @property
    def chips(self):
        chip = self.header["chip"]
        return chip if isinstance(chip, list) else [chip]

    @property
    def clock(self):
        return self.header["clock"]

    def __eq__(self, other):
        return isinstance(other, Log) and vars(self) == vars(other)


def per_chip(header, key, index):
    value = header.get(key)
    return value[index] if isinstance(value, list) else value


def chip_specs(header):
    """Return [(registers, bits, names)] of the chips. The header describes those not in CHIPS."""
    chips = header["chip"] if isinstance(header["chip"], list) else [header["chip"]]
    if not chips or not all(isinstance(c, str) for c in chips):
        raise LogError("chip must be a name or a list of names")
    for key in ("registers", "bits", "chip_clock"):
        value = header.get(key, 1)
        values = value if isinstance(value, list) else [value] * len(chips)
        if len(values) != len(chips) or not all(type(v) is int and v > 0 for v in values):
            raise LogError(f"{key} must be a positive number, or one for each chip")
    specs = []
    for i, chip in enumerate(chips):
        if chip in CHIPS:
            specs.append(CHIPS[chip][:3])
        elif "registers" in header and "bits" in header:
            specs.append((per_chip(header, "registers", i), per_chip(header, "bits", i), {}))
        else:
            raise LogError(f"unknown chip {chip!r}: the header must give its registers and bits")
    return specs


# ---- Reading ----

COMMENT = re.compile(r'((?:[^"#]|"(?:\\.|[^"\\])*")*)#')
TOKEN = re.compile(r'\s*("(?:\\.|[^"\\])*"|0x[0-9A-Fa-f]+|-?\d+|[A-Za-z_][\w\-]*|[\[\]{},=])')
STRING = r'("(?:\\.|[^"\\])*")'
WRITE = re.compile(r"(?:(\d+):)?(\w+)=([0-9A-Fa-f]+)")


def strip_comment(line):
    found = COMMENT.match(line)
    return (found.group(1) if found else line).strip()


def unquote(text):
    return re.sub(r"\\(.)", r"\1", text[1:-1])


def read_value(tokens):
    """Take one value from the front of the tokens."""
    token = tokens.pop(0)
    if token[0] == '"':
        return unquote(token)
    if token in ("true", "false"):
        return token == "true"
    if token == "[":
        items = []
        while tokens[0] != "]":
            items.append(read_value(tokens))
            if tokens[0] == ",":
                tokens.pop(0)
            elif tokens[0] != "]":
                raise ValueError
        tokens.pop(0)
        return items
    if token == "{":
        table = {}
        while tokens[0] != "}":
            key, equals = tokens.pop(0), tokens.pop(0)
            if equals != "=":
                raise ValueError
            table[key.strip('"')] = read_value(tokens)
            if tokens[0] == ",":
                tokens.pop(0)
            elif tokens[0] != "}":
                raise ValueError
        tokens.pop(0)
        return table
    return int(token, 16) if token.startswith("0x") else int(token)


def key_value(line):
    tokens, pos = [], 0
    while pos < len(line):
        found = TOKEN.match(line, pos)
        if not found:
            raise ValueError
        tokens.append(found.group(1))
        pos = found.end()
    key, equals = tokens.pop(0), tokens.pop(0)
    value = read_value(tokens)
    if equals != "=" or tokens:
        raise ValueError
    return key.strip('"'), value


def match(pattern, text):
    found = re.fullmatch(pattern, text, re.ASCII)
    if not found:
        raise ValueError
    return found.groups()


def read_event(line, specs, tick):
    """Return the events of a line. tick: the last tick event, or None."""
    word = line.split(None, 1)[0]
    if word == "@tick":
        number, time = map(int, match(r"@tick\s+(\d+)\s+t=(\d+)", line))
        if tick and number <= tick[2]:
            raise LogError("the tick numbers must increase")
        return [("tick", time, number)]
    if word in ("@mark", "@via"):
        time, text = match(word + r"\s+t=(\d+)\s+" + STRING, line)
        return [(word[1:], int(time), unquote(text))]
    if word == "@lost":
        time, count = map(int, match(r"@lost\s+t=(\d+)\s+n=(\d+)", line))
        return [("lost", time, count)]
    if word in ("@loop", "@end"):
        return [(word[1:], int(match(word + r"\s+t=(\d+)", line)[0]))]
    if word.startswith("@"):
        raise LogError(f"unknown event {word}")

    kind, time = match(r"(\+|t=)(\d+)", word)
    time = int(time)
    if kind == "+":
        if not tick:
            raise LogError("+ before the first @tick")
        time += tick[1]
    events = []
    for text in line.split()[1:]:
        found = WRITE.fullmatch(text)
        if not found:
            raise ValueError
        chip, reg, value = int(found[1] or 1) - 1, found[2], int(found[3], 16)
        if not 0 <= chip < len(specs):
            raise LogError(f"there is no chip {found[1]}")
        registers, bits, names = specs[chip]
        if reg in names:
            bits = names[reg]
        elif re.fullmatch(r"[0-9A-Fa-f]{2,}", reg) and int(reg, 16) < registers:
            reg = int(reg, 16)
        else:
            raise LogError(f"unknown register {reg}")
        if value >> bits:
            raise LogError(f"{found[3]} is too large for register {found[2]}")
        events.append(("w", time, chip, reg, value))
    if not events:
        raise ValueError
    return events


def parse(text):
    lines = text.lstrip("\ufeff").splitlines()
    if not lines or lines[0].strip() not in MAGICS:
        raise LogError(f"not a CHIPLOG file: the first line is not {MAGIC}")
    tables, section, specs, tick, last = {}, None, None, None, 0
    events = []
    for number, line in enumerate(lines[1:], 2):
        line = strip_comment(line)
        if not line:
            continue
        try:
            if section != "events" and line.startswith("["):
                name, = match(r"\[(\w+)\]", line)
                if name not in SECTIONS[SECTIONS.index(section) + 1 if section else 0:]:
                    raise LogError(f"unexpected section [{name}]")
                section = name
                tables[name] = {}
                if name == "events":
                    header = tables.get("header", {})
                    if "chip" not in header or type(header.get("clock")) is not int or header["clock"] <= 0:
                        raise LogError("[header] needs a chip and a clock")
                    specs = chip_specs(header)
            elif section == "events":
                if events and events[-1][0] == "end":
                    raise LogError("text after @end")
                new = read_event(line, specs, tick)
                if new[0][1] < last:
                    raise LogError("the time goes backward")
                last = new[0][1]
                if new[0][0] == "tick":
                    tick = new[0]
                events += new
            elif section:
                key, value = key_value(line)
                if section == "waves" and key != "sha1":
                    key, value = int(key), value.replace(" ", "")
                    int(value, 16)
                tables[section][key] = value
            else:
                raise LogError("text before [header]")
        except LogError as error:
            raise LogError(f"line {number}: {error}") from None
        except (ValueError, IndexError, AttributeError):
            raise LogError(f"line {number}: can't read {line!r}") from None
    if not events or events[-1][0] != "end":
        raise LogError("the log does not finish with @end")
    loops, ends = sum(e[0] == "loop" for e in events), tables["header"].get("ends")
    if loops > 1:
        raise LogError("more than one @loop")
    if ends is not None and (ends not in ENDS or (ends == "looped") != bool(loops)):
        raise LogError(f"ends must be one of {', '.join(ENDS)}, and looped only with an @loop")
    return Log(tables["header"], events, tables.get("ticks"), tables.get("waves"))


def load(path):
    return parse(Path(path).read_text(encoding="utf-8"))


# ---- Writing ----

def format_value(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, list):
        return "[" + ", ".join(map(format_value, value)) + "]"
    if isinstance(value, dict):
        return "{ " + ", ".join(f"{k} = {format_value(v)}" for k, v in value.items()) + " }"
    # A line break can't be in a string, and some titles have one
    return '"' + " ".join(value.splitlines()).replace("\\", "\\\\").replace('"', '\\"') + '"'


def note_name(hz):
    note = 69 + 12 * math.log2(hz / 440)
    nearest = round(note)
    name = "C C# D D# E F F# G G# A A# B".split()[nearest % 12]
    return f"{name}{nearest // 12 - 1} {round((note - nearest) * 100):+d}c"


class OplNotes:
    """Describes the notes that the writes to an OPL chip start, for the comments."""
    DRUMS = ("hi-hat", "cymbal", "tom", "snare", "bass drum")

    def __init__(self, chip, clock):
        self.rate = clock / OPL_CHIPS[chip]
        self.regs = {}

    def write(self, reg, value):
        old = self.regs.get(reg, 0)
        self.regs[reg] = value
        bank, low = reg & 0x100, reg & 0xFF
        if 0xB0 <= low <= 0xB8 and value & 0x20 and not old & 0x20:
            pitch = (value & 3) << 8 | self.regs.get(reg - 0x10, 0)
            channel = low - 0xB0 + (10 if bank else 1)
            if pitch:
                return f"ch {channel} {note_name(pitch * self.rate / (1 << 20 - (value >> 2 & 7)))}"
        elif reg == 0xBD and value & 0x20:
            pressed = value & 0x1F & ~(old if old & 0x20 else 0)
            return ", ".join(name for bit, name in enumerate(self.DRUMS) if pressed >> bit & 1)
        return ""


def dumps(log, comments=True, per_line=8):
    """The log as text. comments: tell the notes that the writes to an OPL chip start."""
    specs = chip_specs(log.header)
    out = [MAGIC, "", "[header]"] + [f"{k} = {format_value(v)}" for k, v in log.header.items()]
    if log.ticks:
        out += ["", "[ticks]"] + [f"{k} = {format_value(v)}" for k, v in log.ticks.items()]
    if log.waves:
        out += ["", "[waves]"] + [f"{k} = {format_value(v)}" for k, v in log.waves.items()]
    out += ["", "[events]"]

    notes = {}
    if comments:
        for i, chip in enumerate(log.chips):
            if chip in OPL_CHIPS:
                notes[i] = OplNotes(chip, per_chip(log.header, "chip_clock", i) or CHIPS[chip][3])
    tick, line_time, line, heard = None, None, [], []

    def flush():
        if line:
            start = f"t={line_time}" if tick is None else f"+{line_time - tick}"
            text = " ".join([start] + line)
            out.append(f"{text:<24}# {'; '.join(heard)}" if heard else text)
            line.clear()
            heard.clear()

    for kind, time, *rest in log.events:
        if kind == "w":
            chip, reg, value = rest
            if time != line_time or len(line) >= per_line:
                flush()
            line_time = time
            registers, bits, names = specs[chip]
            if isinstance(reg, int):
                name = f"{reg:0{max(2, len(f'{registers - 1:X}'))}X}"
            else:
                name, bits = reg, names[reg]
            line.append(f"{f'{chip + 1}:' if chip else ''}{name}={value:0{(bits + 3) // 4}X}")
            text = notes[chip].write(reg, value) if chip in notes else ""
            if text:
                heard.append(text)
            continue
        flush()
        if kind == "tick":
            tick = time
            out.append(f"@tick {rest[0]} t={time}")
        elif kind == "lost":
            out.append(f"@lost t={time} n={rest[0]}")
        elif kind in ("mark", "via"):
            out.append(f"@{kind} t={time} {format_value(rest[0])}")
        else:
            out.append(f"@{kind} t={time}")
    return "\n".join(out) + "\n"


def save(log, path, **options):
    Path(path).write_text(dumps(log, **options), encoding="utf-8", newline="\n")
