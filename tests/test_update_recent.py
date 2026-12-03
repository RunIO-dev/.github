import importlib.util
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("update_recent", ROOT / "scripts/update_recent.py")
ur = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ur)


def repo(name, day, **extra):
    data = {"name": name, "private": False, "fork": False, "archived": False,
            "description": "d", "pushed_at": f"2026-11-{day:02d}T10:00:00Z"}
    data.update(extra)
    return data


README = "# x\n<!-- recent:start -->\nold\n<!-- recent:end -->\nend\n"


class Recent(unittest.TestCase):
    def test_newest_first_and_limited(self):
        rows = ur.recent([repo(f"r{i}", i + 1) for i in range(8)])
        self.assertEqual([r["name"] for r in rows], ["r7", "r6", "r5", "r4", "r3"])

    def test_private_fork_archived_and_dot_repos_never_listed(self):
        rows = ur.recent([
            repo("secret", 20, private=True), repo("copy", 20, fork=True),
            repo("old", 20, archived=True), repo(".github", 20), repo("unknown", 20, private=None),
            repo("php-0-to-hero", 2),
        ])
        self.assertEqual([r["name"] for r in rows], ["php-0-to-hero"])

    def test_bad_data_is_rejected(self):
        for data in ({"message": "API rate limit exceeded"}, [], [repo("x", 1, pushed_at="nope")]):
            with self.assertRaises(ur.DataError):
                ur.recent(data)

    def test_block_is_replaced_and_names_escaped(self):
        out = ur.replace_block(README, ur.recent([repo("a<b", 3)]))
        self.assertIn('<a href="https://github.com/RunIO-dev/a<b">a&lt;b</a> <sub>(3 Nov 2026)</sub>', out)
        self.assertTrue(out.startswith("# x\n<!-- recent:start -->\n<p>") and out.endswith("<!-- recent:end -->\nend\n"))

    def test_failure_leaves_readme_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            readme, bad = pathlib.Path(tmp) / "README.md", pathlib.Path(tmp) / "repos.json"
            readme.write_text(README)
            bad.write_text('{"message": "Bad credentials"}')
            self.assertEqual(ur.main(["x", str(readme), str(bad)]), 0)
            self.assertEqual(readme.read_text(), README)


if __name__ == "__main__":
    unittest.main(verbosity=1)
