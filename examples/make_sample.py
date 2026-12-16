"""Regenerates examples/sample: a small tree with planted duplicates (deterministic)."""
import random
from pathlib import Path

out = Path(__file__).parent / "sample"
rng = random.Random(7)
blob = lambda n: rng.randbytes(n)  # noqa: E731
photo, report, song = blob(200_000), blob(50_000), blob(300_000)
files = {
    "photos/beach.jpg": photo, "photos/backup/beach_copy.jpg": photo, "Downloads/beach (1).jpg": photo,
    "docs/report.pdf": report, "docs/old/report_final.pdf": report,
    "music/song.mp3": song, "music/song_dup.mp3": song,
    "docs/unique_notes.txt": b"only one of these", "photos/portrait.jpg": blob(120_000),
    # same size, different content (must NOT be flagged)
    "docs/a_same_size.bin": blob(50_000), "empty1.txt": b"", "empty2.txt": b"",
}
for rel, data in files.items():
    p = out / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
print("wrote", len(files), "files to", out)
