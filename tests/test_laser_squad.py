"""Checks of games/laser-squad/make-tunes.py with a made-up game folder."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "games" / "laser-squad" / "make-tunes.py"
spec = importlib.util.spec_from_file_location("make_tunes", SCRIPT)
make_tunes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(make_tunes)


def etd(tracks=2, jump=None):
    """A tune file where the position table counts up, with a jump on the first line."""
    table = b"".join(bytes([n % tracks]) * 9 for n in range(256))
    lines = bytearray(tracks * 128)
    if jump is not None:
        lines[0:2] = bytes([jump, make_tunes.JUMP << 1])
    return b"No_Name" + bytes(461) + table + bytes(10) + bytes(lines)


class MakeTunes(unittest.TestCase):
    def test_start(self):
        old, new = etd(jump=5), make_tunes.start_at(etd(jump=5), 3)
        self.assertEqual(len(new), len(old))
        self.assertEqual(new[:468], old[:468])
        position = lambda data, n: data[468 + 9 * n:477 + 9 * n]  # noqa: E731
        for n in range(256):
            self.assertEqual(position(new, n), position(old, (n + 3) % 256))
        self.assertEqual(new[2782:2784], bytes([2, make_tunes.JUMP << 1]))
        self.assertEqual(new[2784:], old[2784:])

    def test_jump_before_the_start(self):
        self.assertEqual(make_tunes.start_at(etd(jump=0), 39)[2782], 256 - 39)

    def test_wrong_files(self):
        make_tunes.check(etd(), "GOOD")
        table = bytearray(etd())
        table[468] = 2
        for data in (b"", etd()[:-1], etd(300), bytes(table), b"\0" + etd()[1:]):
            with self.assertRaises(SystemExit):
                make_tunes.check(data, "BAD")

    def test_original_title_music(self):
        """After LSQTUNE.BAT was used, the original is in FRONTEND.ORG. Lower case names work."""
        with tempfile.TemporaryDirectory() as folder:
            game = Path(folder)
            (game / "frontend.etd").write_bytes(etd(3))
            self.assertEqual(make_tunes.tune(game, 1), etd(3))
            (game / "frontend.org").write_bytes(etd(4))
            self.assertEqual(make_tunes.tune(game, 1), etd(4))


if __name__ == "__main__":
    unittest.main()
