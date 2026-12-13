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
├── .github/workflows/tests.yml # CI: Ubuntu 22.04 (Python 3.9), Ubuntu + macOS (3.11/3.13)
└── LICENSE
```

## Background

A personal utility written in May and June 2026 to paste whole projects into chat-based LLMs with a single command, later packaged with tests, CI and a `pip`-installable entry point.

## License

Released under the MIT license — see [LICENSE](LICENSE).

<p align="center"><sub>Built by <a href="https://github.com/Benedikts-stuff">Benedikt Engel</a></sub></p>
