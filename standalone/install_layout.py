# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where an install goes on each kind of printer, and how to tell which kind this one is.

Every path here is a path on the printer. `on_disk` turns one into the file behind it, which is
the same path on a printer and a path under a folder in the tests.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, replace
from pathlib import Path, PurePosixPath

from refusal import InstallRefusedError
from system_commands import CommandRunner

SERVICE_NAME = "print-scheduler"
SNAPMAKER_U1 = "snapmaker-u1"
KLIPPER_HOST = "klipper-host"

# The stock U1's overlay script; nothing else ships it.
U1_OVERLAY_SCRIPT = PurePosixPath("/etc/init.d/S01aoverlayfs")
U1_USERDATA = PurePosixPath("/userdata")
U1_CONFIG = PurePosixPath("/home/lava/printer_data/config")
# The firmware's own copy, which it puts back over the live one at boot while the screen's Advanced
# mode is off.
U1_FIRMWARE_CONFIG_COPY = PurePosixPath("/home/lava/origin_printer_data/config")
U1_MOONRAKER = PurePosixPath("/home/lava/moonraker")
# Bespok3d's copy of this plugin on a U1. The two installs are one or the other, never both.
BESPOK3D_COPY = PurePosixPath("/userdata/bespok3d/usr/local/plugins/print-scheduler")
PASSWD_HOME_FIELD = 5


@dataclass(frozen=True)
class InstallLayout:
    """Every place an install touches, as paths on the printer."""

    printer_kind: str
    code_dir: PurePosixPath
    data_dir: PurePosixPath
    log_file: PurePosixPath
    boot_file: PurePosixPath
    service_owner: str
    moonraker_services_file: PurePosixPath | None
    # Moonraker's own source folder, which is a git clone on most Klipper hosts.
    moonraker_dir: PurePosixPath
    # Where `moonraker.conf` is, and the firmware's own copy of that folder where there is one.
    config_dir: PurePosixPath
    firmware_config_copy_dir: PurePosixPath | None
    # Whether the code runs from a git clone, which Moonraker's update manager can then update.
    from_git_clone: bool = False

    @property
    def plugin_dir(self) -> PurePosixPath:
        return self.code_dir / "plugin"

    @property
    def settings_file(self) -> PurePosixPath:
        return self.data_dir / "settings.json"


def on_disk(root: Path, printer_path: PurePosixPath) -> Path:
    """The file behind a printer path: itself on a printer, under `root` in the tests."""
    return root / printer_path.relative_to("/")


def on_printer(root: Path, file: Path) -> PurePosixPath:
    """The other way round: the printer path of a file."""
    return PurePosixPath("/") / file.resolve().relative_to(root.resolve())


def followed(root: Path, link_or_file: Path) -> Path:
    """One symbolic link followed, with an absolute target kept under `root`."""
    if not link_or_file.is_symlink():
        return link_or_file
    target = os.readlink(link_or_file)
    if target.startswith("/"):
        return on_disk(root, PurePosixPath(target))
    return link_or_file.parent / target


def u1_layout() -> InstallLayout:
    code_dir = U1_USERDATA / SERVICE_NAME
    return InstallLayout(
        printer_kind=SNAPMAKER_U1,
        code_dir=code_dir,
        data_dir=code_dir / "var",
        log_file=code_dir / "var" / f"{SERVICE_NAME}.log",
        boot_file=PurePosixPath(f"/etc/init.d/S95{SERVICE_NAME}"),
        service_owner="root",
        moonraker_services_file=None,
        moonraker_dir=U1_MOONRAKER,
        config_dir=U1_CONFIG,
        firmware_config_copy_dir=U1_FIRMWARE_CONFIG_COPY,
    )


def klipper_host_layout(
    klipper_user: str, home: PurePosixPath, moonraker_dir: PurePosixPath
) -> InstallLayout:
    printer_data = home / "printer_data"
    return InstallLayout(
        printer_kind=KLIPPER_HOST,
        code_dir=home / SERVICE_NAME,
        data_dir=printer_data / SERVICE_NAME,
        log_file=printer_data / "logs" / f"{SERVICE_NAME}.log",
        boot_file=PurePosixPath(f"/etc/systemd/system/{SERVICE_NAME}.service"),
        service_owner=klipper_user,
        moonraker_services_file=printer_data / "moonraker.asvc",
        moonraker_dir=moonraker_dir,
        config_dir=printer_data / "config",
        firmware_config_copy_dir=None,
    )


def detect_layout(root: Path, runner: CommandRunner, source_root: Path) -> InstallLayout:
    """A U1 by its overlay script; otherwise a host whose Klipper runs under its own user."""
    if on_disk(root, U1_OVERLAY_SCRIPT).is_file() and on_disk(root, U1_USERDATA).is_dir():
        return u1_layout()
    klipper_user = klipper_service_user(runner)
    home = home_of(klipper_user, runner)
    if not on_disk(root, home / "printer_data").is_dir():
        raise InstallRefusedError(
            f"Klipper runs as {klipper_user}, but {home}/printer_data does not exist, so the "
            "installer does not know where Moonraker keeps its files."
        )
    layout = klipper_host_layout(klipper_user, home, moonraker_folder(home, runner))
    if is_git_clone(source_root):
        layout = replace(layout, code_dir=on_printer(root, source_root))
    return replace(layout, from_git_clone=is_git_clone(on_disk(root, layout.code_dir)))


def is_git_clone(folder: Path) -> bool:
    return (folder / ".git").exists()


def klipper_service_user(runner: CommandRunner) -> str:
    klipper_user = service_property(runner, "User", "klipper")
    if klipper_user:
        return klipper_user
    raise InstallRefusedError(
        "This is neither a Snapmaker U1 nor a printer whose Klipper runs as the systemd service "
        "`klipper` under its own user, so the installer does not know where anything goes. "
        "Several printers on one computer (klipper-1, klipper-2) are not supported yet."
    )


def moonraker_folder(home: PurePosixPath, runner: CommandRunner) -> PurePosixPath:
    """The folder Moonraker's own service works in, or the usual one when it names none."""
    working_directory = service_property(runner, "WorkingDirectory", "moonraker")
    if working_directory.startswith("/") and working_directory != "/":
        return PurePosixPath(working_directory)
    return home / "moonraker"


def service_property(runner: CommandRunner, name: str, service: str) -> str:
    outcome = runner.run(["systemctl", "show", f"--property={name}", "--value", service])
    return outcome.output.strip() if outcome.succeeded else ""


def home_of(user: str, runner: CommandRunner) -> PurePosixPath:
    outcome = runner.run(["getent", "passwd", user])
    fields = outcome.output.strip().split(":")
    if outcome.succeeded and len(fields) > PASSWD_HOME_FIELD and fields[PASSWD_HOME_FIELD]:
        return PurePosixPath(fields[PASSWD_HOME_FIELD])
    raise InstallRefusedError(f"The home folder of {user}, who runs Klipper, could not be read.")


def refuse_over_a_clone(root: Path, layout: InstallLayout, source_root: Path) -> None:
    """A tarball never replaces the files of a git clone, which may hold somebody's own changes."""
    code_dir = on_disk(root, layout.code_dir)
    if not is_git_clone(code_dir) or code_dir.resolve() == source_root.resolve():
        return
    raise InstallRefusedError(
        f"There is a git clone in {layout.code_dir}, and installing from here would replace its "
        f"files. Run its own installer, {layout.code_dir}/standalone/install.py, or rename that "
        "folder first. Nothing was changed."
    )


def refuse_beside_bespok3d(root: Path) -> None:
    if not on_disk(root, BESPOK3D_COPY).exists():
        return
    raise InstallRefusedError(
        "Bespok3d has this plugin installed already. Uninstall it in the Bespok3d app first: the "
        "two would share the port and the web addresses, and each would start the same prints."
    )
