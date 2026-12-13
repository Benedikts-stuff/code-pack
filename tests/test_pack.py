"""Unit and end-to-end tests for pack.py.

Run from the repository root with::

    python -m unittest discover -s tests -t . -v
"""

from __future__ import annotations

import contextlib
import io
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Dict
from unittest import mock

import pack

# Fixture with single-child directory chains, so the content order does not
# depend on the order in which the filesystem lists directories.
EDGE_CASES = {
    "a/b/c/deep.py": "deep = True\n",
    "a/b/c/deep.md": "deep\n",
    "a/b/mid.rs": "fn main() {}\n",
    "a/top.go": "package main\n",
    "empty.py": "",
    "fence.md": "````\nfour backticks\n````\n",
    "noext": "no extension\n",
    "multi.tar.gz.txt": "multi dot\n",
}

EXPECTED_EDGE_CASES = """\
# Codebase: `edge_cases`

## Filetree

```text
edge_cases/
├── a
│   ├── b
│   │   ├── c
│   │   │   ├── deep.md
│   │   │   └── deep.py
│   │   └── mid.rs
│   └── top.go
├── empty.py
├── fence.md
├── multi.tar.gz.txt
└── noext
```

## Filecontent

### File: `empty.py`

````py

````

### File: `fence.md`

`````md
````
four backticks
````

`````

### File: `multi.tar.gz.txt`

````txt
multi dot

````

### File: `noext`

````text
no extension

````

### File: `a/top.go`

````go
package main

````

### File: `a/b/mid.rs`

````rs
fn main() {}

````

### File: `a/b/c/deep.md`

````md
deep

````

### File: `a/b/c/deep.py`

````py
deep = True

````
"""

NESTED_GITIGNORE = {
    ".gitignore": "*.log\nsecret/\n/rootonly.txt\nbuildout\n",
    "keep.py": "k = 1\n",
    "debug.log": "log\n",
    "rootonly.txt": "root only\n",
    "secret/s.py": "s = 1\n",
    "buildout/b.py": "b = 1\n",
    "pkg/.gitignore": "*.tmp\n!important.tmp\ngenerated.py\n",
    "pkg/mod.py": "m = 1\n",
    "pkg/generated.py": "g = 1\n",
    "pkg/a.tmp": "tmp\n",
    "pkg/important.tmp": "important\n",
    "pkg/rootonly.txt": "not anchored here\n",
    "pkg/deep/x.log": "x\n",
    "pkg/deep/generated.py": "deep generated\n",
    "pkg/deep/ok.py": "ok = 1\n",
    "selfignored/.gitignore": "*\n",
    "selfignored/inner.py": "i = 1\n",
    "partial/.gitignore": "*.py\n",
    "partial/a.py": "a = 1\n",
    "partial/b.md": "b\n",
}

EXPECTED_NESTED_GITIGNORE_TREE = """\
├── partial
│   └── b.md
├── pkg
│   ├── deep
│   │   └── ok.py
│   ├── important.tmp
│   ├── mod.py
│   └── rootonly.txt
├── selfignored
└── keep.py
"""


def write_tree(root: Path, files: Dict[str, str]) -> None:
    """Create ``files`` (relative path -> text content) below ``root``."""
    for rel_path, content in files.items():
        path = root / rel_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


class TempDirTestCase(unittest.TestCase):
    """Provides ``self.tmp``, a resolved temporary directory, and a clean cache."""

    def setUp(self) -> None:
        pack.load_gitignore.cache_clear()
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.addCleanup(pack.load_gitignore.cache_clear)
        self.tmp = Path(temp_dir.name).resolve()

    def make_fixture(self, name: str, files: Dict[str, str]) -> Path:
        root = self.tmp / name
        root.mkdir()
        write_tree(root, files)
        return root


class ParseExtensionsTest(unittest.TestCase):
    def test_none_and_empty_disable_the_filter(self) -> None:
        self.assertIsNone(pack.parse_extensions(None))
        self.assertIsNone(pack.parse_extensions([]))

    def test_normalises_case_and_leading_dot(self) -> None:
        self.assertEqual(
            pack.parse_extensions([".PY", "md", "TSX"]), {".py", ".md", ".tsx"}
        )


class ConstantsTest(unittest.TestCase):
    def test_ignore_dirs(self) -> None:
        self.assertEqual(
            pack.IGNORE_DIRS,
            {
                ".git",
                ".idea",
                ".vscode",
                "__pycache__",
                "venv",
                "env",
                "node_modules",
                "lib",
                "dist",
                "build",
                "out",
                "target",
                "data",
                "figures",
                "assets",
                "public",
                "docs",
                "logs",
            },
        )

    def test_ignore_exts(self) -> None:
        self.assertEqual(
            pack.IGNORE_EXTS,
            {
                ".pyc",
                ".pyo",
                ".pyd",
                ".so",
                ".dll",
                ".class",
                ".exe",
                ".png",
                ".jpg",
                ".jpeg",
                ".gif",
                ".pdf",
                ".zip",
                ".tar",
                ".gz",
                ".csv",
                ".tsv",
                ".jsonl",
                ".parquet",
                ".npy",
                ".npz",
                ".sqlite",
                ".db",
                ".lock",
                ".yaml",
                ".json",
            },
        )

    def test_limits(self) -> None:
        self.assertEqual(pack.OUTPUT_FILENAME, "packed.md")
        self.assertEqual(pack.MAX_FILE_SIZE_KB, 500)


class IsIgnoredTest(TempDirTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.base = self.make_fixture(
            "project",
            {
                ".env": "X=1\n",
                ".hidden/x.py": "pass\n",
                "packed.md": "old output\n",
                "src/packed.md": "nested output\n",
                "build/out.py": "pass\n",
                "src/build": "a file named like an ignored directory\n",
                "IMAGE.PNG": "not really a png\n",
                "data.json": "{}\n",
                "main.py": "pass\n",
                "Upper.PY": "X = 1\n",
                "notes.txt": "text\n",
            },
        )

    def ignored(self, rel_path: str, allowed_exts=None) -> bool:
        return pack.is_ignored(self.base / rel_path, self.base, allowed_exts)

    def test_dot_names_are_ignored(self) -> None:
        self.assertTrue(self.ignored(".env"))
        self.assertTrue(self.ignored(".hidden"))

    def test_broken_symlinks_and_special_files_are_ignored(self) -> None:
        os.symlink(self.base / "missing.py", self.base / "dangling.py")
        self.assertTrue(self.ignored("dangling.py"))
        if hasattr(os, "mkfifo"):
            os.mkfifo(self.base / "pipe.py")
            self.assertTrue(self.ignored("pipe.py"))

    def test_output_file_is_ignored_anywhere(self) -> None:
        self.assertTrue(self.ignored("packed.md"))
        self.assertTrue(self.ignored("src/packed.md"))

    def test_ignore_dirs_apply_to_directories_only(self) -> None:
        self.assertTrue(self.ignored("build"))
        self.assertFalse(self.ignored("src/build"))

    def test_ignore_exts_are_case_insensitive(self) -> None:
        self.assertTrue(self.ignored("IMAGE.PNG"))
        self.assertTrue(self.ignored("data.json"))
        self.assertFalse(self.ignored("main.py"))

    def test_whitelist_keeps_only_listed_extensions(self) -> None:
        allowed = {".py"}
        self.assertFalse(self.ignored("main.py", allowed))
        self.assertFalse(self.ignored("Upper.PY", allowed))
        self.assertTrue(self.ignored("notes.txt", allowed))
        self.assertFalse(self.ignored("src", allowed), "directories are not filtered")

    def test_builtin_ignore_exts_beat_the_whitelist(self) -> None:
        self.assertTrue(self.ignored("data.json", {".json"}))

    def test_empty_whitelist_excludes_every_file(self) -> None:
        self.assertTrue(self.ignored("main.py", set()))


class GitignoreTest(TempDirTestCase):
    def test_nested_gitignore_files(self) -> None:
        base = self.make_fixture("nested_gitignore", NESTED_GITIGNORE)
        self.assertEqual(pack.build_tree(base, base), EXPECTED_NESTED_GITIGNORE_TREE)

    def test_directory_patterns_match_directories_only(self) -> None:
        base = self.make_fixture(
            "project", {".gitignore": "out/\n", "out/a.py": "", "src/out": ""}
        )
        self.assertTrue(pack.is_ignored(base / "out", base))
        self.assertFalse(pack.is_ignored(base / "src/out", base))

    def test_gitignore_above_the_target_is_not_read(self) -> None:
        outer = self.make_fixture("outer", {".gitignore": "*.py\n", "proj/a.py": ""})
        base = outer / "proj"

        self.assertFalse(pack.is_ignored(base / "a.py", base))
        self.assertEqual(pack.build_tree(base, base), "└── a.py\n")


class BuildTreeTest(TempDirTestCase):
    def test_directories_first_then_case_insensitive_names(self) -> None:
        base = self.make_fixture(
            "project",
            {"b.py": "", "A.py": "", "zeta/z.py": "", "Core/c.py": "", "core.md": ""},
        )
        expected = (
            "├── Core\n"
            "│   └── c.py\n"
            "├── zeta\n"
            "│   └── z.py\n"
            "├── A.py\n"
            "├── b.py\n"
            "└── core.md\n"
        )
        self.assertEqual(pack.build_tree(base, base), expected)

    def test_whitelist_hides_files_but_keeps_directories(self) -> None:
        base = self.make_fixture("project", {"a.py": "", "b.md": "", "sub/c.md": ""})
        expected = "├── sub\n└── a.py\n"
        self.assertEqual(pack.build_tree(base, base, {".py"}), expected)


class CodeFenceTest(unittest.TestCase):
    def test_default_fence_has_four_backticks(self) -> None:
        self.assertEqual(pack.code_fence("x = 1\n"), "````")
        self.assertEqual(pack.code_fence("```py\ncode\n```\n"), "````")

    def test_fence_outgrows_backtick_runs_at_line_start(self) -> None:
        self.assertEqual(pack.code_fence("````\ncode\n````\n"), "`````")
        self.assertEqual(pack.code_fence("text\n   ``````md\n"), "```````")

    def test_inline_and_indented_backticks_do_not_count(self) -> None:
        self.assertEqual(pack.code_fence("a ````` b\n"), "````")
        self.assertEqual(pack.code_fence("    `````\n"), "````")


class PackCodebaseTest(TempDirTestCase):
    def test_edge_cases_end_to_end(self) -> None:
        base = self.make_fixture("edge_cases", EDGE_CASES)
        self.assertEqual(pack.pack_codebase(base), EXPECTED_EDGE_CASES)

    def test_undecodable_files_are_reported_and_skipped(self) -> None:
        base = self.make_fixture("project", {"ok.py": "ok = 1\n"})
        (base / "blob.bin").write_bytes(b"\xff\xfe\x00\x80binary")
        skipped = []

        markdown = pack.pack_codebase(base, on_skip=skipped.append)

        self.assertEqual(skipped, [Path("blob.bin")])
        self.assertIn("### File: `ok.py`", markdown)
        self.assertNotIn("### File: `blob.bin`", markdown)

    def test_broken_symlinks_are_skipped(self) -> None:
        base = self.make_fixture("project", {"ok.py": "ok = 1\n"})
        os.symlink(base / "missing.py", base / "dangling.py")

        markdown = pack.pack_codebase(base)

        self.assertNotIn("dangling.py", markdown)
        self.assertIn("### File: `ok.py`", markdown)

    def test_symlinked_directories_appear_in_the_tree_only(self) -> None:
        outside = self.make_fixture("outside", {"r.py": "r = 1\n"})
        base = self.make_fixture("project", {"ok.py": "ok = 1\n"})
        os.symlink(outside, base / "link", target_is_directory=True)

        self.assertEqual(
            pack.build_tree(base, base), "├── link\n│   └── r.py\n└── ok.py\n"
        )
        markdown = pack.pack_codebase(base)
        self.assertNotIn("### File: `link/r.py`", markdown)
        self.assertIn("### File: `ok.py`", markdown)

    def test_content_follows_the_walk_order_of_directories(self) -> None:
        base = self.make_fixture(
            "project", {"a/x.py": "", "b/y.py": "", "c/z.py": "", "top.py": ""}
        )
        real_walk = os.walk

        def reversed_walk(top, **kwargs):
            for root, dirs, files in real_walk(top, **kwargs):
                dirs.sort(reverse=True)
                yield root, dirs, files

        with mock.patch.object(pack.os, "walk", reversed_walk):
            markdown = pack.pack_codebase(base)

        headers = [line for line in markdown.splitlines() if line.startswith("### ")]
        self.assertEqual(
            headers,
            [
                "### File: `top.py`",
                "### File: `c/z.py`",
                "### File: `b/y.py`",
                "### File: `a/x.py`",
            ],
        )

    def test_file_at_the_size_limit_is_included(self) -> None:
        base = self.make_fixture(
            "project", {"exact.txt": "z" * (pack.MAX_FILE_SIZE_KB * 1024)}
        )
        markdown = pack.pack_codebase(base)
        self.assertIn("### File: `exact.txt`", markdown)
        self.assertNotIn("File omitted", markdown)

    def test_oversized_file_placeholder_names_the_file(self) -> None:
        base = self.make_fixture("project", {"big/large.txt": "x" * (600 * 1024)})

        markdown = pack.pack_codebase(base)

        self.assertIn(
            "### File: `big/large.txt`\n\n"
            "[File omitted: Exceeds size limit of 500KB (600.0 KB)]\n",
            markdown,
        )

    def test_ignore_rules_apply_before_the_size_limit(self) -> None:
        base = self.make_fixture(
            "project",
            {
                "large.csv": "y" * (520 * 1024),
                "large.txt": "x" * (600 * 1024),
                "small.py": "s = 1\n",
            },
        )

        self.assertNotIn("large.csv", pack.pack_codebase(base))
        filtered = pack.pack_codebase(base, {".py"})
        self.assertNotIn("File omitted", filtered)
        self.assertIn("### File: `small.py`", filtered)


class CopyToClipboardTest(unittest.TestCase):
    def copy_on(self, platform: str, run: mock.Mock) -> bool:
        with mock.patch.object(pack.sys, "platform", platform), mock.patch.object(
            pack.subprocess, "run", run
        ):
            return pack.copy_to_clipboard("text")

    def test_platform_commands(self) -> None:
        commands = {
            "darwin": "pbcopy",
            "linux": ["xclip", "-selection", "clipboard"],
            "win32": "clip",
        }
        for platform, command in commands.items():
            with self.subTest(platform=platform):
                run = mock.Mock()
                self.assertTrue(self.copy_on(platform, run))
                run.assert_called_once_with(
                    command, text=True, input="text", check=True
                )

    def test_unknown_platform_copies_nothing(self) -> None:
        run = mock.Mock()
        self.assertTrue(self.copy_on("sunos5", run))
        run.assert_not_called()

    def test_failure_is_reported(self) -> None:
        run = mock.Mock(side_effect=subprocess.CalledProcessError(1, "pbcopy"))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertFalse(self.copy_on("darwin", run))
        self.assertEqual(
            out.getvalue(),
            "Could not copy: Command 'pbcopy' returned non-zero exit status 1.\n",
        )


class BuildParserTest(unittest.TestCase):
    def test_description_and_help_texts(self) -> None:
        parser = pack.build_parser()
        actions = {action.dest: action for action in parser._actions}

        self.assertEqual(parser.description, "Pack codebase into a Markdown file")
        self.assertEqual(actions["dir"].help, "Target directory (default: current)")
        self.assertEqual(
            actions["ext"].help, "Filter by extensions (e.g., -e py md tsx)"
        )
        self.assertEqual(actions["ext"].option_strings, ["-e", "--ext"])

    def test_defaults(self) -> None:
        args = pack.build_parser().parse_args([])
        self.assertEqual(args.dir, ".")
        self.assertIsNone(args.ext)
        self.assertEqual(pack.build_parser().parse_args(["-e"]).ext, [])


class MainTest(TempDirTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.cwd = self.tmp / "cwd"
        self.cwd.mkdir()
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.cwd)

    def run_main(self, argv, copied: bool = True):
        out = io.StringIO()
        with mock.patch.object(
            pack, "copy_to_clipboard", return_value=copied
        ) as copy, contextlib.redirect_stdout(out):
            exit_code = pack.main(argv)
        return exit_code, out.getvalue(), copy

    def test_writes_output_and_copies_it(self) -> None:
        base = self.make_fixture("edge_cases", EDGE_CASES)

        exit_code, stdout, copy = self.run_main([str(base)])

        self.assertEqual(exit_code, 0)
        self.assertEqual(stdout, "Generating\nGenerated\nCopy to Clipboard\nSuccess\n")
        output = (self.cwd / pack.OUTPUT_FILENAME).read_text(encoding="utf-8")
        self.assertEqual(output, EXPECTED_EDGE_CASES)
        copy.assert_called_once_with(EXPECTED_EDGE_CASES)

    def test_extension_filter(self) -> None:
        base = self.make_fixture("edge_cases", EDGE_CASES)

        self.run_main([str(base), "-e", "GO", ".rs"])

        output = (self.cwd / pack.OUTPUT_FILENAME).read_text(encoding="utf-8")
        headers = [line for line in output.splitlines() if line.startswith("### ")]
        self.assertEqual(headers, ["### File: `a/top.go`", "### File: `a/b/mid.rs`"])

    def test_bare_extension_flag_disables_the_filter(self) -> None:
        base = self.make_fixture("edge_cases", EDGE_CASES)

        self.run_main([str(base), "-e"])

        output = (self.cwd / pack.OUTPUT_FILENAME).read_text(encoding="utf-8")
        self.assertEqual(output, EXPECTED_EDGE_CASES)

    def test_undecodable_file_is_reported_on_stdout(self) -> None:
        base = self.make_fixture("project", {"ok.py": "ok = 1\n"})
        (base / "blob.bin").write_bytes(b"\xff\xfe\x00\x80binary")

        exit_code, stdout, _ = self.run_main([str(base)])

        self.assertEqual(exit_code, 0)
        self.assertEqual(
            stdout,
            "Generating\nSkip blob.bin\nGenerated\nCopy to Clipboard\nSuccess\n",
        )

    def test_clipboard_failure_skips_success_message(self) -> None:
        base = self.make_fixture("edge_cases", EDGE_CASES)

        _, stdout, _ = self.run_main([str(base)], copied=False)

        self.assertEqual(stdout, "Generating\nGenerated\nCopy to Clipboard\n")

    def test_missing_directory(self) -> None:
        exit_code, stdout, copy = self.run_main(["does_not_exist"])

        self.assertEqual(exit_code, 1)
        self.assertEqual(
            stdout, "Generating\nDirectory 'does_not_exist' does not exist\n"
        )
        self.assertFalse((self.cwd / pack.OUTPUT_FILENAME).exists())
        copy.assert_not_called()

    def test_file_instead_of_directory(self) -> None:
        (self.cwd / "notes.txt").write_text("text\n", encoding="utf-8")

        exit_code, stdout, _ = self.run_main(["notes.txt"])

        self.assertEqual(exit_code, 1)
        self.assertEqual(stdout, "Generating\nDirectory 'notes.txt' does not exist\n")
        self.assertFalse((self.cwd / pack.OUTPUT_FILENAME).exists())


if __name__ == "__main__":
    unittest.main()
