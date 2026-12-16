from __future__ import annotations

import argparse
import csv
import json
import shutil
import sys
import tempfile
from pathlib import Path

from . import core

SAMPLE = Path(__file__).resolve().parents[2] / "examples" / "sample"


def cmd_scan(a) -> int:
    r = core.scan(a.folders, a.min_size)
    if a.json:
        print(json.dumps(r, indent=2))
    else:
        _report(r)
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["group", "size_bytes", "hash", "path"])
            for i, g in enumerate(r["groups"], 1):
                for p in g["files"]:
                    w.writerow([i, g["size"], g["hash"], p])
        print(f"CSV written: {a.csv}")
    return 0


def _report(r: dict) -> None:
    print(f"Scanned {r['scanned']} files; {len(r['groups'])} duplicate group(s).")
    for g in r["groups"][:15]:
        print(f"\n{core.human(g['size'])} x {len(g['files'])}  (sha256 {g['hash'][:12]})")
        for p in g["files"]:
            print(f"   {p}")
    print(f"\nPotential savings: {core.human(r['wasted_bytes'])} ({r['wasted_bytes']} bytes)")
    for e in r["errors"]:
        print(f"  warning: {e['file']}: {e['error']}", file=sys.stderr)


def cmd_clean(a) -> int:
    r = core.scan(a.folders, a.min_size)
    plan = core.plan_cleanup(r, a.keep)
    freed = sum(p["size"] for p in plan)
    if not plan:
        print("No duplicates found.")
        return 0
    if a.dry_run or not (a.quarantine or a.delete):
        for p in plan:
            print(f"remove {p['remove']}  (keeps {p['keep']})")
        print(f"\n[dry-run] {len(plan)} file(s), {core.human(freed)} would be freed. Use --quarantine or --delete --yes.")
        return 0
    if a.delete:
        if not a.yes:
            print("Refusing permanent delete without --yes. Prefer --quarantine (reversible).", file=sys.stderr)
            return 2
        res = core.delete_permanently(plan)
        print(f"Deleted {res['deleted']} file(s), freed {core.human(res['freed_bytes'])}.")
        return 1 if res["errors"] else 0
    res = core.quarantine(Path(a.folders[0]), plan)
    print(f"Quarantined {res['quarantined']} file(s) ({core.human(res['freed_bytes'])}). Run id {res['run_id']}")
    print(f"Restore with: dupliclean restore {a.folders[0]}")
    print("Quarantined files still occupy disk until you delete .dupliclean/quarantine.")
    return 1 if res["errors"] else 0


def cmd_restore(a) -> int:
    res = core.restore(a.folder, a.run_id)
    print(f"Restored {res['restored']} file(s); skipped {len(res['skipped'])}.")
    return 0


def cmd_demo(a) -> int:
    if not SAMPLE.is_dir():
        print("examples/sample not found (run from a source checkout).", file=sys.stderr)
        return 2
    tmp = Path(tempfile.mkdtemp(prefix="dupliclean-demo-")) / "sample"
    shutil.copytree(SAMPLE, tmp)
    r = core.scan([tmp])
    _report(r)
    plan = core.plan_cleanup(r, "shortest-path")
    q = core.quarantine(tmp, plan)
    print(f"\nQuarantined {q['quarantined']} duplicates, freed {core.human(q['freed_bytes'])}")
    rr = core.restore(tmp)
    print(f"Restored {rr['restored']} files (undo works)")
    shutil.rmtree(tmp.parent, ignore_errors=True)
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="dupliclean", description="Find and safely remove duplicate files.")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan", help="report duplicates")
    s.add_argument("folders", nargs="+")
    s.add_argument("--min-size", type=int, default=1, help="ignore files smaller than N bytes")
    s.add_argument("--json", action="store_true")
    s.add_argument("--csv", help="write groups to CSV file")
    s.set_defaults(fn=cmd_scan)
    c = sub.add_parser("clean", help="remove duplicates (dry-run unless an action flag is given)")
    c.add_argument("folders", nargs="+")
    c.add_argument("--min-size", type=int, default=1)
    c.add_argument("--keep", choices=core.KEEP_RULES, default="oldest")
    c.add_argument("--dry-run", action="store_true")
    c.add_argument("--quarantine", action="store_true", help="move duplicates to .dupliclean/quarantine (reversible)")
    c.add_argument("--delete", action="store_true", help="permanently delete (needs --yes)")
    c.add_argument("--yes", action="store_true")
    c.set_defaults(fn=cmd_clean)
    r = sub.add_parser("restore", help="restore a quarantine run")
    r.add_argument("folder")
    r.add_argument("run_id", nargs="?")
    r.set_defaults(fn=cmd_restore)
    d = sub.add_parser("demo", help="demo on bundled sample files")
    d.set_defaults(fn=cmd_demo)
    a = p.parse_args(argv)
    try:
        return a.fn(a)
    except core.DupError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
