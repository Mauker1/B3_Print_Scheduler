#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Packs the standalone install into one tarball, on a development machine.

The plugin's manifest and files, the same ones the `.b3` carries, with this installer beside them,
in the repo's own folders, so the code exists once and a tarball and a git clone are installed by
the same steps. Run from anywhere: `python3 standalone/build_tarball.py`, which writes into `dist/`.
"""

from __future__ import annotations

import json
import sys
import tarfile
from pathlib import Path, PurePosixPath

REPO_ROOT = Path(__file__).resolve().parent.parent
CARRIED = ("plugin/manifest.json", "plugin/files", "standalone", "LICENSE")
LEFT_OUT = {
    "__pycache__",
    "tests",
    ".DS_Store",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "build_tarball.py",
}


def build_standalone_tarball(repo_root: Path, out_dir: Path) -> Path:
    manifest = json.loads((repo_root / "plugin/manifest.json").read_text(encoding="utf-8"))
    top_folder = f"print-scheduler-{manifest['version']}-standalone"
    out_dir.mkdir(parents=True, exist_ok=True)
    tarball = out_dir / f"{top_folder}.tar.gz"
    with tarfile.open(tarball, "w:gz") as archive:
        for carried in CARRIED:
            archive.add(repo_root / carried, f"{top_folder}/{carried}", filter=packed)
    return tarball


def packed(member: tarfile.TarInfo) -> tarfile.TarInfo | None:
    """Leaves out caches and tests, and gives every member to root, as it lands on a printer."""
    if any(part in LEFT_OUT for part in PurePosixPath(member.name).parts):
        return None
    member.uid = 0
    member.gid = 0
    member.uname = "root"
    member.gname = "root"
    return member


if __name__ == "__main__":
    print(build_standalone_tarball(REPO_ROOT, REPO_ROOT / "dist").relative_to(REPO_ROOT))
    sys.exit(0)
