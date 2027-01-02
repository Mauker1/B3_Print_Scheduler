# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The uninstall: everything the installer added, taken out, with the schedule kept unless asked.

On a U1 it leaves the write layer on and the Wi-Fi link in place: other things may rely on them by
then. A git clone is the person's own folder and is never deleted.

The boot file goes after everything it shares the printer with. It is what says that the scheduler
is installed, so an uninstall that stops halfway can be run again and does the rest.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from boot_hook import remove_boot_hook
from code_placement import remove_code, remove_path
from install_layout import SERVICE_NAME, SNAPMAKER_U1, InstallLayout, detect_layout, on_disk
from moonraker_files import leave_moonraker
from moonraker_requests import is_busy, restart_moonraker
from moonraker_services import remove_service_name
from nginx_include import remove_include
from refusal import InstallRefusedError
from service_control import remove_boot_file, stop_service
from system_commands import CommandRunner


@dataclass(frozen=True)
class UninstallRequest:
    root: Path
    source_root: Path
    runner: CommandRunner
    remove_data: bool
    report: Callable[[str], None]


def uninstall(request: UninstallRequest) -> None:
    root, runner = request.root, request.runner
    layout = detect_layout(root, runner, request.source_root)
    if not is_installed(root, layout):
        request.report("Print Scheduler is not installed here; nothing was changed.")
        return
    refuse_during_a_print(runner, "Nothing was changed.")
    stop_service(root, layout, runner)
    refuse_during_a_print(
        runner, "The scheduler is stopped until the printer starts again, and is still installed."
    )
    if layout.moonraker_services_file is not None:
        remove_service_name(on_disk(root, layout.moonraker_services_file), SERVICE_NAME)
    leave_moonraker(root, layout)
    restart_moonraker(layout, runner)
    remove_include(root, runner)
    remove_boot_hook(root, layout)
    remove_boot_file(root, layout, runner)
    settle_code(request, layout)
    settle_data(request, layout)
    request.report("Print Scheduler is uninstalled. Nothing scheduled will start.")
    if layout.printer_kind == SNAPMAKER_U1:
        request.report("The U1's write layer and its kept Wi-Fi are left as they are.")


def refuse_during_a_print(runner: CommandRunner, done_so_far: str) -> None:
    """Only a print known to be running stops this: a Moonraker that is down is a reason to go on.

    Asked twice, because a print can start while the uninstall works. Refused the second time, the
    scheduler is whole, its page included, since a restart of the printer starts it again.
    """
    if is_busy(runner):
        raise InstallRefusedError(
            f"A print is running, and this restarts Moonraker. {done_so_far} Run this again after "
            "the print."
        )


def is_installed(root: Path, layout: InstallLayout) -> bool:
    if on_disk(root, layout.boot_file).exists():
        return True
    return not layout.from_git_clone and on_disk(root, layout.plugin_dir).exists()


def settle_code(request: UninstallRequest, layout: InstallLayout) -> None:
    if layout.from_git_clone:
        request.report(f"The git clone in {layout.code_dir} is yours to keep or delete.")
        return
    remove_code(on_disk(request.root, layout.code_dir))


def settle_data(request: UninstallRequest, layout: InstallLayout) -> None:
    code_dir = on_disk(request.root, layout.code_dir)
    if not request.remove_data:
        request.report(f"The schedule and the settings are kept in {layout.data_dir}.")
        remove_if_empty(code_dir)
        return
    remove_path(on_disk(request.root, layout.data_dir))
    remove_path(on_disk(request.root, layout.log_file))
    remove_if_empty(code_dir)


def remove_if_empty(folder: Path) -> None:
    if folder.is_dir() and not any(folder.iterdir()):
        folder.rmdir()
