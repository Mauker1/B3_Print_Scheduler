# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The install, as a list of named steps.

Everything that can refuse without changing anything runs first. Then the order keeps the printer
whole if a step fails: the code before the web line, the web line (tested by nginx and undone if
refused) before the boot file, the service started and heard from, and Moonraker last, because its
restart is the one step that takes the web interface away for a moment. If Moonraker does not come
back with the component, the scheduler's part is taken out of it and it is restarted once more. That
is so for a later install as well: the code is the new one by then, so there is no older part to go
back to, and a Moonraker that works matters more than a schedule inside it.

A print can start while this runs, a scheduled one most of all, since the service looks at its
schedule as soon as it starts. So the printer is asked again before each restart of Moonraker.

When a step fails after the running scheduler was stopped, the one that was there is started again,
and the reason says whether it was seen running: one that is off starts nothing, silently.

Running it again updates the code and keeps the schedule and the settings; on a U1 after a firmware
update it is also the repair.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from boot_files import boot_file_text
from boot_hook import add_boot_hook, check_boot_hook
from code_placement import place_code
from install_layout import (
    SERVICE_NAME,
    SNAPMAKER_U1,
    InstallLayout,
    detect_layout,
    on_disk,
    refuse_beside_bespok3d,
    refuse_over_a_clone,
)
from moonraker_files import (
    CONFIG_FILE_NAME,
    check_moonraker_files,
    join_moonraker,
    leave_moonraker,
)
from moonraker_requests import (
    component_problem,
    is_busy,
    refuse_unless_idle,
    restart_moonraker,
)
from moonraker_services import add_service_name
from nginx_include import add_include
from nginx_site import moonraker_site, require_apiserver_upstream
from refusal import InstallRefusedError
from service_command import (
    plugin_version,
    read_manifest,
    refuse_an_old_python,
    service_command,
)
from service_control import (
    install_boot_file,
    require_an_answer,
    start_service,
    stop_service,
)
from settings_file import write_default_settings
from system_commands import CommandRunner, require_success
from write_layer import turn_write_layer_on, write_layer_is_on

MANIFEST = PurePosixPath("plugin/manifest.json")
LOCATION_FILE = PurePosixPath("files/etc/nginx/locations/print-scheduler.conf")


@dataclass(frozen=True)
class InstallRequest:
    root: Path
    source_root: Path
    runner: CommandRunner
    approve_write_layer: Callable[[], bool]
    report: Callable[[str], None]


def install(request: InstallRequest) -> None:
    root, runner = request.root, request.runner
    layout = detect_layout(root, runner, request.source_root)
    manifest = read_manifest(request.source_root / MANIFEST)
    service_words = service_command(manifest, layout)
    refuse_an_old_python(service_words, runner)
    refuse_over_a_clone(root, layout, request.source_root)
    refuse_what_cannot_work(root, layout, runner)
    open_write_layer(request, layout)
    was_installed = on_disk(root, layout.boot_file).exists()
    stop_service(root, layout, runner)
    try:
        put_everything_in_place(request, layout, manifest, service_words)
    except (InstallRefusedError, OSError) as failure:
        if not was_installed:
            raise
        afterwards = started_again(manifest, layout, runner)
        raise InstallRefusedError(f"{failure}\n{afterwards}") from failure
    start_service(layout, runner)
    require_an_answer(manifest, layout, runner)
    settle_moonraker(request, layout)
    request.report(
        f"Print Scheduler {plugin_version(manifest)} is installed and running. Its page is "
        "/print-scheduler/ on this printer's web address."
    )
    request.report(f"Its settings are in {layout.settings_file}.")


def put_everything_in_place(
    request: InstallRequest,
    layout: InstallLayout,
    manifest: dict[str, Any],
    service_words: list[str],
) -> None:
    root, runner = request.root, request.runner
    place(request, layout)
    prepare_data(request, layout)
    write_default_settings(on_disk(root, layout.settings_file), manifest)
    give_to_service_owner(request, layout)
    add_include(root, layout.plugin_dir / LOCATION_FILE, runner)
    install_boot_file(root, layout, boot_file_text(layout, service_words), runner)
    add_boot_hook(root, layout)
    if layout.moonraker_services_file is not None:
        add_service_name(on_disk(root, layout.moonraker_services_file), SERVICE_NAME)


def started_again(manifest: dict[str, Any], layout: InstallLayout, runner: CommandRunner) -> str:
    """Starts the scheduler an unfinished update had stopped, and says how that went."""
    try:
        start_service(layout, runner)
        require_an_answer(manifest, layout, runner)
    except InstallRefusedError:
        return (
            "The scheduler could not be seen running again, so what is scheduled may or may not "
            "start. Run the installer again once this is settled."
        )
    return "The scheduler was started again, so what is scheduled still starts."


def refuse_what_cannot_work(root: Path, layout: InstallLayout, runner: CommandRunner) -> None:
    refuse_beside_bespok3d(root)
    moonraker_site(root)
    require_apiserver_upstream(root)
    check_boot_hook(root, layout)
    check_moonraker_files(root, layout)
    refuse_unless_idle(runner)


def open_write_layer(request: InstallRequest, layout: InstallLayout) -> None:
    if layout.printer_kind != SNAPMAKER_U1 or write_layer_is_on(request.root):
        return
    if not request.approve_write_layer():
        raise InstallRefusedError(
            "The service cannot start at boot on a U1 without its write layer, so nothing was "
            "changed. Run the installer again and answer yes to install."
        )
    request.report(turn_write_layer_on(request.root))
    request.report("The write layer is on. A firmware update turns it off: run this again then.")


def place(request: InstallRequest, layout: InstallLayout) -> None:
    placed = place_code(request.source_root, on_disk(request.root, layout.code_dir))
    if not placed:
        request.report(f"The scheduler runs from {layout.code_dir}, where it is now.")


def prepare_data(request: InstallRequest, layout: InstallLayout) -> None:
    on_disk(request.root, layout.data_dir).mkdir(parents=True, exist_ok=True)
    log_file = on_disk(request.root, layout.log_file)
    log_file.parent.mkdir(parents=True, exist_ok=True)
    log_file.touch()


def give_to_service_owner(request: InstallRequest, layout: InstallLayout) -> None:
    owned_paths = [str(layout.code_dir), str(layout.data_dir), str(layout.log_file)]
    give_to_owner(request.runner, layout, owned_paths)


def give_to_owner(runner: CommandRunner, layout: InstallLayout, paths: list[str]) -> None:
    if layout.service_owner == "root":
        return
    chowned = runner.run(["chown", "-R", f"{layout.service_owner}:", *paths])
    require_success(chowned, f"The files could not be given to {layout.service_owner}")


def settle_moonraker(request: InstallRequest, layout: InstallLayout) -> None:
    if is_busy(request.runner):
        raise InstallRefusedError(
            "A print started during the install, so Moonraker was not restarted. The scheduler and "
            "its own page are installed and work. Run the installer again after the print: it "
            "restarts Moonraker, which the schedule inside Fluidd or Mainsail needs."
        )
    join_moonraker(request.root, layout)
    give_to_owner(request.runner, layout, [str(layout.config_dir / CONFIG_FILE_NAME)])
    request.report("Moonraker is restarting to load the scheduler's component.")
    problem = restart_problem(layout, request.runner) or component_problem(request.runner)
    if problem is None:
        return
    leave_moonraker(request.root, layout)
    raise InstallRefusedError(
        f"{problem}, so the scheduler's part was taken out of Moonraker again, and "
        f"{restarted_without_it(layout, request.runner)}. "
        "The scheduler and its own page are installed and work; what is missing is the schedule "
        "inside Moonraker, which a card in Fluidd or Mainsail needs. Running the installer again "
        "tries it once more."
    )


def restarted_without_it(layout: InstallLayout, runner: CommandRunner) -> str:
    """The restart after the scheduler's part was taken out, and how that went."""
    if is_busy(runner):
        return "it has to be restarted by hand after the print that has started"
    if restart_problem(layout, runner) is None:
        return "it was restarted"
    return "it has to be restarted by hand"


def restart_problem(layout: InstallLayout, runner: CommandRunner) -> str | None:
    """Restarts Moonraker. What went wrong, in the words of the command, or None."""
    try:
        restart_moonraker(layout, runner)
    except InstallRefusedError as refusal:
        return str(refusal)
    return None
