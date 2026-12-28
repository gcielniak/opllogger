"""Checks of games/prince-of-persia/pop2vgm.py on made-up game files."""
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "games" / "prince-of-persia"))
import pop2vgm  # noqa: E402

# A0, B0, C0, operator 1 (20 40 60 80 E0), operator 2, drum number, 2 unused
INSTRUMENT = bytes((0, 0, 0x06, 1, 0x10, 3, 4, 5, 6, 0x20, 8, 9, 2, 0, 0, 0))
INSTRUMENTS = b"\1" + INSTRUMENT


def make_dat(resources):
    body, table = bytearray(6), bytearray(struct.pack("<H", len(resources)))
    for rid, data in resources.items():
        table += struct.pack("<HIH", rid, len(body), len(data))
        body += bytes([0xFF - sum(data) & 0xFF]) + data
    struct.pack_into("<IH", body, 0, len(body), len(table))
    return bytes(body + table)


def make_midi(tempo, ticks=480):
    """One note of the given length, 480 ticks per beat."""
    length = bytes((0x80 | ticks >> 7, ticks & 0x7F))
    track = (b"\0\xFF\x51\3" + tempo.to_bytes(3, "big") + b"\0\x90\x3C\x40"
             + length + b"\x80\x3C\0" + b"\0\xFF\x2F\0")
    return b"MThd" + struct.pack(">IHHH", 6, 0, 1, 480) + b"MTrk" + struct.pack(">I", len(track)) + track


class Pop2Vgm(unittest.TestCase):
    def test_note_writes(self):
        writes, _ = pop2vgm.render(make_midi(500000), INSTRUMENTS)
        first = next(i for i, w in enumerate(writes) if w[1] == 0xC0)
        # Velocity 64 plays the levels as stored. Middle C: note 60 - 31 = 29, block 2, semitone 5
        self.assertEqual([w[1:] for w in writes[first:first + 13]], [
            (0xC0, 0x06),
            (0x20, 1), (0x40, 0x10), (0x60, 3), (0x80, 4), (0xE0, 5),
            (0x23, 6), (0x43, 0x20), (0x63, 8), (0x83, 9), (0xE3, 2),
            (0xA0, 0xAB), (0xB0, 0x20 | 2 << 2 | 2)])
        self.assertEqual(writes[first + 13][1:], (0xB0, 2 << 2 | 2))

    def test_tempo_bug(self):
        """750000 (0B 71 B0) plays as 766065 (0B B0 71)."""
        midi = make_midi(750000, 9600)
        _, game = pop2vgm.render(midi, INSTRUMENTS)
        _, true = pop2vgm.render(midi, INSTRUMENTS, true_tempo=True)
        self.assertAlmostEqual(true / 240, 20 * 0.750, delta=0.02)
        self.assertAlmostEqual(game / 240, 20 * 0.766065, delta=0.02)

    def test_game_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            midi = make_midi(500000)
            Path(folder, "prince.dat").write_bytes(make_dat({1: INSTRUMENTS}))
            Path(folder, "MIDISND1.DAT").write_bytes(make_dat({10024: b"\2" + midi}))
            Path(folder, "MIDISND2.DAT").write_bytes(make_dat({10054: b"\2" + midi}))
            instruments, tunes = pop2vgm.load_game(folder)
        self.assertEqual(instruments, INSTRUMENTS)
        self.assertEqual(tunes, {24: midi, 54: midi})
        writes, ticks = pop2vgm.render(tunes[54], instruments)
        vgm = pop2vgm.make_vgm(writes, ticks, "main theme")
        self.assertEqual(vgm[:4], b"Vgm ")
        self.assertEqual(struct.unpack_from("<I", vgm, 4)[0], len(vgm) - 4)

    def test_damaged_dat(self):
        data = bytearray(make_dat({1: INSTRUMENTS}))
        data[8] ^= 1
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "PRINCE.DAT")
            path.write_bytes(data)
            with self.assertRaises(pop2vgm.PopError):
                pop2vgm.read_dat(path)


if __name__ == "__main__":
    unittest.main()
