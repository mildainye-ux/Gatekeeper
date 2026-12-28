import re, sys, unittest
from pathlib import Path
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

class NoKeys(unittest.TestCase):
    def test_no_authorization_header(self):
        for p in ROOT.glob("*.py"):
            src = p.read_text()
            self.assertNotRegex(src, r'add_header\(\s*["\']Authorization', p.name)
            self.assertNotRegex(src, r'["\']Authorization["\']\s*:', p.name)
    def test_no_provider_key_env(self):
        for p in ROOT.glob("*.py"):
            src = p.read_text()
            for var in ("PINECONE_API_KEY", "BOX_API_KEY", "BOX_ACCESS_TOKEN", "OPENAI_API_KEY"):
                self.assertNotIn(var, src, f"{var} in {p.name}")
    def test_no_hardcoded_secrets(self):
        for p in list(ROOT.glob("*.py")) + list((ROOT / "seed").glob("*.json")):
            self.assertNotRegex(p.read_text(), r'(sk-[A-Za-z0-9]{20,}|pcsk_[A-Za-z0-9]+)', p.name)
    def test_status_asserts_zero_key(self):
        import connectors
        s = connectors.status()
        self.assertFalse(s["authorization_header_sent"]); self.assertFalse(s["provider_keys_on_machine"])
if __name__ == "__main__": unittest.main()
