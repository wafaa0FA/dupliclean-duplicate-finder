import os
from pathlib import Path

import pytest

from dupliclean import core
from dupliclean.cli import main


def w(p: Path, data: bytes, mtime=None):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    if mtime:
        os.utime(p, (mtime, mtime))


def test_finds_exact_duplicates_only(tmp_path):
    w(tmp_path / "a.txt", b"hello")
    w(tmp_path / "sub/b.txt", b"hello")
    w(tmp_path / "c.txt", b"hellp")  # same size, different content
    r = core.scan([tmp_path])
    assert len(r["groups"]) == 1
    assert len(r["groups"][0]["files"]) == 2
    assert r["wasted_bytes"] == 5


def test_same_size_same_prefix_different_tail(tmp_path):
    base = os.urandom(200_000)
    w(tmp_path / "x", base + b"A")
    w(tmp_path / "y", base + b"B")  # partial hash equal, full differs
    assert core.scan([tmp_path])["groups"] == []


def test_min_size_filters_empty(tmp_path):
    w(tmp_path / "a", b"")
    w(tmp_path / "b", b"")
    assert len(core.scan([tmp_path], min_size=1)["groups"]) == 0
    assert len(core.scan([tmp_path], min_size=0)["groups"]) == 1


def test_keep_rules(tmp_path):
    w(tmp_path / "old.txt", b"d", mtime=1_000_000)
    w(tmp_path / "newer_longer_name.txt", b"d", mtime=2_000_000)
    files = [str(tmp_path / "old.txt"), str(tmp_path / "newer_longer_name.txt")]
    assert core.choose_keeper(files, "oldest").endswith("old.txt")
    assert core.choose_keeper(files, "newest").endswith("newer_longer_name.txt")
    assert core.choose_keeper(files, "shortest-path").endswith("old.txt")
    with pytest.raises(core.DupError):
        core.choose_keeper(files, "nope")


def test_quarantine_and_restore(tmp_path):
    w(tmp_path / "a.txt", b"data")
    w(tmp_path / "b.txt", b"data")
    plan = core.plan_cleanup(core.scan([tmp_path]), "first")
    q = core.quarantine(tmp_path, plan)
    assert q["quarantined"] == 1 and q["freed_bytes"] == 4
    assert (tmp_path / "a.txt").exists() and not (tmp_path / "b.txt").exists()
    # quarantine folder is ignored by later scans
    assert core.scan([tmp_path])["groups"] == []
    r = core.restore(tmp_path)
    assert r["restored"] == 1 and (tmp_path / "b.txt").read_bytes() == b"data"


def test_restore_skips_occupied(tmp_path):
    w(tmp_path / "a.txt", b"data")
    w(tmp_path / "b.txt", b"data")
    core.quarantine(tmp_path, core.plan_cleanup(core.scan([tmp_path]), "first"))
    w(tmp_path / "b.txt", b"new")
    r = core.restore(tmp_path)
    assert r["restored"] == 0 and len(r["skipped"]) == 1


def test_symlinks_ignored(tmp_path):
    w(tmp_path / "a.txt", b"data")
    try:
        os.symlink(tmp_path / "a.txt", tmp_path / "link.txt")
    except (OSError, NotImplementedError):
        pytest.skip("symlinks unavailable")
    assert core.scan([tmp_path])["groups"] == []


def test_errors(tmp_path):
    with pytest.raises(core.DupError):
        core.scan([tmp_path / "missing"])
    with pytest.raises(core.DupError):
        core.restore(tmp_path)


def test_cli_flow(tmp_path, capsys):
    w(tmp_path / "a.txt", b"data")
    w(tmp_path / "b.txt", b"data")
    assert main(["scan", str(tmp_path), "--csv", str(tmp_path / "out.csv")]) == 0
    assert "Potential savings" in capsys.readouterr().out
    assert (tmp_path / "out.csv").exists()
    assert main(["clean", str(tmp_path), "--dry-run"]) == 0
    assert (tmp_path / "b.txt").exists()
    assert main(["clean", str(tmp_path), "--delete"]) == 2  # no --yes
    assert (tmp_path / "b.txt").exists()
    assert main(["clean", str(tmp_path), "--quarantine", "--keep", "first"]) == 0
    assert main(["restore", str(tmp_path)]) == 0
    assert main(["clean", str(tmp_path), "--delete", "--yes", "--keep", "first"]) == 0
    assert not (tmp_path / "b.txt").exists()


def test_demo(capsys):
    assert main(["demo"]) == 0
    out = capsys.readouterr().out
    assert "Potential savings" in out and "Restored" in out
