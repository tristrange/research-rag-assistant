import os
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.classify_ci_changes import docs_only


class DocsOnlyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "user.name", "Test")
        self.write("docs/guide.md", "old")
        self.write("app.py", "old")
        self.base = self.commit()

    def git(self, *args: str) -> str:
        return subprocess.check_output(
            ["git", "-C", str(self.root), *args],
            text=True,
            env={**os.environ, "GIT_CONFIG_NOSYSTEM": "1"},
        ).strip()

    def write(self, name: str, content: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)

    def commit(self) -> str:
        self.git("add", "-A")
        self.git("commit", "-qm", "test")
        return self.git("rev-parse", "HEAD")

    def test_only_documentation(self) -> None:
        self.write("docs/guide.md", "new")
        self.write("docs/nested/space name.md", "text")
        self.assertTrue(docs_only(self.base, self.commit(), cwd=self.root))

    def test_mixed_change(self) -> None:
        self.write("docs/guide.md", "new")
        self.write("app.py", "new")
        self.assertFalse(docs_only(self.base, self.commit(), cwd=self.root))

    def test_rename_code_into_docs(self) -> None:
        self.git("mv", "app.py", "docs/app.md")
        self.assertFalse(docs_only(self.base, self.commit(), cwd=self.root))

    def test_non_markdown_doc_assets(self) -> None:
        self.write("docs/config.json", "{}")
        self.assertFalse(docs_only(self.base, self.commit(), cwd=self.root))

    def test_root_readme_is_packaging_input(self) -> None:
        self.write("README.md", "new")
        self.assertFalse(docs_only(self.base, self.commit(), cwd=self.root))

    def test_workflow_change_requires_checks(self) -> None:
        self.write(".github/workflows/ci.yml", "name: test")
        self.assertFalse(docs_only(self.base, self.commit(), cwd=self.root))

    def test_deleted_documentation(self) -> None:
        (self.root / "docs/guide.md").unlink()
        self.assertTrue(docs_only(self.base, self.commit(), cwd=self.root))

    def test_empty_or_unknown_range_requires_checks(self) -> None:
        for base in (self.base, "", "0" * 40, "a" * 40):
            with self.subTest(base=base):
                self.assertFalse(docs_only(base, self.base, cwd=self.root))

    def test_filename_with_newline_does_not_hide_code(self) -> None:
        self.write("docs/guide.md", "new")
        self.write("app\ncode.py", "new")
        self.assertFalse(docs_only(self.base, self.commit(), cwd=self.root))


if __name__ == "__main__":
    unittest.main()
