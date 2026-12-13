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
