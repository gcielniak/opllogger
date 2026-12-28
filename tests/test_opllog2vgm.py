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


if __name__ == "__main__":
    unittest.main()
