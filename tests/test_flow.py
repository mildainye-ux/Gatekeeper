import json, os, sys, tempfile, unittest
from pathlib import Path
os.environ["MOCK"] = "1"
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

class Flow(unittest.TestCase):
    def test_seed_30_synthetic(self):
        data = json.loads((ROOT / "seed/findings.json").read_text())
        self.assertEqual(len(data), 30)
        self.assertTrue(all("example" in d["target"] for d in data))
    def test_archive_mock_files_bundle(self):
        import archive as arch
        with tempfile.TemporaryDirectory() as td:
            arch.LOCAL = Path(td)
            out = arch.Archive().file_bundle({"verdict": {"verdict": "SUBMIT"}, "finding": {"title": "x"}})
            self.assertEqual(out["mode"], "local-mock")
            self.assertTrue(Path(out["link"]).exists())
    def test_memory_mock_search(self):
        from memory import Memory
        hits = Memory().search("IDOR invoice download other user billing PDF")
        self.assertTrue(hits and hits[0]["source"] == "local-mock")
if __name__ == "__main__": unittest.main()
