import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
from gate import Finding, assess
from cli import DEMOS
from memory import Memory

class Gate(unittest.TestCase):
    def test_weak_drop_and_downgrade(self):
        v = assess(DEMOS["weak"])
        self.assertEqual(v.verdict, "DROP"); self.assertEqual(v.assessed_severity, "info")
    def test_strong_submit(self):
        mem = Memory(); f = DEMOS["strong"]
        v = assess(f, mem.top_duplicate(f.title + " " + f.description))
        self.assertEqual(v.verdict, "SUBMIT", v.reasons)
    def test_duplicate_hold(self):
        mem = Memory(); f = DEMOS["dup"]
        dup = mem.top_duplicate(f.title + " " + f.description)
        self.assertGreaterEqual(dup["similarity"], 0.80)
        self.assertEqual(assess(f, dup).verdict, "HOLD")
    def test_out_of_scope_drop(self):
        f = Finding("IDOR other user data", "x", "unauthorized other user private data poc curl reproduced", "high", in_scope=False)
        self.assertEqual(assess(f).verdict, "DROP")
    def test_publishable_key_not_private(self):
        f = Finding("API key exposed", "x", "publishable public key api key in frontend, poc screenshot", "critical")
        v = assess(f)
        self.assertFalse([q for q in v.questions if q.id == "credential"][0].passed)
    def test_seven_questions(self):
        self.assertEqual(len(assess(DEMOS["weak"]).questions), 7)
if __name__ == "__main__": unittest.main()
