# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Changing the nginx site safely: write, `nginx -t`, reload, and put it back if nginx says no.

The web interface goes through this nginx, so a site nginx refuses must never be left behind.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path, PurePosixPath

from nginx_site import moonraker_site, sites_with_our_line, with_include, without_include
from refusal import InstallRefusedError
from system_commands import CommandRunner


def add_include(root: Path, location_file: PurePosixPath, runner: CommandRunner) -> None:
    change_site(
        moonraker_site(root), runner, lambda site_text: with_include(site_text, location_file)
    )


def remove_include(root: Path, runner: CommandRunner) -> None:
    for site in sites_with_our_line(root):
        change_site(site, runner, without_include)


def change_site(site: Path, runner: CommandRunner, change: Callable[[str], str]) -> None:
    text_before = site.read_text(encoding="utf-8")
    text_after = change(text_before)
    if text_after == text_before:
        return
    site.write_text(text_after, encoding="utf-8")
    # Put back after a failed reload too: nginx still runs on the old text then, and running this
    # again has to find something to change, or it would never reload.
    for command, what_failed in (
        (["nginx", "-t"], "nginx refused the changed site"),
        (["nginx", "-s", "reload"], "nginx did not reload"),
    ):
        outcome = runner.run(command)
        if not outcome.succeeded:
            site.write_text(text_before, encoding="utf-8")
            raise InstallRefusedError(
                f"{what_failed}, so the change was undone:\n{outcome.output.strip()}"
            )
