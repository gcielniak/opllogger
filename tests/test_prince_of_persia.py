"""Checks of make-tunes.py and make-pack.py in games/prince-of-persia with made-up files."""
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent / "games" / "prince-of-persia"
sys.path[:0] = [str(FOLDER), str(Path(__file__).resolve().parent)]
import pop2vgm  # noqa: E402
from test_pop2vgm import make_dat  # noqa: E402


def load(name):
    spec = importlib.util.spec_from_file_location("pop_" + name.replace("-", "_"), FOLDER / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


make_tunes, make_pack = load("make-tunes"), load("make-pack")


class MakeTunes(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.game = Path(temporary.name)
        tunes = {10000 + n: bytes([2, n]) * n for n in pop2vgm.NAMES}
        self.first = {n: tune for n, tune in tunes.items() if n < 10050}
        self.second = {n: tune for n, tune in tunes.items() if n >= 10050}
        (self.game / "midisnd1.dat").write_bytes(make_dat(self.first))
        (self.game / "MIDISND2.DAT").write_bytes(make_dat(self.second))

    def check(self):
        files = make_tunes.make_tunes(self.game)
        self.assertEqual(sorted(files), sorted(pop2vgm.NAMES))
        for number, data in files.items():
            path = self.game / "result"
            path.write_bytes(data)
            expected = dict(self.second)
            expected[10054] = {**self.first, **self.second}[10000 + number]
            self.assertEqual(pop2vgm.read_dat(path), expected)      # This checks the checksums as well

    def test_only_the_main_theme_changes(self):
        self.check()

    def test_original_is_used_after_a_swap(self):
        original = self.game / "MIDISND2.DAT"
        original.rename(self.game / "MIDISND2.ORG")
        original.write_bytes(make_dat({**self.second, 10054: b"\2other"}))
        self.check()

    def test_missing_tune(self):
        del self.first[10024]
        (self.game / "midisnd1.dat").write_bytes(make_dat(self.first))
        with self.assertRaisesRegex(pop2vgm.PopError, "no tune 24"):
            make_tunes.make_tunes(self.game)


BEGIN = [(0x01, 0), (0xBD, 0), (0x01, 0x20)]
CLEAR = [(base + n, 0) for n in range(9) for base in (0xA0, 0xB0)]


def tune(start, pitches):
    writes = [(start, *w) for w in CLEAR]
    for n, pitch in enumerate(pitches):
        time = start + 0.01 + n * 0.5
        writes += [(time, 0x63, 0xF4), (time, 0xA0, pitch), (time, 0xB0, 0x31), (time + 0.4, 0xB0, 0x11)]
    return writes + [(start + len(pitches) * 0.5, *w) for w in CLEAR]


class MakePack(unittest.TestCase):
    def test_cut(self):
        """Only the first tune is kept, whole although it repeats, without what DOSBox adds."""
        writes = [(0.0, 0x68, 224)] + [(1.0, *w) for w in BEGIN] + tune(2.0, [1, 2, 3, 4] * 12)
        result, loop_at, _, end = make_pack.cut(writes + tune(40.0, [9, 8]))
        self.assertIsNone(loop_at)
        self.assertAlmostEqual(end, 24 - 0.01 + make_pack.TAIL)
        self.assertEqual([value for _, reg, value in result if reg == 0xA0], [1, 2, 3, 4] * 12 + [0])
        self.assertNotIn(0x68, [reg for _, reg, _ in result])

    def test_cut_off_recording(self):
        with self.assertRaisesRegex(ValueError, "end of the tune"):
            make_pack.cut(tune(2.0, [1, 2, 3])[:-1])


if __name__ == "__main__":
    unittest.main()
