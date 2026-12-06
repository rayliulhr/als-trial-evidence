"""Regenerate the snapshot and output manifest after an intentional refresh."""
import hashlib
from pathlib import Path

root = Path(__file__).resolve().parent
paths = sorted([*root.glob("data/*.csv"), *root.glob("data/*.json"),
                *root.glob("results/*.csv"), *root.glob("results/*.svg")])
lines = [hashlib.sha256(p.read_bytes()).hexdigest() + "  " + p.relative_to(root).as_posix() for p in paths]
(root / "SHA256SUMS").write_bytes(("\n".join(lines) + "\n").encode("ascii"))
