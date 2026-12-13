# Codebase: `code-pack`

## Filetree

```text
code-pack/
├── examples
├── tests
│   ├── __init__.py
│   └── test_pack.py
├── pack.py
└── README.md
```

## Filecontent

### File: `README.md`

``````md
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/banner-dark.svg">
    <img src=".github/assets/banner-light.svg" alt="code-pack — Pack any codebase into one Markdown file for LLMs" width="100%">
  </picture>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.9+">
  <img src="https://img.shields.io/badge/pathspec-gitignore%20matching-0E7C86?style=flat-square" alt="pathspec gitignore matching">
  <img src="https://img.shields.io/badge/clipboard-pbcopy%20%C2%B7%20xclip%20%C2%B7%20clip-6B7280?style=flat-square" alt="clipboard pbcopy · xclip · clip">
  <img src="https://img.shields.io/badge/license-MIT-blue?style=flat-square" alt="license MIT">
</p>

<p align="center"><b>One command turns a repository into a single, LLM-ready Markdown file and puts it on your clipboard.</b></p>

Pasting a project into a chat-based LLM file by file is slow, and it drags in lockfiles, build output and binaries. code-pack walks a directory, applies every nested `.gitignore` plus built-in ignore lists, and writes an ASCII file tree followed by each file's contents in fenced code blocks. The result is saved as `packed.md` and copied to the clipboard (pbcopy, xclip or clip).

<p align="center"><img src=".github/assets/demo.png" alt="Terminal running pack -e py md next to the beginning of the generated packed.md" width="85%"></p>
<p align="center"><i>Packing this repository with <code>pack -e py md</code>; the full output is in <a href="examples/packed.md">examples/packed.md</a>.</i></p>

## Highlights

- **`.gitignore`-aware at every level**: each `.gitignore` from a file's directory up to the target root is applied with [pathspec](https://github.com/cpburnz/python-pathspec), including negations within a file (`!important.tmp`) and anchored patterns (`/rootonly.txt`).
- **Sensible defaults**: dotfiles and dot-directories (`.env`, `.git`, `.venv`) are never packed, nor are 18 directory names (`node_modules`, `build`, `dist`, `venv`, ...) and 26 binary, data and lockfile extensions (images, archives, `.csv`, `.parquet`, `.lock`, `.json`, `.yaml`, ...). Files over 500 KB are replaced by a one-line placeholder.
- **Extension whitelist**: `pack -e py md tsx` keeps only those file types (case-insensitive, leading dot optional).
- **Markdown that stays valid**: every file sits in a code fence labelled with its extension, and the fence grows whenever a file contains backtick fences of its own, so packed Markdown files cannot break the document.
- **Two ways to install**: `pip install .` provides a `pack` command; alternatively, build a standalone binary with PyInstaller.

## Quickstart

Install the `pack` command into a virtual environment and pack a project:

```bash
git clone https://github.com/Benedikts-stuff/code-pack.git
cd code-pack
python3 -m venv .venv && source .venv/bin/activate
pip install .
pack path/to/project -e py md
```

Or run the script directly, without installing it:

```bash
pip install pathspec
python pack.py path/to/project -e py md
```

| Command | What it packs |
| --- | --- |
| `pack` | the current directory |
| `pack path/to/project` | another directory |
| `pack -e py md tsx` | only `.py`, `.md` and `.tsx` files |

The result is written to `packed.md` in the **current** directory (an existing one is overwritten) and copied to the clipboard. Built-in ignores take precedence over `-e`, so `pack -e json` packs no JSON files. On Linux the clipboard needs `xclip`; on Windows, the paths in the file headers use backslashes.

Run the tests from the repository root:

```bash
python -m unittest discover -s tests -t . -v
```

### Standalone binary (PyInstaller)

```bash
pip install pyinstaller
pyinstaller --onefile pack.py --name pack
sudo mv dist/pack /usr/local/bin/
```

On Windows, add the `dist` folder to the `PATH` environment variable instead of moving the binary.

## How it works

```mermaid
flowchart LR
    A["pack dir -e ext"] --> B["Resolve target directory"]
    B --> C["File tree<br/>(dirs first, A-Z)"]
    B --> D["Walk files<br/>(os.walk, prune ignored dirs)"]
    D --> F
    subgraph F["is_ignored()"]
        direction TB
        F1["dot names, packed.md"] --> F2["IGNORE_DIRS,<br/>broken symlinks"]
        F2 --> F3["IGNORE_EXTS,<br/>-e whitelist"]
        F3 --> F4[".gitignore chain<br/>up to the root"]
    end
    F --> G{"over 500 KB?"}
    G -- yes --> H["Placeholder"]
    G -- no --> I["Read as UTF-8<br/>(skip binary)"]
    C --> J["Assemble Markdown"]
    H --> J
    I --> J
    J --> K["Write ./packed.md"]
    K --> L["Copy to clipboard"]
```

Everything lives in [`pack.py`](pack.py). The same `is_ignored()` check decides what appears in the tree and in the file contents. `pack_codebase()` returns the Markdown as a string, while `main()` handles the target check, the output file and the clipboard. Files that are not valid UTF-8 are reported as `Skip <path>` and left out.

**Limitations**

- The built-in directory list also skips `lib/`, `public/`, `docs/`, `assets/`, `data/`, `out/` and `target/`, even when they contain source code.
- Only `.gitignore` files inside the target directory are read; parent directories, `.git/info/exclude` and global excludes are not.
- A negation (`!pattern`) only re-includes files excluded by the same `.gitignore`; unlike git, it cannot override a pattern from a parent directory's `.gitignore`.
- Dotfiles are skipped, but secrets stored in regular files are packed like any other file.
- The file contents follow the directory walk (files sorted, subdirectories in filesystem order), so their order can differ from the tree.
- The tree follows symlinked directories, the file contents do not.

## Output format

A trimmed excerpt of [examples/packed.md](examples/packed.md) (`…` marks omitted lines):

`````markdown
# Codebase: `code-pack`

## Filetree

```text
code-pack/
├── examples
├── tests
│   ├── __init__.py
│   └── test_pack.py
├── pack.py
└── README.md
```

## Filecontent

…

### File: `pack.py`

````py
"""Pack a code directory into a single Markdown file for chat-based LLMs.
…
````
`````

## Project structure

```text
code-pack/
├── pack.py                     # CLI and library: filters, tree, packing, clipboard
├── tests/test_pack.py          # unittest suite (filters, .gitignore, tree, fences, CLI)
├── examples/packed.md          # output of `python pack.py . -e py md` on this repository
├── pyproject.toml              # package metadata and the `pack` console script
├── .github/workflows/tests.yml # CI: Ubuntu (Python 3.9/3.11/3.13), macOS (3.11/3.13)
└── LICENSE
```

## Background

A personal utility written in May and June 2026 to paste whole projects into chat-based LLMs with a single command, later packaged with tests, CI and a `pip`-installable entry point.

## License

Released under the MIT license — see [LICENSE](LICENSE).

<p align="center"><sub>Built by <a href="https://github.com/Benedikts-stuff">Benedikt Engel</a></sub></p>

``````

### File: `pack.py`

````py
"""Pack a code directory into a single Markdown file for chat-based LLMs.

The output starts with an ASCII file tree of the target directory, followed by
the contents of every included file in a fenced code block. Files are filtered
by built-in ignore lists, an optional extension whitelist, a size limit and
every ``.gitignore`` between a file and the target directory. The result is
written to ``packed.md`` in the current working directory and copied to the
clipboard.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path
from typing import Callable, Optional, Sequence

import pathspec

#: Name of the generated file. Files with this name are never packed.
OUTPUT_FILENAME = "packed.md"

#: Files larger than this (in KiB) are replaced by a placeholder.
MAX_FILE_SIZE_KB = 500

#: Directory names that are never descended into.
IGNORE_DIRS = frozenset(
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
    }
)

#: File extensions (lowercase, with leading dot) that are never packed.
IGNORE_EXTS = frozenset(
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
    }
)

#: Shortest backtick fence around file contents.
MIN_FENCE_LENGTH = 4

# A line that could close a backtick fence: up to three spaces, then backticks.
_FENCE_LINE = re.compile(r"^ {0,3}(`+)", re.MULTILINE)

# Glyphs of the ASCII file tree.
TREE_BRANCH = "├── "
TREE_LAST = "└── "
TREE_PIPE = "│   "
TREE_SPACE = "    "


@lru_cache(maxsize=None)
def load_gitignore(dir_path: Path) -> Optional[pathspec.PathSpec]:
    """Return the parsed ``.gitignore`` of ``dir_path``, or ``None`` if it has none.

    Results are cached per directory for the lifetime of the process.
    """
    gitignore_path = dir_path / ".gitignore"
    if gitignore_path.is_file():
        with open(gitignore_path, "r", encoding="utf-8") as f:
            lines = f.read().splitlines()
        return pathspec.PathSpec.from_lines("gitignore", lines)
    return None


def is_gitignored(path: Path, is_dir: bool, base_dir: Path) -> bool:
    """Check ``path`` against each ``.gitignore`` from its directory up to ``base_dir``.

    The search starts at ``path`` itself for directories and at its parent for
    files. Patterns are matched against the path relative to the directory that
    holds the ``.gitignore``; directories get a trailing ``/`` so that patterns
    like ``build/`` apply.
    """
    current_dir = path if is_dir else path.parent

    while True:
        spec = load_gitignore(current_dir)
        if spec:
            try:
                rel_path = path.relative_to(current_dir).as_posix()
                if is_dir and not rel_path.endswith("/"):
                    rel_path += "/"

                if spec.match_file(rel_path):
                    return True
            except ValueError:
                pass

        if current_dir == base_dir:
            break
        current_dir = current_dir.parent

    return False


def is_ignored(
    path: Path, base_dir: Path, allowed_exts: Optional[set[str]] = None
) -> bool:
    """Decide whether ``path`` is left out of the tree and the file contents.

    Checks, in order: dot names, the output file name, :data:`IGNORE_DIRS`
    (directories only), entries that are neither a directory nor a regular
    file (such as broken symlinks), :data:`IGNORE_EXTS` and the
    ``allowed_exts`` whitelist (files only, case-insensitive), and finally the
    ``.gitignore`` chain up to ``base_dir``. ``allowed_exts`` holds lowercase
    extensions with a leading dot; ``None`` disables the whitelist.
    """
    name = path.name
    if name.startswith(".") and name not in (".", ".."):
        return True
    if name == OUTPUT_FILENAME:
        return True

    is_dir = path.is_dir()
    if is_dir and name in IGNORE_DIRS:
        return True

    is_file = path.is_file()
    if not is_dir and not is_file:
        # Broken symlinks and special files (FIFOs, sockets, devices).
        return True

    suffix = path.suffix.lower()
    if is_file and suffix in IGNORE_EXTS:
        return True
    if is_file and allowed_exts is not None and suffix not in allowed_exts:
        return True

    return is_gitignored(path, is_dir, base_dir)


def build_tree(
    dir_path: Path,
    base_dir: Path,
    allowed_exts: Optional[set[str]] = None,
    prefix: str = "",
) -> str:
    """Render the ASCII tree below ``dir_path`` (directories first, then files).

    Entries are sorted case-insensitively within each group. Every line ends
    with a newline; the root directory itself is not included.
    """
    entries = sorted(
        [p for p in dir_path.iterdir() if not is_ignored(p, base_dir, allowed_exts)],
        key=lambda p: (p.is_file(), p.name.lower()),
    )

    lines = []
    for index, entry in enumerate(entries):
        is_last = index == len(entries) - 1
        pointer = TREE_LAST if is_last else TREE_BRANCH
        lines.append(f"{prefix}{pointer}{entry.name}\n")
        if entry.is_dir():
            child_prefix = prefix + (TREE_SPACE if is_last else TREE_PIPE)
            lines.append(build_tree(entry, base_dir, allowed_exts, child_prefix))

    return "".join(lines)


def copy_to_clipboard(text: str) -> bool:
    """Copy ``text`` with pbcopy (macOS), xclip (Linux) or clip (Windows).

    Prints the error and returns ``False`` if the command fails. On other
    platforms nothing is copied and ``True`` is returned.
    """
    try:
        if sys.platform == "darwin":
            subprocess.run("pbcopy", text=True, input=text, check=True)
        elif sys.platform == "linux":
            subprocess.run(
                ["xclip", "-selection", "clipboard"], text=True, input=text, check=True
            )
        elif sys.platform == "win32":
            subprocess.run("clip", text=True, input=text, check=True)
        return True
    except Exception as e:
        print(f"Could not copy: {e}")
        return False


def code_fence(content: str) -> str:
    """Return a backtick fence that ``content`` cannot close early.

    The fence has :data:`MIN_FENCE_LENGTH` backticks, or one more than the
    longest backtick run that starts a line of ``content`` (after at most three
    spaces), since only such lines can close a Markdown code fence.
    """
    longest = max((len(m.group(1)) for m in _FENCE_LINE.finditer(content)), default=0)
    return "`" * max(MIN_FENCE_LENGTH, longest + 1)


def render_file_section(relative_path: Path, language: str, content: str) -> list[str]:
    """Return the Markdown lines for one packed file."""
    fence = code_fence(content)
    return [
        f"### File: `{relative_path}`\n",
        f"{fence}{language}",
        content,
        f"{fence}\n",
    ]


def render_omitted_section(relative_path: Path, size_kb: float) -> list[str]:
    """Return the Markdown lines for a file that exceeds :data:`MAX_FILE_SIZE_KB`."""
    return [
        f"### File: `{relative_path}`\n",
        f"[File omitted: Exceeds size limit of {MAX_FILE_SIZE_KB}KB "
        f"({size_kb:.1f} KB)]\n",
    ]


def _print_skip(relative_path: Path) -> None:
    print(f"Skip {relative_path}")


def pack_codebase(
    base_dir: Path,
    allowed_exts: Optional[set[str]] = None,
    on_skip: Callable[[Path], None] = _print_skip,
) -> str:
    """Return the packed Markdown for the directory ``base_dir``.

    Files that are not valid UTF-8 are left out and reported through
    ``on_skip`` (by default ``Skip <path>`` is printed) as soon as they are hit.
    """
    base_dir = Path(base_dir).resolve()
    content_lines = [
        f"# Codebase: `{base_dir.name}`\n",
        "## Filetree\n",
        "```text",
        f"{base_dir.name}/",
        build_tree(base_dir, base_dir, allowed_exts).rstrip(),
        "```\n",
        "## Filecontent\n",
    ]

    for root, dirs, files in os.walk(base_dir):
        root_path = Path(root)
        dirs[:] = [
            d for d in dirs if not is_ignored(root_path / d, base_dir, allowed_exts)
        ]

        for file in sorted(files):
            file_path = root_path / file
            if is_ignored(file_path, base_dir, allowed_exts):
                continue

            relative_path = file_path.relative_to(base_dir)
            file_size_kb = file_path.stat().st_size / 1024
            if file_size_kb > MAX_FILE_SIZE_KB:
                content_lines += render_omitted_section(relative_path, file_size_kb)
                continue

            language = file_path.suffix.lstrip(".") or "text"
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    content = f.read()
            except UnicodeDecodeError:
                on_skip(relative_path)
                continue

            content_lines += render_file_section(relative_path, language, content)

    return "\n".join(content_lines)


def write_output(markdown: str, output_file: str) -> None:
    """Write ``markdown`` to ``output_file`` as UTF-8 text."""
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(markdown)


def parse_extensions(extensions: Optional[Sequence[str]]) -> Optional[set[str]]:
    """Normalise ``-e`` arguments to lowercase extensions with a leading dot.

    ``None`` or an empty list means "no whitelist" and returns ``None``.
    """
    if not extensions:
        return None
    return {f".{ext.lstrip('.')}".lower() for ext in extensions}


def build_parser() -> argparse.ArgumentParser:
    """Create the command-line parser."""
    parser = argparse.ArgumentParser(description="Pack codebase into a Markdown file")
    parser.add_argument(
        "dir", nargs="?", default=".", help="Target directory (default: current)"
    )
    parser.add_argument(
        "-e", "--ext", nargs="*", help="Filter by extensions (e.g., -e py md tsx)"
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Run the command-line interface.

    Returns 0 on success and 1 if the target is not a directory.
    """
    args = build_parser().parse_args(argv)
    allowed_exts = parse_extensions(args.ext)

    print("Generating")
    base_dir = Path(args.dir).resolve()
    if not base_dir.is_dir():
        print(f"Directory '{args.dir}' does not exist")
        return 1

    markdown = pack_codebase(base_dir, allowed_exts)
    write_output(markdown, OUTPUT_FILENAME)
    print("Generated")

    print("Copy to Clipboard")
    if copy_to_clipboard(markdown):
        print("Success")
    return 0


if __name__ == "__main__":
    sys.exit(main())

````

### File: `tests/__init__.py`

````py

````

### File: `tests/test_pack.py`

``````py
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

``````
