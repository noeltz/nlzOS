"""Tests for the bounded read-only command runner."""

import subprocess
import unittest
from unittest.mock import patch

from install.evidence import CommandResult, run_read_only


class EvidenceTests(unittest.TestCase):
    @patch("install.evidence.subprocess.run")
    def test_result_and_execution_options(self, run):
        run.return_value = subprocess.CompletedProcess(("example",), 1, "output")
        self.assertEqual(run_read_only(("example",)), CommandResult(1, "output"))
        args, kwargs = run.call_args
        self.assertEqual(args, (("example",),))
        self.assertEqual(kwargs["timeout"], 15)
        self.assertFalse(kwargs["check"])
        self.assertEqual(kwargs["stdin"], subprocess.DEVNULL)
        self.assertEqual(kwargs["stderr"], subprocess.DEVNULL)
        self.assertEqual(kwargs["stdout"], subprocess.PIPE)
        self.assertTrue(kwargs["text"])
        self.assertEqual(kwargs["env"]["LC_ALL"], "C")
        self.assertEqual(kwargs["env"]["SYSTEMD_PAGER"], "cat")

    @patch("install.evidence.subprocess.run")
    def test_execution_failures_are_unknown(self, run):
        for error in (OSError(), subprocess.TimeoutExpired("example", 15), UnicodeError()):
            with self.subTest(error=error):
                run.side_effect = error
                self.assertIsNone(run_read_only(("example",)))


if __name__ == "__main__":
    unittest.main()
