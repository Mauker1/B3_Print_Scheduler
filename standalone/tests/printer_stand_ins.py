# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pretend printers under a folder, and a command runner that only records.

The U1 is shaped on a stock Snapmaker U1 and the host on a Raspberry Pi with Mainsail, both as
measured: the overlay script, `/userdata`, the `fluidd` site behind a relative link and the
`apiserver` upstream in `conf.d` for the one; a Klipper user, `printer_data` with its
`moonraker.asvc`, and a `mainsail` site behind an absolute link for the other.
"""

from __future__ import annotations

import json
import os
import shutil
import tarfile
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from build_tarball import build_standalone_tarball
from install_steps import InstallRequest, install
from moonraker_requests import INFO_QUERY, STATE_QUERY
from system_commands import CommandOutcome
from uninstall_steps import UninstallRequest, uninstall

REPO_ROOT = Path(__file__).resolve().parents[2]
HOST_USER = "maker"
HOST_HOME = f"/home/{HOST_USER}"
HOST_CONF = f"{HOST_HOME}/printer_data/config/moonraker.conf"
HOST_MOONRAKER = f"{HOST_HOME}/moonraker"
U1_CONF = "/home/lava/printer_data/config/moonraker.conf"
U1_FIRMWARE_CONF = "/home/lava/origin_printer_data/config/moonraker.conf"
U1_MOONRAKER = "/home/lava/moonraker"
STATE_COMMAND = f"curl -s --max-time 5 {STATE_QUERY}"
HEALTH_COMMAND = "curl -s -f --max-time 2 http://127.0.0.1:8095/health"
INFO_COMMAND = f"curl -s --max-time 5 {INFO_QUERY}"

MOONRAKER_CONF = "[server]\nhost: 0.0.0.0\n\n[authorization]\ntrusted_clients:\n    127.0.0.0/8\n"
EXCLUDE = "# git ls-files --others --exclude-from=.git/info/exclude\n"
ASVC = "klipper_mcu\nwebcamd\nmoonraker\n"
MOONRAKER_SITE = """server {
    listen 80;

    location /websocket {
        proxy_pass http://apiserver/websocket;
    }
}
"""
UPSTREAMS = "upstream apiserver {\n    server 127.0.0.1:7125;\n}\n"
WIFI_CONFIG = 'ctrl_interface=/var/run/wpa_supplicant\nnetwork={\n    ssid="example"\n}\n'
# The stock script's shape.
INPUT_EVENT_DAEMON_SCRIPT = """#! /bin/sh

[ -f /usr/bin/input-event-daemon ] || exit 0

case "$1" in
  start)
\tinput-event-daemon
\t;;
esac
"""


def answered(result: dict[str, object]) -> CommandOutcome:
    return CommandOutcome(0, json.dumps({"result": result}))


def printing(state: str) -> CommandOutcome:
    return answered({"status": {"print_stats": {"state": state}}})


def moonraker_has(*components: str, failed: Sequence[str] = ()) -> CommandOutcome:
    return answered({"components": list(components), "failed_components": list(failed)})


def idle_printer() -> dict[str, CommandOutcome]:
    return {
        STATE_COMMAND: printing("standby"),
        INFO_COMMAND: moonraker_has("file_manager", "scheduled_prints"),
    }


@dataclass
class RecordingRunner:
    """Answers every command with success unless told otherwise, and keeps the list.

    `after` names a command and the answers that change once it has run.
    """

    answers: dict[str, CommandOutcome] = field(default_factory=idle_printer)
    after: dict[str, dict[str, CommandOutcome]] = field(default_factory=dict)
    commands: list[str] = field(default_factory=list)

    def run(self, command: Sequence[str]) -> CommandOutcome:
        command_line = " ".join(command)
        self.commands.append(command_line)
        outcome = self.answers.get(command_line, CommandOutcome(0, ""))
        self.answers.update(self.after.get(command_line, {}))
        return outcome


@dataclass
class PrinterRun:
    """An install and an uninstall on one pretend printer, with what they said kept."""

    root: Path
    source_root: Path
    runner: RecordingRunner
    approve_write_layer: bool = True
    reports: list[str] = field(default_factory=list)

    def install(self) -> None:
        install(
            InstallRequest(
                root=self.root,
                source_root=self.source_root,
                runner=self.runner,
                approve_write_layer=lambda: self.approve_write_layer,
                report=self.reports.append,
            )
        )

    def uninstall(self, remove_data: bool = False) -> None:
        uninstall(
            UninstallRequest(
                root=self.root,
                source_root=self.source_root,
                runner=self.runner,
                remove_data=remove_data,
                report=self.reports.append,
            )
        )

    def file(self, printer_path: str) -> Path:
        return self.root / printer_path.lstrip("/")

    def text(self, printer_path: str) -> str:
        return self.file(printer_path).read_text(encoding="utf-8")


def write_file(root: Path, printer_path: str, text: str) -> Path:
    file = root / printer_path.lstrip("/")
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text, encoding="utf-8")
    return file


def nginx_files(root: Path, site_name: str, absolute_link: bool) -> None:
    write_file(root, "/etc/nginx/nginx.conf", "http {\n}\n")
    write_file(root, "/etc/nginx/conf.d/upstreams.conf", UPSTREAMS)
    write_file(root, f"/etc/nginx/sites-available/{site_name}", MOONRAKER_SITE)
    enabled = root / "etc/nginx/sites-enabled"
    enabled.mkdir(parents=True, exist_ok=True)
    absolute_target = f"/etc/nginx/sites-available/{site_name}"
    relative_target = f"../sites-available/{site_name}"
    os.symlink(absolute_target if absolute_link else relative_target, enabled / site_name)


def moonraker_source(root: Path, moonraker_dir: str) -> None:
    write_file(root, f"{moonraker_dir}/moonraker/components/history.py", "")


def pretend_u1(root: Path, write_layer_on: bool = True) -> Path:
    write_file(root, "/etc/init.d/S01aoverlayfs", "#!/bin/sh\n")
    write_file(root, "/etc/init.d/S99input-event-daemon", INPUT_EVENT_DAEMON_SCRIPT)
    write_file(root, "/etc/wpa_supplicant.conf", "ctrl_interface=/var/run/wpa_supplicant\n")
    write_file(root, "/oem/printer_data/gui/wpa_supplicant.conf", WIFI_CONFIG)
    (root / "userdata").mkdir(parents=True)
    if write_layer_on:
        (root / "oem/.debug").touch()
    nginx_files(root, "fluidd", absolute_link=False)
    moonraker_source(root, U1_MOONRAKER)
    write_file(root, U1_CONF, MOONRAKER_CONF)
    write_file(root, U1_FIRMWARE_CONF, MOONRAKER_CONF)
    return root


def pretend_klipper_host(root: Path) -> RecordingRunner:
    write_file(root, f"{HOST_HOME}/printer_data/moonraker.asvc", ASVC)
    (root / "etc/systemd/system").mkdir(parents=True)
    nginx_files(root, "mainsail", absolute_link=True)
    moonraker_source(root, HOST_MOONRAKER)
    write_file(root, f"{HOST_MOONRAKER}/.git/info/exclude", EXCLUDE)
    write_file(root, HOST_CONF, MOONRAKER_CONF)
    known = {
        "systemctl show --property=User --value klipper": CommandOutcome(0, f"{HOST_USER}\n"),
        "systemctl show --property=WorkingDirectory --value moonraker": CommandOutcome(
            0, f"{HOST_MOONRAKER}\n"
        ),
        f"getent passwd {HOST_USER}": CommandOutcome(
            0, f"{HOST_USER}:x:1000:1000::{HOST_HOME}:/bin/bash\n"
        ),
    }
    return RecordingRunner(answers=idle_printer() | known)


def unpacked_tarball(work_dir: Path) -> Path:
    """The real tarball of this repo, built and unpacked as a person would on the printer."""
    tarball = build_standalone_tarball(REPO_ROOT, work_dir / "dist")
    with tarfile.open(tarball) as archive:
        archive.extractall(work_dir / "unpacked", filter="data")
    return next((work_dir / "unpacked").iterdir())


def git_clone(root: Path, work_dir: Path) -> Path:
    """The same files where a person's `git clone` puts them, with the folder git leaves."""
    clone = root / HOST_HOME.lstrip("/") / "print-scheduler"
    shutil.copytree(unpacked_tarball(work_dir), clone)
    (clone / ".git").mkdir()
    return clone
