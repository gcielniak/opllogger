"""Checks of tools/chiplog.py and tools/chiplogconv.py on small made-up recordings."""
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))
import chiplog  # noqa: E402
import chiplogconv  # noqa: E402
import oplcompare  # noqa: E402
import opllog2vgm  # noqa: E402

OPL = '#CHIPLOG 1\n[header]\nchip = "ym3812"\nclock = 1000\n[events]\n'
WSG = """#WSGLOG 1
[header]
chip   = "namco-wsg3"
clock  = 6144000              # a comment
title  = "Song #9 \\"A\\""
[ticks]
nominal = [49152, 52224]
[waves]
0 = "79ABCDDEEEDDCBA9 7543211000112345"
[events]
t=0 on=0
@tick 0 t=10
+5 05=2 15=F on=1             # v1 wave 2
@mark t=16 "coin"
@loop t=101376
@tick 1 t=101376
@end t=202752
"""


def make_log(records, stamp=0x5D9F9145):
    """records: (time, register, bank, value, type)"""
    header = struct.pack("<8sHHHHII8s", b"PMOPLLOG", 1, 32, 8, 0x220, 1_000_000, stamp, bytes(8))
    return header + b"".join(struct.pack("<I4B", *r) for r in records)


class Format(unittest.TestCase):
    def test_wsglog(self):
        log = chiplog.parse(WSG)
        self.assertEqual(log.header["title"], 'Song #9 "A"')
        self.assertEqual(log.ticks, {"nominal": [49152, 52224]})
        self.assertEqual(log.events, [
            ("w", 0, 0, "on", 0), ("tick", 10, 0), ("w", 15, 0, 5, 2), ("w", 15, 0, 0x15, 15), ("w", 15, 0, "on", 1),
            ("mark", 16, "coin"), ("loop", 101376), ("tick", 101376, 1), ("end", 202752)])
        text = chiplog.dumps(log)
        self.assertTrue(text.startswith("#CHIPLOG 1\n"))
        self.assertIn("+5 05=2 15=F on=1\n", text)
        self.assertEqual(chiplog.parse(text), log)
        self.assertEqual(chiplog.parse(WSG.replace("#WSGLOG", "#CHIPLOG")), log)

    def test_other_and_several_chips(self):
        text = ('#CHIPLOG 1\n[header]\nchip = ["ay8910", "ymf262"]\nclock = 1000\nregisters = [16, 512]\n'
                'bits = [8, 8]\n[events]\nt=1 0F=80 2:105=01\n@end t=2\n')
        log = chiplog.parse(text)
        self.assertEqual(log.events[:2], [("w", 1, 0, 15, 0x80), ("w", 1, 1, 0x105, 1)])
        self.assertEqual(chiplog.parse(chiplog.dumps(log)), log)

    def test_comments_name_the_notes(self):
        text = chiplog.dumps(chiplog.parse(OPL + "t=0 A0=44\nt=1 B0=32\nt=2 B0=12\nt=3 BD=31\n@end t=4\n"))
        self.assertRegex(text, r"t=1 B0=32 +# ch 1 A4 ")
        self.assertRegex(text, r"t=3 BD=31 +# hi-hat")
        self.assertEqual(text.count("#"), 3)

    def test_errors(self):
        self.assertTrue(chiplog.parse(OPL + "t=1 20=01\n@end t=1\n"))
        for text in ("", "#CHIPLOG 2\n", OPL, OPL + "t=1 20=01\n", OPL + "t=1 20=100\n@end t=1\n",
                     OPL + "t=1 100=1\n@end t=1\n", OPL + "t=1 2:20=1\n@end t=1\n", OPL + "t=1 20\n@end t=1\n",
                     OPL + "t=1\n@end t=1\n", OPL + "+1 20=1\n@end t=1\n", OPL + "t=2 20=1\n@end t=1\n",
                     OPL + "@what t=1\n@end t=1\n", OPL + "@end t=1\nt=1 20=1\n", OPL + "@loop t=0\n@loop t=0\n@end t=1\n",
                     OPL.replace("ym3812", "other") + "@end t=1\n", OPL.replace("1000", "0") + "@end t=1\n",
                     OPL.replace("clock", 'ends = "looped"\nclock') + "@end t=1\n",
                     OPL.replace("clock = 1000", "clock = [") + "@end t=1\n"):
            with self.assertRaises(chiplog.LogError, msg=text):
                chiplog.parse(text)


class Convert(unittest.TestCase):
    def test_log_and_back(self):
        data = make_log([
            (5, 0x20, 0, 0x01, 0x00),
            (6, 0x05, 1, 0x01, 0x02),              # Other port
            (7, 0x03, 0x02, 0, 0x81),              # 515 writes lost
            (9, 1, 0, 0, 0x80),                    # Time bits 32-55 = 1
            (9, 0x40, 0, 0x3F, 0x02),
            (10, 0, 0, 0, 0x82),
        ])
        log = chiplog.parse(chiplog.dumps(chiplogconv.from_log(data)))
        self.assertEqual(log.events, [
            ("w", 5, 0, 0x20, 1), ("via", 6, "sb+8"), ("w", 6, 0, 0x105, 1), ("lost", 7, 515),
            ("w", (1 << 32) + 9, 0, 0x40, 0x3F), ("end", (1 << 32) + 10)])
        self.assertEqual((log.header["chip"], log.header["sb_port"]), ("ymf262", "220"))
        self.assertEqual(log.header["recorded"], "2026-12-31T18:10:10")
        self.assertEqual(chiplogconv.to_log(log), (data, set()))

    def test_broken_log(self):
        """After a power cut the end record is missing."""
        data = make_log([(5, 0x20, 0, 0x01, 0)], stamp=0)
        log = chiplogconv.from_log(data)
        self.assertEqual((log.header["ends"], log.events[-1]), ("broken", ("end", 5)))
        self.assertNotIn("recorded", log.header)
        self.assertEqual(chiplogconv.to_log(log)[0], data)

    def test_vgm(self):
        writes = [(0, 0, 0x20, 1), (22050, 0, 0xA0, 0x44), (44100, 0, 0xB0, 0x32)]
        vgm, _ = opllog2vgm.make_vgm(writes, 44100, False, 0, 1, "Tune", "Game")
        log, ignored = chiplogconv.from_vgm(vgm)
        self.assertEqual(log.events, [("w", t, 0, r, v) for t, _, r, v in writes] + [("end", 88200)])
        self.assertEqual((log.header["title"], log.header["game_title"], ignored), ("Tune", "Game", 0))
        self.assertEqual(oplcompare.read_chiplog(chiplog.dumps(log).encode()), oplcompare.read_vgm(vgm))

    def test_vgm_loop_and_two_chips(self):
        body = bytes((0x5A, 0x20, 1, 0x61, 10, 0, 0xAA, 0x20, 2, 0x50, 0x9F, 0x61, 5, 0, 0x66))
        header = bytearray(0x80)
        header[:4] = b"Vgm "
        for offset, value in ((0x08, 0x151), (0x1C, 0x80 + 6 - 0x1C), (0x34, 0x4C), (0x50, 0x40000000 | 3000000)):
            struct.pack_into("<I", header, offset, value)
        log, ignored = chiplogconv.from_vgm(bytes(header) + body)
        self.assertEqual(log.events, [("w", 0, 0, 0x20, 1), ("loop", 10), ("w", 10, 1, 0x20, 2), ("end", 15)])
        self.assertEqual((log.chips, log.header["chip_clock"], log.header["ends"], ignored),
                         (["ym3812"] * 2, 3000000, "looped", 1))
        self.assertEqual(chiplog.parse(chiplog.dumps(log)), log)

    def test_command(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "OPL00001.LOG")
            path.write_bytes(make_log([(5, 0x20, 0, 0x01, 0), (6, 0, 0, 0, 0x82)]))
            for name, options in (("OPL00001.LOG", ()), ("OPL00001.chiplog", ("-o", str(Path(folder, "copy.LOG"))))):
                subprocess.run([sys.executable, str(TOOLS / "chiplogconv.py"), str(Path(folder, name)), *options],
                               check=True, capture_output=True)
            self.assertEqual(Path(folder, "copy.LOG").read_bytes(), path.read_bytes())


if __name__ == "__main__":
    unittest.main()
