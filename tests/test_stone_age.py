"""Checks of games/stone-age/make-pack.py on small made-up recordings."""
import importlib.util
import unittest
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "games" / "stone-age" / "make-pack.py"
spec = importlib.util.spec_from_file_location("stone_age_make_pack", FILE)
make_pack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(make_pack)
oplpack = make_pack.oplpack


def recording(pause):
    """The driver's setup, then after the pause two passes of a tune with 8 notes."""
    writes = [(1.0, 0x43, 0x10), (1.0, 0x63, 0xF4), (1.0, 0x64, 0x11), *((1.0, reg, 0) for reg in range(0xB0, 0xB6)),
              *[(1.0, 0xBD, 0x20)] * 5]
    for n in range(16):
        time = 1.0 + pause + n * 0.5
        writes += [(time, 0xB0, 0), (time, 0xA0, 20 + n % 8), (time, 0xB0, 0x31)]
    return writes


class MakePack(unittest.TestCase):
    def test_setup_close_to_the_first_row(self):
        near, far = (oplpack.cut(make_pack.separate_setup(recording(pause)), one_pass=4) for pause in (0.0001, 0.5))
        self.assertEqual([w[1:] for w in near[0]], [w[1:] for w in far[0]])
        self.assertAlmostEqual(near[0][-1][0], far[0][-1][0])
        for cut in near, far:
            self.assertEqual(cut[1], 4)                 # Only the instrument registers and BDh come before the loop
            self.assertAlmostEqual(cut[3], 4)

    def test_missing_start(self):
        with self.assertRaises(ValueError):
            make_pack.separate_setup(recording(0.5)[9:])


if __name__ == "__main__":
    unittest.main()
