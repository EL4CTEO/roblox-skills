"""Regression tests for the skill validator."""

import io
from importlib.util import find_spec
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from scripts import validate


class ValidatorTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.skills = self.root / "skills"
        self.skills.mkdir()
        for mocked in (
            patch.multiple(validate, ROOT=self.root, SKILLS=self.skills),
            patch.object(validate, "check_agents"),
        ):
            mocked.start()
            self.addCleanup(mocked.stop)

    def run_validator(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            patch.object(sys, "argv", ["validate.py", "--no-luau", *args]),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            try:
                status = validate.main()
            except SystemExit as exc:
                status = exc.code
        return status, stdout.getvalue(), stderr.getvalue()

    def add_skill(self, name="example", description="Use when testing.", extra=""):
        directory = self.skills / name
        directory.mkdir()
        (directory / "SKILL.md").write_text(
            f"---\nname: {name}\ndescription: {description}\n{extra}---\n\n# Example\n",
            encoding="utf-8",
        )

    def test_metadata_maps(self):
        for name, metadata in (
            ("nested", 'metadata:\n  author: example-org\n  version: "1.0"\n'),
            ("inline", 'metadata: {author: example-org, version: "1.0"}\n'),
        ):
            self.add_skill(name=name, extra=metadata)
            with self.subTest(name=name):
                status, out, err = self.run_validator(name)
                self.assertEqual(status, 0, out + err)

    @unittest.skipUnless(find_spec("yaml"), "requires optional PyYAML")
    def test_invalid_metadata_still_fails(self):
        for name, metadata, error in (
            ("scalar", "metadata: example-org\n", "'metadata' must be a YAML mapping"),
            ("malformed", 'metadata: {author: example-org\n', "frontmatter is not valid YAML"),
        ):
            self.add_skill(name=name, extra=metadata)
            with self.subTest(name=name):
                status, out, _ = self.run_validator(name)
                self.assertEqual(status, 1)
                self.assertIn(error, out)

    def test_unquoted_colon_in_description_still_fails(self):
        self.add_skill(description="Use when testing: more text.")
        status, out, _ = self.run_validator()
        self.assertEqual(status, 1)
        self.assertIn("unquoted ': ' in 'description'", out)

    def test_unknown_skill_only(self):
        self.add_skill()
        status, _, err = self.run_validator("missing-skill")
        self.assertEqual(status, 2)
        self.assertIn("unknown skill name(s): missing-skill", err)

    def test_mixed_known_and_unknown_names(self):
        self.add_skill()
        status, out, err = self.run_validator("example", "missing-skill")
        self.assertEqual(status, 2)
        self.assertIn("unknown skill name(s): missing-skill", err)
        self.assertNotIn("1 skills", out)

    def test_known_selection_and_default_scan(self):
        self.add_skill()
        self.add_skill("other")
        for args, count in ((("example",), 1), ((), 2)):
            with self.subTest(args=args):
                status, out, err = self.run_validator(*args)
                self.assertEqual(status, 0, out + err)
                self.assertIn(f"{count} skills", out)
