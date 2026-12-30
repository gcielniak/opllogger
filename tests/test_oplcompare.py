"""Checks of tools/oplcompare.py on small made-up recordings."""
import gzip
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import oplcompare  # noqa: E402
import opllog2vgm  # noqa: E402


def tune(pitches, start=0.0, speed=1.0, channel=0):
    """One note every half second, as (seconds, register, value)."""
    writes = [(start, 0x40 + channel, 0x10)]
    for i, pitch in enumerate(pitches):
        time = start + i * 0.5 * speed
        writes += [(time, 0xB0 + channel, 0), (time, 0xA0 + channel, pitch), (time, 0xB0 + channel, 0x31)]
    return writes


class Notes(unittest.TestCase):
    def test_reset_key_on_is_not_a_note(self):
        self.assertEqual(oplcompare.notes([(0, 0xA0, 0), (0, 0xB0, 0x20)]), [])

    def test_slide_is_not_a_new_note(self):
        self.assertEqual(len(oplcompare.notes(tune([10]) + [(0.1, 0xA0, 9), (0.1, 0xB0, 0x31)])), 1)

    def test_drums(self):
        found = oplcompare.notes([(0, 0xBD, 0x30), (1, 0xBD, 0x31), (2, 0xBD, 0x20), (3, 0xBD, 0x31)])
        self.assertEqual([(t, n[1]) for t, n in found], [(0, 0x10), (1, 0x01), (3, 0x11)])


class Compare(unittest.TestCase):
    PITCHES = [10, 20, 30, 20, 50, 60, 15, 25]

    def test_same_with_other_start_and_speed(self):
        r = oplcompare.compare(tune(self.PITCHES), tune(self.PITCHES, start=7, speed=1.01))
        self.assertEqual((r["same"], r["different"], r["channels"]), (8, 0, True))
        self.assertAlmostEqual(r["speed"], 0.01)
        self.assertAlmostEqual(r["worst"], 0)
        self.assertAlmostEqual(r["lag"], 3.5 * 0.01)

    def test_other_length(self):
        r = oplcompare.compare(tune(self.PITCHES[2:]), tune(self.PITCHES[:6]))
        self.assertEqual((r["same"], r["different"]), (4, 0))

    def test_wrong_and_missing_notes(self):
        wrong = self.PITCHES[:3] + [99] + self.PITCHES[4:]
        self.assertEqual(oplcompare.compare(tune(self.PITCHES), tune(wrong))["different"], 1)
        missing = self.PITCHES[:3] + self.PITCHES[4:]
        self.assertEqual(oplcompare.compare(tune(self.PITCHES), tune(missing))["different"], 1)

    def test_other_volume(self):
        quiet = [(t, r, 0x20 if r == 0x40 else v) for t, r, v in tune(self.PITCHES)]
        self.assertEqual(oplcompare.compare(tune(self.PITCHES), quiet)["same"], 0)

    def test_other_channel(self):
        first = [(0, 0x42, 0x10)] + tune(self.PITCHES)
        r = oplcompare.compare(first, tune(self.PITCHES, channel=2))
        self.assertEqual((r["same"], r["different"], r["channels"]), (8, 0, False))


class Files(unittest.TestCase):
    def test_vgm_commands(self):
        body = bytes((0x5A, 0x20, 1, 0x62, 0x63, 0x70, 0x7F, 0x61, 0x10, 0x27,
                      0x67, 0x66, 0, 2, 0, 0, 0, 0x5A, 0x5A, 0x50, 0x9F, 0xB4, 1, 2, 0x93, *range(10),
                      0x5F, 0x05, 1, 0x66, 0x5A, 0, 0))
        header = bytearray(0x80)
        header[:4] = b"Vgm "
        struct.pack_into("<I", header, 0x08, 0x151)
        struct.pack_into("<I", header, 0x34, 0x80 - 0x34)
        data = bytes(header) + body
        expected = [(0, 0x20, 1), ((735 + 882 + 1 + 16 + 10000) / 44100, 0x105, 1)]
        self.assertEqual(oplcompare.read_vgm(data), expected)
        self.assertEqual(oplcompare.read_vgm(gzip.compress(data)), expected)
        with self.assertRaises(ValueError):
            oplcompare.read_vgm(b"x" * 100)

    def test_log_against_its_vgm(self):
        writes = tune([10, 20, 30, 40], start=1)
        records = b"".join(struct.pack("<I4B", round(t * 1e6), r, 0, v, 0) for t, r, v in writes)
        log = struct.pack("<8sHHHHII8s", b"PMOPLLOG", 1, 32, 8, 0, 1_000_000, 0, bytes(8)) + records
        full, _, tick_hz = opllog2vgm.read_log(log)[:3]
        vgm, _ = opllog2vgm.make_vgm(full, tick_hz, False, 0, 1)
        r = oplcompare.compare(oplcompare.read_log(log), oplcompare.read_vgm(vgm))
        self.assertEqual((r["same"], r["different"]), (4, 0))
        self.assertLess(r["worst"], 1 / 44100)


if __name__ == "__main__":
    unittest.main()
