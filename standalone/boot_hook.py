# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Starting the service at boot on a U1: one marked line in a stock boot script.

**Measured on a U1, 2026-11-30:** `rcS` builds its list of `/etc/init.d/S??*` once, as it
starts, and that is before `S01aoverlayfs` (on the same list) mounts the write layer. So a script
that lives only in the write layer, as our `S95print-scheduler` does, is never on the boot
list; `rcK`, at shutdown, does see it and stops the service through it. A stock script is on the
list, and `rcS` runs it by its path after the mount, so its edited copy in the write layer is the
one that runs. That is how Bespok3d starts too, from `S90lmd`.

So the installer adds one line to the last stock script, `S99input-event-daemon`, right after its
first line and above its `[ -f /usr/bin/input-event-daemon ] || exit 0`, and the line starts our
script with `start` only. Chosen over `S90lmd`: Bespok3d puts an `exec` at the top of
that one, which would end the script before a line of ours below it. Layer Intervalometer's own
standalone install adds a line here too; each carries its own mark, so the two do not touch each
other's. A script that does not look like the stock one is refused, not guessed at.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path, PurePosixPath

from install_layout import SNAPMAKER_U1, InstallLayout, on_disk
from refusal import InstallRefusedError

U1_BOOT_HOOK_SCRIPT = PurePosixPath("/etc/init.d/S99input-event-daemon")
HOOK_MARK = "# print-scheduler, standalone install"
ScriptChange = Callable[[str], str]
# What the stock script was read to be (2026-11-30): a shebang first, then a case on "$1".
SHEBANG = "#!"
CASE_ON_THE_ACTION = 'case "$1" in'


def hook_line(boot_file: PurePosixPath) -> str:
    return f'[ "$1" = start ] && [ -x {boot_file} ] && {boot_file} start  {HOOK_MARK}\n'


def with_hook(script_text: str, boot_file: PurePosixPath) -> str:
    """The script with our line after its first line; unchanged when the line is there already."""
    if hook_line(boot_file) in script_text:
        return script_text
    first_line, separator, rest = script_text.partition("\n")
    if not first_line.startswith(SHEBANG) or CASE_ON_THE_ACTION not in rest:
        raise InstallRefusedError(
            f"{U1_BOOT_HOOK_SCRIPT} is not the script this installer was written for, so the "
            "service could not be set to start at boot. Nothing was changed there."
        )
    return first_line + separator + hook_line(boot_file) + rest


def without_hook(script_text: str) -> str:
    kept = [line for line in script_text.splitlines(keepends=True) if HOOK_MARK not in line]
    return "".join(kept)


def boot_hook_script(root: Path, layout: InstallLayout) -> Path | None:
    """The stock script to hook into, on a U1; None elsewhere (systemd starts the service)."""
    if layout.printer_kind != SNAPMAKER_U1:
        return None
    return on_disk(root, U1_BOOT_HOOK_SCRIPT)


def check_boot_hook(root: Path, layout: InstallLayout) -> None:
    """Refuses before anything changes when the line could not be added."""
    script = boot_hook_script(root, layout)
    if script is None:
        return
    if not script.is_file():
        raise InstallRefusedError(
            f"There is no {U1_BOOT_HOOK_SCRIPT} on this U1 to start the service from at boot. "
            "Nothing was changed."
        )
    with_hook(script.read_text(encoding="utf-8"), layout.boot_file)


def add_boot_hook(root: Path, layout: InstallLayout) -> None:
    change_script(root, layout, lambda text: with_hook(text, layout.boot_file))


def remove_boot_hook(root: Path, layout: InstallLayout) -> None:
    change_script(root, layout, without_hook)


def change_script(root: Path, layout: InstallLayout, change: ScriptChange) -> None:
    script = boot_hook_script(root, layout)
    if script is None or not script.is_file():
        return
    text_before = script.read_text(encoding="utf-8")
    text_after = change(text_before)
    if text_after != text_before:
        script.write_text(text_after, encoding="utf-8")
