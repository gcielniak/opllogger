"""Checks of tools/opllog2vgm.py on small made-up logs."""
import gzip
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))
import opllog2vgm  # noqa: E402

NOTE = [(0, 0x20, 0, 0x01, 0), (100, 0xA0, 0, 0x44, 0), (1_000_000, 0xB0, 0, 0x32, 0), (2_000_000, 0xB0, 0, 0x12, 0)]


def make_log(records, version=1):
    """records: (time, register, bank, value, type)"""
    header = struct.pack("<8sHHHHII8s", b"PMOPLLOG", version, 32, 8, 0x220, 1_000_000, 0, bytes(8))
    return header + b"".join(struct.pack("<I4B", *r) for r in records)


def vgm_events(vgm):
    """Return [(sample, command, register, value)] and the total number of samples."""
    pos, now, events = 0x34 + struct.unpack_from("<I", vgm, 0x34)[0], 0, []
    while vgm[pos] != 0x66:
        if vgm[pos] == 0x61:
            now += struct.unpack_from("<H", vgm, pos + 1)[0]
        else:
            events.append((now, *vgm[pos:pos + 3]))
        pos += 3
    return events, now


class ReadLog(unittest.TestCase):
    def test_records(self):
        writes, lost, tick_hz = opllog2vgm.read_log(make_log([
            (5, 0x20, 0, 0x01, 0x00),
            (6, 0x05, 1, 0x01, 0x02),
            (7, 0x03, 0x02, 0, 0x81),          # 515 writes lost
            (8, 0, 0, 0, 0x90),                # Unknown type: ignored
            (0, 1, 0, 0, 0x80),                # Time bits 32-55 = 1
            (9, 0x40, 0, 0x3F, 0x01),
            (10, 0, 0, 0, 0x82),
            (11, 0x20, 0, 0x02, 0x00),         # After the end: ignored
        ]))
        self.assertEqual(writes, [(5, 0, 0x20, 1), (6, 2, 0x105, 1), ((1 << 32) + 9, 1, 0x40, 0x3F)])
        self.assertEqual((lost, tick_hz), (515, 1_000_000))

    def test_no_end_record(self):
        """After a power cut the end record is missing and the last record can be cut."""
        self.assertEqual(len(opllog2vgm.read_log(make_log(NOTE) + b"\1\2\3")[0]), 4)

    def test_bad_files(self):
        for data in (b"", b"x" * 100, make_log(NOTE, version=2)):
            with self.assertRaises(ValueError):
                opllog2vgm.read_log(data)


class Convert(unittest.TestCase):
    def convert(self, records, *options, name="out.vgm"):
        with tempfile.TemporaryDirectory() as folder:
            log, out = Path(folder, "in.log"), Path(folder, name)
            log.write_bytes(make_log(records))
            run = subprocess.run([sys.executable, str(TOOLS / "opllog2vgm.py"), str(log), "-o", str(out), *options],
                                 capture_output=True, text=True)
            return run, out.read_bytes() if out.exists() else None

    def test_opl2(self):
        _, vgm = self.convert(NOTE)
        self.assertEqual(vgm[:4], b"Vgm ")
        self.assertEqual(struct.unpack_from("<I", vgm, 4)[0], len(vgm) - 4)
        self.assertEqual(struct.unpack_from("<I", vgm, 0x50)[0], 3579545)
        events, total = vgm_events(vgm)
        # The silence before the first note is removed, the setup before it is kept
        self.assertEqual(events, [(0, 0x5A, 0x20, 1), (0, 0x5A, 0xA0, 0x44), (0, 0x5A, 0xB0, 0x32),
                                  (44100, 0x5A, 0xB0, 0x12)])
        self.assertEqual(total, 88200)
        self.assertEqual(struct.unpack_from("<I", vgm, 0x18)[0], total)

    def test_keep_silence(self):
        _, vgm = self.convert(NOTE, "--keep-silence", "--tail", "0")
        self.assertEqual([e[0] for e in vgm_events(vgm)[0]], [0, 4, 44100, 88200])

    def test_opl3(self):
        _, vgm = self.convert([(0, 0x05, 1, 0x01, 2), *NOTE, (3_000_000, 0xB0, 1, 0x20, 2)])
        self.assertEqual(struct.unpack_from("<I", vgm, 0x5C)[0], 14318180)
        events, _ = vgm_events(vgm)
        self.assertEqual(events[0][1:], (0x5F, 0x05, 1))
        self.assertEqual(events[1][1:], (0x5E, 0x20, 1))

    def test_dropped_writes(self):
        """The timer registers, and the CMS ports of an OPL2 Sound Blaster, are left out."""
        run, vgm = self.convert([(0, 0x02, 0, 9, 0), (0, 0x04, 0, 0x80, 0), (0, 0x20, 0, 9, 1), *NOTE])
        self.assertEqual(len(vgm_events(vgm)[0]), len(NOTE))
        self.assertIn("ignored 1 writes", run.stdout)

    def test_compressed(self):
        self.assertEqual(gzip.decompress(self.convert(NOTE, name="out.vgz")[1]), self.convert(NOTE)[1])

    def test_no_music(self):
        run, vgm = self.convert([(0, 0x04, 0, 0x80, 0)])
        self.assertNotEqual(run.returncode, 0)
        self.assertIsNone(vgm)


class Check(unittest.TestCase):
    """The check of the lost writes, gaps and clock, on a made-up tune of 40 seconds."""
    TICK = 65536 / (14318180 / 12) * 1e6

    def tune(self, delay=lambda tick: 0):
        """A note every 2 or 3 timer ticks. delay: microseconds to add to the writes of a tick."""
        records, tick, i = [], 0, 0
        while tick < 728:
            time = 500_000 + round(tick * self.TICK) + (i * 7919) % 30 + delay(tick)
            records += [(time, 0xB0, 0, 0x12, 0), (time + 40, 0xA0, 0, i % 200, 0), (time + 80, 0xB0, 0, 0x32, 0)]
            tick += 2 + i * i % 5 % 2
            i += 1
        return records

    def report(self, records, end=True):
        data = make_log(records + ([(records[-1][0] + 1000, 0, 0, 0, 0x82)] if end else []))
        writes, lost_at, complete, tick_hz = opllog2vgm.read_full_log(data)
        return "\n".join(opllog2vgm.check_report(writes, lost_at, complete, tick_hz))

    def test_good_log(self):
        report = self.report(self.tune())
        self.assertIn("Lost writes: none", report)
        self.assertIn("Odd gaps: none", report)
        self.assertRegex(report, r"Clock: (\d+) of \1 groups .* 18\.20\d Hz")
        self.assertRegex(report, r"Speed: [+-]\d ppm")
        for text in ("Off the steps", "Clock moved", "End of the log"):
            self.assertNotIn(text, report)

    def test_lost_writes(self):
        report = self.report(sorted(self.tune() + [(20_000_000, 0x03, 0x02, 0, 0x81)]))
        self.assertIn("lost writes: 515, at 0:20.00 (515)", report)

    def test_no_end(self):
        self.assertIn("End of the log: missing", self.report(self.tune(), end=False))

    def test_late_group(self):
        ticks = [round((r[0] - 500_000) / self.TICK) for r in self.tune()]
        late = ticks[len(ticks) // 2]
        report = self.report(self.tune(lambda tick: 12_000 if tick == late else 0))
        self.assertIn("Off the steps: " + opllog2vgm.clock_text((500_000 + late * self.TICK + 12_000) / 1e6), report)
        self.assertNotIn("Clock moved", report)

    def test_delay(self):
        """12 ms are added to all the writes from the middle of the tune."""
        report = self.report(self.tune(lambda tick: 12_000 if tick > 364 else 0))
        self.assertIn("Clock moved: +12.0 ms at 0:20.", report)

    def test_gap(self):
        report = self.report(self.tune(lambda tick: 5_000_000 if tick > 364 else 0))
        self.assertRegex(report, r"Odd gaps: 5\.\d s at 0:20\.")

    def test_no_timer(self):
        random, time, records = 1, 0, []
        for _ in range(100):
            random = random * 16807 % 0x7FFFFFFF
            time += 20_000 + random % 200_000
            records.append((time, 0xA0, 0, 1, 0))
        self.assertIn("do not follow a regular timer", self.report(records))
        self.assertIn("too short", self.report(NOTE))

    def test_command(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ("a.log", "b.log"):
                Path(folder, name).write_bytes(make_log(NOTE))
            Path(folder, "c.log").write_bytes(b"bad")
            tool = [sys.executable, str(TOOLS / "opllog2vgm.py")]
            run = subprocess.run([*tool, "--check", str(Path(folder, "*.log"))], capture_output=True, text=True)
            self.assertEqual(run.stdout.count("Lost writes: none"), 2)
            self.assertIn("c.log: not a PicoMEM OPL log", run.stderr)
            self.assertEqual(run.returncode, 1)
            self.assertEqual(list(Path(folder).glob("*.vgm")), [])
            run = subprocess.run([*tool, str(Path(folder, "a.log")), str(Path(folder, "b.log"))],
                                 capture_output=True, text=True)
            self.assertEqual(len(list(Path(folder).glob("*.vgm"))), 2)
            self.assertEqual(run.stdout.count("Lost writes: none"), 2)


if __name__ == "__main__":
    unittest.main()
