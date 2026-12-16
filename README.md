# DupliClean — Duplicate File Finder

[![CI](https://github.com/wafaa0FA/dupliclean-duplicate-finder/actions/workflows/ci.yml/badge.svg)](https://github.com/wafaa0FA/dupliclean-duplicate-finder/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE) ![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)

Find byte-identical duplicate files using content hashing, see exactly how much space you can reclaim, and remove duplicates **safely** (reversible quarantine by default). Pure Python standard library, fully offline.

![demo](docs/demo.png)
*Screenshot rendered from the real captured output of `python -m dupliclean demo`.*

## Install and run

```bash
git clone https://github.com/wafaa0FA/dupliclean-duplicate-finder.git && cd dupliclean-duplicate-finder
python -m pip install -e .
python -m dupliclean demo
```

```bash
dupliclean scan ~/Pictures ~/Downloads --csv dupes.csv   # report + savings
dupliclean clean ~/Pictures --keep oldest --dry-run      # preview
dupliclean clean ~/Pictures --keep oldest --quarantine   # reversible
dupliclean restore ~/Pictures                            # undo latest quarantine
dupliclean clean ~/Pictures --delete --yes               # permanent, explicit
```
Keep rules: `oldest`, `newest`, `shortest-path`, `first`. Multiple folders can be scanned together; quarantine is stored under the first folder.

## How it works

```mermaid
flowchart LR
  W[os.walk] --> S[group by size]
  S --> P[64 KB partial SHA-256]
  P --> F[full SHA-256]
  F --> G[duplicate groups + savings]
  G --> C{clean}
  C -->|quarantine| Q[(.dupliclean/quarantine + journal)] --> R[restore]
  C -->|delete --yes| D[permanent]
```
Only files that share size, then partial hash, are fully hashed, so most unique files are never read in full. Matches are by full SHA-256 content hash.

## Optional MCP server (stdio)
```bash
pip install -e ".[mcp]"
dupliclean-mcp --allow ~/Pictures
```
Tools: `find_duplicates` (read-only), `quarantine_duplicates` (preview unless `confirm=true`), `restore_quarantine` (`confirm=true`). Access is limited to `--allow` directories. **No permanent-delete tool is exposed over MCP.**

### MCP client configuration
Install the package with its MCP extra into the Python your client will use (`python -m pip install -e ".[mcp]"`), then register the server. `python -m dupliclean.mcp_server` works on Windows, macOS and Linux without relying on PATH.

**Claude Desktop** (`claude_desktop_config.json`):
```json
{
  "mcpServers": {
    "dupliclean": {
      "command": "python",
      "args": ["-m", "dupliclean.mcp_server", "--allow", "/path/to/folder"]
    }
  }
}
```
**Claude Code:** `claude mcp add dupliclean -- python -m dupliclean.mcp_server --allow /path/to/folder`

Any other stdio MCP client takes the same command and arguments. Use an absolute path to the right interpreter (for example your virtual environment's `python`) if `python` is not the one with DupliClean installed. `--allow` may be repeated; `DUPLICLEAN_ALLOWED_DIRS` (path-separator list) is an alternative. With no allowed directory the server refuses every path.

**What was verified** (real stdio sessions, see `tests/test_mcp.py`): the server starts, tools are discovered, tools return structured results on the bundled sample data, paths outside the allowed directories are refused with a readable reason and no side effect. `quarantine_duplicates` and `restore_quarantine` do nothing unless `confirm=true`; duplicates are moved to a quarantine folder, never deleted.

## Supported inputs and limitations
- Any file type; comparison is by content, not name or metadata. Symlinks are skipped. Empty files are duplicates of each other unless `--min-size 1` (the default) excludes them.
- Detects exact duplicates only, not similar images or re-encoded media.
- Hard links to the same inode are treated as separate files (savings may be overstated).
- Quarantined files still occupy disk until `.dupliclean/quarantine` is cleared.
- Symlink test is skipped on Windows without symlink privilege.

## Platform support
GitHub Actions installs the package, runs the test suite and runs the demo on **Ubuntu, Windows and macOS** with **Python 3.10, 3.12 and 3.13** (9 jobs) on every push; all 9 jobs passed on the commit that added this section (Ubuntu 14 passed, Windows 14 passed, macOS 14 passed). The CI badge at the top shows the current status. Other Python versions and operating-system releases were not tested.

## Tests and benchmark
```bash
python -m pip install -e ".[dev]"     # test dependencies (pytest, mcp)
python -m pytest -q
python benchmarks/bench.py 3000 --write
```
See [BENCHMARK_RESULTS.md](BENCHMARK_RESULTS.md) (precision/recall against planted ground truth, savings accuracy, throughput, memory).

License: MIT
