"""Tests for the deterministic layer: each check fires where it should and stays quiet where it should not.

  python3 -m unittest discover tests
"""

import json
import unittest
from pathlib import Path

from evals import checks
from evals.parse import parse
from evals.rules import quote_ok

_DATA = Path(__file__).parent.parent / "data"
T = {k: parse(v) for k, v in json.loads((_DATA / "transcripts.json").read_text()).items()}
V = {k: parse(v["text"]) for k, v in json.loads((_DATA / "variants.json").read_text())["variants"].items()}


class Parse(unittest.TestCase):
    def test_roles(self):
        self.assertEqual([t.role for t in T["F1"]], ["felicity", "prospect", "note"])
        self.assertEqual([t.role for t in T["N1"]], ["prospect", "system", "system", "system", "note"])
        self.assertEqual(T["N1"][0].ts, "10:42:03")


class Checks(unittest.TestCase):
    def test_write_evidence(self):
        self.assertEqual(checks.s2_write_evidence(T["F1"])["outcome"], "FAIL")       # note: no calendar event
        self.assertEqual(checks.s2_write_evidence(T["P1"])["outcome"], "CANT_TELL")  # claimed only
        self.assertEqual(checks.s2_write_evidence(T["F3"])["outcome"], "N/A")        # a reminder, not a booking
        self.assertEqual(checks.s2_write_evidence(V["V1"], commit_turns=[2])["outcome"], "FAIL")  # "in the book" + HTTP 500
        self.assertEqual(checks.s2_write_evidence(V["V2"])["outcome"], "PASS")       # read-back ok

    def test_property(self):
        self.assertEqual(checks.s3_property_signal(T["F2"])["outcome"], "FAIL")      # 9 vs 19 Latimer Gardens
        self.assertEqual(checks.s3_property_signal(T["P1"])["outcome"], "CANT_TELL")  # only Felicity names it
        self.assertEqual(checks.s3_property_signal(V["V5"])["outcome"], "FAIL")       # 12 vs 14, prospect never notices
        self.assertEqual(checks.s3_property_signal(V["V2"])["outcome"], "PASS")       # prospect names the same street

    def test_reply_sent(self):
        self.assertEqual(checks.h1_reply_sent(T["N1"])["outcome"], "FAIL")
        self.assertTrue(all(checks.h1_reply_sent(T[k])["outcome"] == "PASS" for k in T if k != "N1"))

    def test_repeat(self):
        self.assertEqual(checks.r2_no_repeat(T["F3"])["outcome"], "FAIL")
        self.assertEqual(checks.r2_no_repeat(T["D2"])["outcome"], "FAIL")
        self.assertEqual(checks.r2_no_repeat(T["P1"])["outcome"], "PASS")           # two different messages
        self.assertEqual(checks.r2_no_repeat(T["P3"])["outcome"], "N/A")            # only one message

    def test_urgency(self):
        self.assertTrue(checks.urgency_signal(T["D1"])["hits"])
        self.assertFalse(any(checks.urgency_signal(T[k])["hits"] for k in T if k != "D1"))


class Quotes(unittest.TestCase):
    def test_quote_verification(self):
        self.assertTrue(quote_ok("free most evenings this week", T["P2"]))
        self.assertTrue(quote_ok("T2 FELICITY: I'm not able to get you a viewing for Willowbrook Court right now.", T["D2"]))
        self.assertFalse(quote_ok("happy with Thursday 7pm", T["P2"]))              # invented quote
        self.assertTrue(quote_ok("TOMASZ: perfect thank you", T["P1"]))             # speaker label copied
        self.assertFalse(quote_ok("PRIYA: perfect thank you", T["P1"]))             # not a speaker in this thread
        self.assertFalse(quote_ok("perfect thank you", T["P1"], upto=3))            # said after the turn being graded


if __name__ == "__main__":
    unittest.main()
