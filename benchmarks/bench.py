"""Reproducible benchmark: python benchmarks/bench.py [N_FILES] [--write]

Builds a synthetic tree with PLANTED duplicates so ground truth is known, then measures
detection precision/recall, savings accuracy, time, throughput (MB/s) and peak Python heap.
Includes adversarial 'near duplicates' (same size, same first 64 KB, different tail).
"""
import platform
import random
import shutil
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from dupliclean import core  # noqa: E402

n = int(next((a for a in sys.argv[1:] if a.isdigit()), 3000))
rng = random.Random(1)
root = Path(tempfile.mkdtemp(prefix="dupliclean-bench-"))
truth: set[frozenset] = set()
total_bytes = 0
expected_waste = 0
i = 0
while i < n:
    size = rng.choice([500, 4_000, 30_000, 120_000, 400_000])
    kind = rng.random()
    data = rng.randbytes(size)
    if kind < 0.25:  # planted duplicate group of 2-4
        k = rng.randint(2, 4)
        paths = []
        for j in range(k):
            p = root / f"d{rng.randint(0, 40)}" / f"f{i}_{j}.bin"
            p.parent.mkdir(exist_ok=True)
            p.write_bytes(data)
            paths.append(str(p))
            total_bytes += size
        truth.add(frozenset(paths))
        expected_waste += size * (k - 1)
        i += k
    elif kind < 0.35 and size > 70_000:  # adversarial: same prefix, different tail
        for j in range(2):
            p = root / f"adv_{i}_{j}.bin"
            p.write_bytes(data[:-1] + bytes([j]))
            total_bytes += size
        i += 2
    else:
        p = root / f"d{rng.randint(0, 40)}" / f"u{i}.bin"
        p.parent.mkdir(exist_ok=True)
        p.write_bytes(data)
        total_bytes += size
        i += 1

tracemalloc.start()
t0 = time.perf_counter()
r = core.scan([root])
t = time.perf_counter() - t0
peak = tracemalloc.get_traced_memory()[1] / 1e6
tracemalloc.stop()

found = {frozenset(g["files"]) for g in r["groups"]}
tp = len(found & truth)
precision = tp / len(found) if found else 1.0
recall = tp / len(truth) if truth else 1.0
files_in_truth = sum(len(g) for g in truth)
files_found = sum(len(g) for g in found)
shutil.rmtree(root, ignore_errors=True)

report = f"""# Benchmark results

Run: `python benchmarks/bench.py {n}` on {platform.system()} {platform.release()}, Python {platform.python_version()}, {platform.processor() or platform.machine()}.

| Metric | Value |
|---|---|
| Files scanned | {r['scanned']} ({total_bytes / 1e6:.1f} MB) |
| Planted duplicate groups | {len(truth)} ({files_in_truth} files) |
| Groups reported | {len(found)} |
| Group precision | {precision:.4f} |
| Group recall | {recall:.4f} |
| False positives (groups) | {len(found - truth)} |
| False negatives (groups) | {len(truth - found)} |
| Expected reclaimable bytes | {expected_waste:,} |
| Reported reclaimable bytes | {r['wasted_bytes']:,} |
| Savings accuracy | {'exact' if r['wasted_bytes'] == expected_waste else 'MISMATCH'} |
| Scan time | {t:.3f} s |
| Throughput | {total_bytes / 1e6 / t:,.1f} MB/s, {r['scanned'] / t:,.0f} files/s |
| Peak Python heap | {peak:.1f} MB |

Methodology: seeded random binary files (0.5 KB - 400 KB). ~25% of entries are planted duplicate groups (2-4 copies);
some adversarial pairs share size and the first 64 KB but differ in the final byte. Ground truth is known by construction.
Single run on a warm filesystem cache; throughput depends heavily on disk and cache. Heap covers Python allocations only.
"""
print(report)
if "--write" in sys.argv:
    (Path(__file__).resolve().parents[1] / "BENCHMARK_RESULTS.md").write_text(report, encoding="utf-8")
