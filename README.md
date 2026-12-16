# DupliClean — Duplicate File Finder

Find byte-identical duplicate files using content hashing, see exactly how much space you can reclaim, and remove duplicates **safely** (reversible quarantine by default). Pure Python standard library, fully offline.

![demo](docs/demo.png)
*Screenshot rendered from the real captured output of `python -m dupliclean demo`.*

## Install and run

```bash
git clone <repo-url> && cd DupliClean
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

## Supported inputs and limitations
- Any file type; comparison is by content, not name or metadata. Symlinks are skipped. Empty files are duplicates of each other unless `--min-size 1` (the default) excludes them.
- Detects exact duplicates only, not similar images or re-encoded media.
- Hard links to the same inode are treated as separate files (savings may be overstated).
- Quarantined files still occupy disk until `.dupliclean/quarantine` is cleared.
- Symlink test is skipped on Windows without symlink privilege.

## Tests and benchmark
```bash
python -m pip install -e ".[dev]"     # test dependencies (pytest, mcp)
python -m pytest -q
python benchmarks/bench.py 3000 --write
```
See [BENCHMARK_RESULTS.md](BENCHMARK_RESULTS.md) (precision/recall against planted ground truth, savings accuracy, throughput, memory).

License: MIT
