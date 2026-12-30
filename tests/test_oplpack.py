"""Checks of tools/oplpack.py on small made-up recordings."""
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import oplcompare  # noqa: E402
import oplpack  # noqa: E402

INTRO = [11, 12, 13]
LOOP = [20, 30, 20, 40, 20, 30, 20, 50, 60, 70, 65, 55, 45]      # A part repeats inside the loop


def play(pitches, start=5.0, silent=()):
    """A driver that loads an instrument only when it changes, with one note every half second."""
    writes, loaded = [(0.0, 0x01, 0x20), (0.0, 0xB0, 0x20), (0.0, 0xB0, 0)], None
    for i, pitch in enumerate(pitches):
        time, instrument = start + i * 0.5, 0x3F if pitch in silent else pitch % 3
        if instrument != loaded:
            writes += [(time, 0x43, instrument), (time, 0x63, 0xF4)]
            loaded = instrument
        writes += [(time, 0xB0, 0), (time, 0xA0, pitch), (time, 0xB0, 0x31)]
    return writes


def unroll(cut, passes):
    writes, loop_at, loop_time, end = cut
    result = list(writes)
    for n in range(1, passes):
        result += [(time + n * (end - loop_time), reg, value) for time, reg, value in writes[loop_at:]]
    return oplcompare.notes(result)


class Cut(unittest.TestCase):
    def check(self, recording, intro, loop, until=1e9):
        cut = oplpack.cut(recording)
        self.assertAlmostEqual(cut[2], intro)
        self.assertAlmostEqual(cut[3] - cut[2], loop)
        expected = [(t - 5.0, note) for t, note in oplcompare.notes(recording) if t < until]
        for (t1, n1), (t2, n2) in zip(expected, unroll(cut, 4)):
            self.assertAlmostEqual(t1, t2)
            self.assertEqual(n1, n2)

    def test_loop_after_an_intro(self):
        self.check(play(INTRO + LOOP * 3), 1.5, 6.5)

    def test_loop_from_the_start(self):
        self.check(play(LOOP * 3), 0, 6.5)

    def test_channel_that_starts_late(self):
        # The second channel is still in its first state when the loop starts
        writes = play(LOOP * 3)
        for n in range(3):
            time = 5.0 + n * 6.5 + 4
            writes += [(time, 0x44, 5), (time, 0x64, 0xF4), (time, 0xB1, 0), (time, 0xA1, 9), (time, 0xB1, 0x31)]
        self.check(sorted(writes, key=lambda w: w[0]), 0, 6.5)

    def test_fade_at_the_end(self):
        writes = play(INTRO + LOOP * 3)
        end = writes[-1][0]
        self.check([w if w[0] < end - 1 or w[1] != 0x43 else (w[0], 0x43, 0x30) for w in writes], 1.5, 6.5,
                   until=end - 1)

    def test_given_pass(self):
        """The loop goes to the first note, and the channel that starts late keeps its state there."""
        writes = play(LOOP * 2)
        for n in range(2):
            time = 5.0 + n * 6.5 + 4
            writes += [(time, 0x44, 5), (time, 0x64, 0xF4), (time, 0xB1, 0), (time, 0xA1, 9), (time, 0xB1, 0x31)]
        writes.sort(key=lambda w: w[0])
        cut = oplpack.cut(writes, one_pass=6.51)
        self.assertEqual(cut[2], 0)
        self.assertAlmostEqual(cut[3], 6.5)
        expected = [note for _, note in oplcompare.notes(writes)]
        self.assertEqual([note for _, note in unroll(cut, 2)][:len(expected)], expected)
        with self.assertRaises(ValueError):
            oplpack.cut(writes, one_pass=6.8)

    def test_no_loop(self):
        writes, loop_at, _, end = oplpack.cut(play(INTRO + LOOP), tail=2)
        self.assertIsNone(loop_at)
        self.assertAlmostEqual(end, 15 * 0.5 + 2)

    def test_tune_that_ends_in_silence(self):
        writes, loop_at, _, end = oplpack.cut(play(INTRO + [99] * 60, silent=[99]))
        self.assertIsNone(loop_at)
        self.assertAlmostEqual(end, 1.5 + oplpack.QUIET)

    def test_other_recording_gives_the_same_writes(self):
        first, second = (oplpack.cut(play(INTRO + LOOP * n, start))[0] for n, start in ((3, 5.0), (4, 8.0)))
        self.assertEqual([w[1:] for w in first], [w[1:] for w in second])


class File(unittest.TestCase):
    def test_header_and_tags(self):
        cut = oplpack.cut(play(INTRO + LOOP * 3))
        data = oplpack.make_vgm(*cut, {"title": "Tune", "game": "Game"})
        size, gd3, samples, loop, loop_samples = (struct.unpack_from("<I", data, p)[0]
                                                  for p in (0x04, 0x14, 0x18, 0x1C, 0x20))
        self.assertEqual(size + 4, len(data))
        self.assertEqual(data[0x14 + gd3:0x18 + gd3], b"Gd3 ")
        self.assertIn("Tune\0\0Game\0".encode("utf-16-le"), data)
        self.assertEqual((samples, loop_samples), (round(8 * 44100), round(6.5 * 44100)))
        # The part from the loop on must hold the same writes as the list
        writes = oplcompare.read_vgm(data)
        self.assertEqual([w[1:] for w in writes], [w[1:] for w in cut[0]])
        rest = data[:0x34] + struct.pack("<I", 0x1C + loop - 0x34) + data[0x38:]
        self.assertEqual([w[1:] for w in oplcompare.read_vgm(rest)], [w[1:] for w in cut[0][cut[1]:]])

    def test_pack_reads_and_writes_files(self):
        with tempfile.TemporaryDirectory() as folder:
            source, output = Path(folder, "a.vgm"), Path(folder, "b.vgz")
            source.write_bytes(oplpack.make_vgm(play(INTRO + LOOP * 3), None, None, 30.0, {}))
            _, loop, length = oplpack.pack(source, output, {})
            self.assertAlmostEqual(loop, 6.5, 3)
            self.assertAlmostEqual(length, 8, 3)
            self.assertEqual(output.read_bytes()[:2], b"\x1f\x8b")


if __name__ == "__main__":
    unittest.main()
