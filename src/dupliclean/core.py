"""DupliClean engine. Size -> partial hash -> full SHA-256 pipeline. Stdlib only."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
import uuid
from collections import defaultdict
from pathlib import Path

STATE_DIR = ".dupliclean"
PARTIAL = 64 * 1024
KEEP_RULES = ("oldest", "newest", "shortest-path", "first")


class DupError(Exception):
    pass


def _hash(path: Path, limit: int | None = None) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        if limit:
            h.update(f.read(limit))
        else:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
    return h.hexdigest()


def scan(roots: list[str | Path], min_size: int = 1) -> dict:
    """Return {'groups': [{'hash','size','files':[...]}], 'scanned', 'errors', 'wasted_bytes'}."""
    by_size: dict[int, list[Path]] = defaultdict(list)
    scanned, errors = 0, []
    for r in roots:
        r = Path(r)
        if not r.is_dir():
            raise DupError(f"not a directory: {r}")
        for dp, dn, fn in os.walk(r):
            dn[:] = [d for d in dn if d != STATE_DIR]
            for f in fn:
                p = Path(dp) / f
                try:
                    if p.is_symlink() or not p.is_file():
                        continue
                    sz = p.stat().st_size
                except OSError as e:
                    errors.append({"file": str(p), "error": str(e)})
                    continue
                scanned += 1
                if sz >= min_size:
                    by_size[sz].append(p)
    groups = []
    for sz, files in by_size.items():
        if len(files) < 2:
            continue
        partial: dict[str, list[Path]] = defaultdict(list)
        for p in files:
            try:
                partial[_hash(p, PARTIAL) if sz > PARTIAL else ""].append(p)
            except OSError as e:
                errors.append({"file": str(p), "error": str(e)})
        for cand in partial.values():
            if len(cand) < 2:
                continue
            full: dict[str, list[Path]] = defaultdict(list)
            for p in cand:
                try:
                    full[_hash(p)].append(p)
                except OSError as e:
                    errors.append({"file": str(p), "error": str(e)})
            for h, fs in full.items():
                if len(fs) > 1:
                    groups.append({"hash": h, "size": sz, "files": sorted(str(x) for x in fs)})
    groups.sort(key=lambda g: g["size"] * (len(g["files"]) - 1), reverse=True)
    wasted = sum(g["size"] * (len(g["files"]) - 1) for g in groups)
    return {"groups": groups, "scanned": scanned, "errors": errors, "wasted_bytes": wasted}


def choose_keeper(files: list[str], rule: str) -> str:
    if rule == "oldest":
        return min(files, key=lambda f: (os.stat(f).st_mtime, f))
    if rule == "newest":
        return max(files, key=lambda f: (os.stat(f).st_mtime, f))
    if rule == "shortest-path":
        return min(files, key=lambda f: (len(f), f))
    if rule == "first":
        return sorted(files)[0]
    raise DupError(f"unknown keep rule {rule!r}; choose from {KEEP_RULES}")


def plan_cleanup(result: dict, keep: str = "oldest") -> list[dict]:
    out = []
    for g in result["groups"]:
        k = choose_keeper(g["files"], keep)
        out += [{"remove": f, "keep": k, "size": g["size"]} for f in g["files"] if f != k]
    return out


def quarantine(state_root: str | Path, plan: list[dict]) -> dict:
    """Move duplicates into <state_root>/.dupliclean/quarantine/<run>/ (reversible via restore)."""
    state_root = Path(state_root).resolve()
    run = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
    qdir = state_root / STATE_DIR / "quarantine" / run
    qdir.mkdir(parents=True)
    entries, errors, freed = [], [], 0
    for i, item in enumerate(plan):
        src = Path(item["remove"])
        dst = qdir / f"{i:06d}_{src.name}"
        try:
            shutil.move(str(src), str(dst))
            entries.append({"original": str(src), "stored": str(dst)})
            freed += item["size"]
        except OSError as e:
            errors.append({"file": str(src), "error": str(e)})
    (state_root / STATE_DIR / "quarantine" / f"{run}.json").write_text(
        json.dumps({"run_id": run, "entries": entries}, indent=2), encoding="utf-8")
    return {"run_id": run, "quarantined": len(entries), "freed_bytes": freed, "errors": errors}


def delete_permanently(plan: list[dict]) -> dict:
    deleted, errors, freed = 0, [], 0
    for item in plan:
        try:
            os.remove(item["remove"])
            deleted += 1
            freed += item["size"]
        except OSError as e:
            errors.append({"file": item["remove"], "error": str(e)})
    return {"deleted": deleted, "freed_bytes": freed, "errors": errors}


def restore(state_root: str | Path, run_id: str | None = None) -> dict:
    qroot = Path(state_root).resolve() / STATE_DIR / "quarantine"
    runs = sorted(qroot.glob("*.json")) if qroot.is_dir() else []
    if not runs:
        raise DupError("nothing to restore")
    path = qroot / f"{run_id}.json" if run_id else runs[-1]
    if not path.exists():
        raise DupError(f"unknown run id {run_id!r}")
    d = json.loads(path.read_text(encoding="utf-8"))
    restored, skipped = 0, []
    for e in d["entries"]:
        o, s = Path(e["original"]), Path(e["stored"])
        if o.exists() or not s.exists():
            skipped.append(e["original"])
            continue
        o.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(s), str(o))
        restored += 1
    path.rename(path.with_suffix(".restored"))
    return {"run_id": d["run_id"], "restored": restored, "skipped": skipped}


def human(n: float) -> str:
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB":
            return f"{n:.1f} {u}" if u != "B" else f"{int(n)} B"
        n /= 1024
