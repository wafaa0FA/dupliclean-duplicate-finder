Duplicate files quietly eat disk space, and deleting the wrong copy is worse than keeping all of them. So I built DupliClean around safe cleanup.

It finds exact duplicates by content, tells you how many bytes you would reclaim, and by default moves extras into a reversible quarantine instead of deleting them. Permanent delete needs an explicit `--yes`.

How it works: group by size, then a 64 KB partial SHA-256, then a full SHA-256 only on remaining candidates. Standard-library Python, offline, no keys. An optional MCP server lets an AI assistant scan and quarantine within folders you authorize; it never gets a permanent-delete tool.

Measured on my machine (Windows 11, Python 3.13, 3,001 synthetic files / 348 MB, one run):
- 486 planted duplicate groups: precision 1.00, recall 1.00, including adversarial files that share size and the first 64 KB
- Reclaimable bytes reported = expected, exactly (111,774,500)
- 1.6 s scan (about 214 MB/s), 3.3 MB peak Python heap

Try it: `python -m dupliclean demo`

Limits: exact duplicates only (no similar-image detection); hard links count as separate files. Synthetic data on a warm cache, so real disks will be slower.

Repo: [GitHub URL placeholder]

#Python #OpenSource #Automation #DataHygiene #CLI
