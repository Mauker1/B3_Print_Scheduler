# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Putting the plugin's code in place, and taking it away, without touching its data.

The folders are the repo's own: `plugin/` with the manifest beside `files/`, since the service
reads its version there, and `standalone/`, this installer, so the uninstaller and a repair are on
the printer too. A git clone therefore runs where it is, and nothing is copied. From a tarball,
the new copy is made beside the old one first and then swapped in.
"""

from __future__ import annotations

import shutil
from pathlib import Path

SHIPPED_ITEMS = ("plugin", "standalone")
LEFT_BEHIND = shutil.ignore_patterns("__pycache__", "*.pyc", "tests", ".DS_Store")
INCOMING = ".incoming"
OUTGOING = ".outgoing"


def place_code(source_root: Path, code_dir: Path) -> bool:
    """Places the code. False when the source already is where it runs (a clone, or a repair)."""
    if source_root.resolve() == code_dir.resolve():
        return False
    code_dir.mkdir(parents=True, exist_ok=True)
    incoming = code_dir / INCOMING
    outgoing = code_dir / OUTGOING
    remove_path(incoming)
    remove_path(outgoing)
    outgoing.mkdir()
    for item_name in SHIPPED_ITEMS:
        copy_item(source_root / item_name, incoming / item_name)
    for item_name in SHIPPED_ITEMS:
        swap_in(incoming / item_name, code_dir / item_name, outgoing / item_name)
    remove_path(incoming)
    remove_path(outgoing)
    return True


def copy_item(source: Path, destination: Path) -> None:
    if not source.exists():
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    if source.is_dir():
        shutil.copytree(source, destination, ignore=LEFT_BEHIND)
        return
    shutil.copy2(source, destination)


def swap_in(new_item: Path, current_item: Path, set_aside: Path) -> None:
    if not new_item.exists():
        return
    if current_item.exists() or current_item.is_symlink():
        current_item.rename(set_aside)
    new_item.rename(current_item)


def remove_code(code_dir: Path) -> None:
    for item_name in SHIPPED_ITEMS:
        remove_path(code_dir / item_name)


def remove_path(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
        return
    if path.exists() or path.is_symlink():
        path.unlink()
