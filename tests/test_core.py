import io
import unittest
import zipfile

from repomind.core import archive_files, chunks_for, findings, normalize_files, rank, repo_identity
from repomind.demo import FILES

class CoreTests(unittest.TestCase):
    def test_repo_identity(self):
        self.assertEqual(repo_identity("https://github.com/acme/shop.git"),("acme","shop"))
    def test_repo_rejects_urls_and_traversal(self):
        for val in ["http://github.com/a/b","https://evil.com/a/b","a/..","https://github.com/a/b/tree/main","a/b?x=1"]:
            with self.subTest(val=val),self.assertRaises(ValueError):repo_identity(val)
    def test_zip_filters(self):
        b=io.BytesIO()
        with zipfile.ZipFile(b,"w") as z:
            z.writestr("repo/src/a.py","def hi(): return 1")
            z.writestr("repo/../escape.py","bad")
            z.writestr("repo/.env","token=123")
            z.writestr("repo/node_modules/b.js","bad")
            z.writestr("repo/secret.py","bad")
            z.writestr("repo/keys.py","api_key = '1234567890'")
        self.assertEqual([f["path"] for f in archive_files(b.getvalue(),True)],["src/a.py"])
    def test_bad_zip(self):
        with self.assertRaises(ValueError):archive_files(b"not a zip")
    def test_skip_large_secret_and_duplicate(self):
        f=normalize_files([{"path":"a.py","content":"pass"},{"path":"a.py","content":"other"},
                           {"path":"b.py","content":"x"*60001},{"path":"c.py","content":"token = 'ghp_12345678901234567890'"}])
        self.assertEqual(len(f),1)
    def test_chunk_source_line_integrity(self):
        for c in chunks_for(FILES):
            f=next(f for f in FILES if f["path"]==c["path"])
            self.assertEqual(c["content"],"\n".join(f["content"].splitlines()[c["start"]-1:c["end"]]))
    def test_retrieval_benchmark(self):
        chunks=chunks_for(FILES)
        for q,expected in [
            ("How does checkout work?","cartpilot/routes.py"),
            ("Why could average_price crash for empty items?","cartpilot/pricing.py"),
            ("How does verify_token authenticate?","cartpilot/auth.py"),
            ("Where is stock reserved?","cartpilot/inventory.py"),
            ("What does discount_percentage return?","cartpilot/pricing.py"),
            ("Which test checks total_price?","tests/test_pricing.py"),
        ]:
            with self.subTest(q=q):
                self.assertIn(expected,[c["path"] for c in rank(chunks,q)[:3]])
    def test_unrelated_question(self):
        self.assertEqual(rank(chunks_for(FILES),"quantum entanglement astronomy"),[])
    def test_scan_known_defects(self):
        found={(f["rule"], f["path"]) for f in findings(FILES)}
        self.assertTrue({("RM002","cartpilot/auth.py"),("RM010","cartpilot/pricing.py"),
            ("RM004","cartpilot/inventory.py"),("RM007","cartpilot/inventory.py")}.issubset(found))
    def test_all_rules(self):
        text="""import requests, subprocess
def f(x=[]):
    assert x
    eval('1')
    try: y=1/0
    except: pass
    requests.get('https://example.com')
    subprocess.run('ls',shell=True)
    return sum(x)/len(x)
"""
        result=findings([{"path":"a.py","content":text},{"path":"bad.py","content":"def nope(:"}])
        self.assertEqual({r["rule"] for r in result},{f"RM{i:03}" for i in range(1,11)})
    def test_healthy_code(self):
        self.assertEqual(findings([{"path":"a.py","content":"def add(a,b):\n    return a+b"}]),[])
    def test_tests_assert_not_flagged(self):
        self.assertFalse(any(r["rule"]=="RM008" for r in findings(FILES)))

if __name__=="__main__": unittest.main()
