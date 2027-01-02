# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The scheduler's side inside Moonraker: its component, its config section and its include line.

Done the way Moonraker's other add-ons do it: a link in Moonraker's `components` folder to the file
that ships with the scheduler, and a section in its config. The section is a file of its own beside
`moonraker.conf`, so all that changes in the person's own file is one include line.

The link is a file Moonraker's git clone does not know, and its update manager says so on the
update page. The clone's own `.git/info/exclude` is where git keeps such local exceptions, so the
link is named there.

On a U1 the firmware puts its own copy of `moonraker.conf` over the live one at boot while Advanced
mode is off, so the line goes into that copy too.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path, PurePosixPath

from install_layout import SNAPMAKER_U1, InstallLayout, followed, on_disk
from refusal import InstallRefusedError

COMPONENT_FILE_NAME = "scheduled_prints.py"
COMPONENT_SOURCE = PurePosixPath("files/moonraker") / COMPONENT_FILE_NAME
COMPONENTS_FOLDER = PurePosixPath("moonraker/components")
EXCLUDE_LINE = str(COMPONENTS_FOLDER / COMPONENT_FILE_NAME)

MOONRAKER_CONF = "moonraker.conf"
CONFIG_FILE_NAME = "print-scheduler.cfg"
CONFIG_SOURCE = PurePosixPath("files/etc/moonraker") / CONFIG_FILE_NAME
INCLUDE_LINE = f"[include {CONFIG_FILE_NAME}]"

UPDATE_SECTION = """
# Updates from Moonraker's update manager, for a scheduler installed from a git clone.
[update_manager print-scheduler]
type: git_repo
path: {code_dir}
origin: https://github.com/Mauker1/B3_Print_Scheduler.git
primary_branch: main
managed_services: print-scheduler moonraker
"""


def component_link(root: Path, layout: InstallLayout) -> Path:
    return on_disk(root, layout.moonraker_dir / COMPONENTS_FOLDER / COMPONENT_FILE_NAME)


def is_our_link(link: Path) -> bool:
    """A link to a scheduler's component, in any folder: a clone that moved left one to the old."""
    if not link.is_symlink():
        return False
    source_parts = ("plugin", *COMPONENT_SOURCE.parts)
    return PurePosixPath(os.readlink(link)).parts[-len(source_parts) :] == source_parts


def check_moonraker_files(root: Path, layout: InstallLayout) -> None:
    """Refuses before anything changes when there is no place for the scheduler's side."""
    link = component_link(root, layout)
    if not link.parent.is_dir():
        raise InstallRefusedError(
            f"Moonraker's components are not in {layout.moonraker_dir / COMPONENTS_FOLDER}, so "
            "the installer does not know where its own goes. Nothing was changed."
        )
    if (link.exists() or link.is_symlink()) and not is_our_link(link):
        raise InstallRefusedError(
            f"Moonraker already has a {COMPONENT_FILE_NAME} that this installer did not put "
            "there. Nothing was changed."
        )
    if not moonraker_configs(root, layout):
        raise InstallRefusedError(
            f"There is no {layout.config_dir / MOONRAKER_CONF} to add the scheduler to. Nothing "
            "was changed."
        )


def moonraker_configs(root: Path, layout: InstallLayout) -> list[Path]:
    """The live `moonraker.conf`, and the firmware's own copy where there is one."""
    folders = [layout.config_dir]
    if layout.firmware_config_copy_dir is not None:
        folders.append(layout.firmware_config_copy_dir)
    configs = [followed(root, on_disk(root, folder / MOONRAKER_CONF)) for folder in folders]
    return [config for config in configs if config.is_file()]


def join_moonraker(root: Path, layout: InstallLayout) -> None:
    link = component_link(root, layout)
    if is_our_link(link):
        link.unlink()
    link.symlink_to(str(layout.plugin_dir / COMPONENT_SOURCE))
    rewrite(git_exclude(root, layout), with_exclude)
    section_file(root, layout).write_text(section_text(root, layout), encoding="utf-8")
    for config in moonraker_configs(root, layout):
        rewrite(config, with_include_line)


def leave_moonraker(root: Path, layout: InstallLayout) -> None:
    """Everything `join_moonraker` added, taken out. What is missing or not ours is left at that."""
    for config in moonraker_configs(root, layout):
        rewrite(config, without_include_line)
    rewrite(git_exclude(root, layout), without_exclude)
    section_file(root, layout).unlink(missing_ok=True)
    link = component_link(root, layout)
    if is_our_link(link):
        link.unlink()


def section_file(root: Path, layout: InstallLayout) -> Path:
    return on_disk(root, layout.config_dir / CONFIG_FILE_NAME)


def section_text(root: Path, layout: InstallLayout) -> str:
    text = on_disk(root, layout.plugin_dir / CONFIG_SOURCE).read_text(encoding="utf-8")
    # A U1 has no git to update a clone with.
    if not layout.from_git_clone or layout.printer_kind == SNAPMAKER_U1:
        return text
    return text + UPDATE_SECTION.format(code_dir=layout.code_dir)


def git_exclude(root: Path, layout: InstallLayout) -> Path:
    return on_disk(root, layout.moonraker_dir / ".git/info/exclude")


def rewrite(file: Path, change_text: Callable[[str], str]) -> bool:
    """Changes a file that is there already. False when it is not, or when nothing changed."""
    if not file.is_file():
        return False
    text_before = file.read_text(encoding="utf-8")
    text_after = change_text(text_before)
    if text_after == text_before:
        return False
    file.write_text(text_after, encoding="utf-8")
    return True


def with_include_line(config_text: str) -> str:
    if INCLUDE_LINE in stripped_lines(config_text):
        return config_text
    separator = "" if not config_text or config_text.endswith("\n") else "\n"
    return f"{config_text}{separator}\n{INCLUDE_LINE}\n"


def without_include_line(config_text: str) -> str:
    """The config without the line, and without the blank line written above it."""
    kept: list[str] = []
    for line in config_text.splitlines(keepends=True):
        if line.strip() != INCLUDE_LINE:
            kept.append(line)
            continue
        if kept and not kept[-1].strip():
            kept.pop()
    return "".join(kept)


def with_exclude(exclude_text: str) -> str:
    if EXCLUDE_LINE in stripped_lines(exclude_text):
        return exclude_text
    separator = "" if not exclude_text or exclude_text.endswith("\n") else "\n"
    return f"{exclude_text}{separator}{EXCLUDE_LINE}\n"


def without_exclude(exclude_text: str) -> str:
    lines = exclude_text.splitlines(keepends=True)
    return "".join(line for line in lines if line.strip() != EXCLUDE_LINE)


def stripped_lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines()]
