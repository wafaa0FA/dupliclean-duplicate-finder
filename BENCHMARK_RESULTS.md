# Benchmark results

Run: `python benchmarks/bench.py 3000` on Windows 11, Python 3.13.17, Intel64 Family 6 Model 183 Stepping 1, GenuineIntel.

| Metric | Value |
|---|---|
| Files scanned | 3001 (347.6 MB) |
| Planted duplicate groups | 486 (1474 files) |
| Groups reported | 486 |
| Group precision | 1.0000 |
| Group recall | 1.0000 |
| False positives (groups) | 0 |
| False negatives (groups) | 0 |
| Expected reclaimable bytes | 111,774,500 |
| Reported reclaimable bytes | 111,774,500 |
| Savings accuracy | exact |
| Scan time | 1.622 s |
| Throughput | 214.3 MB/s, 1,850 files/s |
| Peak Python heap | 3.3 MB |

Methodology: seeded random binary files (0.5 KB - 400 KB). ~25% of entries are planted duplicate groups (2-4 copies);
some adversarial pairs share size and the first 64 KB but differ in the final byte. Ground truth is known by construction.
Single run on a warm filesystem cache; throughput depends heavily on disk and cache. Heap covers Python allocations only.
