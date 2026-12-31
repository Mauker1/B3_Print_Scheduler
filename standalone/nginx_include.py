# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Changing the nginx site safely: write, `nginx -t`, and put it back if nginx says no.

The web interface goes through this nginx, so a site nginx refuses must never be left behind.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path, PurePosixPath

from nginx_site import moonraker_site, with_include, without_include
from refusal import InstallRefusedError
from system_commands import CommandRunner, require_success


def add_include(root: Path, location_file: PurePosixPath, runner: CommandRunner) -> None:
    change_site(root, runner, lambda site_text: with_include(site_text, location_file))


def remove_include(root: Path, runner: CommandRunner) -> None:
    change_site(root, runner, without_include)


def change_site(root: Path, runner: CommandRunner, change: Callable[[str], str]) -> None:
    site = moonraker_site(root)
    text_before = site.read_text(encoding="utf-8")
    text_after = change(text_before)
    if text_after == text_before:
        return
    site.write_text(text_after, encoding="utf-8")
    tested = runner.run(["nginx", "-t"])
    if not tested.succeeded:
        site.write_text(text_before, encoding="utf-8")
        raise InstallRefusedError(
            f"nginx refused the changed site, so the change was undone:\n{tested.output.strip()}"
        )
    require_success(runner.run(["nginx", "-s", "reload"]), "nginx did not reload")
