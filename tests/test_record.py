"""Checks of the parts of dosbox/record.py that need no DOSBox."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "dosbox"))
import record  # noqa: E402


class Steps(unittest.TestCase):
    def test_steps(self):
        self.assertEqual(record.parse_steps("wait 2.5, start,key Return, stop"),
                         [("wait", 2.5), ("start", ""), ("key", "Return"), ("stop", "")])

    def test_wrong_steps(self):
        for text in ("wait 5", "stop, start", "start, stop, start", "start, wait, stop", "start, jump 3, stop",
                     "start 3, stop"):
            with self.assertRaises(ValueError, msg=text):
                record.parse_steps(text)

    def test_hotkey_is_free(self):
        """The recording hotkey must not be a second use of a DOSBox function."""
        handlers = [line for line in record.MAPPER.read_text().splitlines() if line.startswith("hand_")]
        self.assertEqual(handlers, ['hand_caprawopl "key 293 mod1"'])


if __name__ == "__main__":
    unittest.main()
