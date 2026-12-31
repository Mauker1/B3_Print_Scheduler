# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The whole install, and the uninstall, on a pretend Snapmaker U1."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from printer_stand_ins import (
    INPUT_EVENT_DAEMON_SCRIPT,
    MOONRAKER_CONF,
    U1_CONF,
    U1_FIRMWARE_CONF,
    U1_MOONRAKER,
    PrinterRun,
    RecordingRunner,
    pretend_u1,
    unpacked_tarball,
)

from boot_hook import HOOK_MARK
from moonraker_files import INCLUDE_LINE
from refusal import InstallRefusedError

BOOT_SCRIPT = "/etc/init.d/S95print-scheduler"
HOOKED_SCRIPT = "/etc/init.d/S99input-event-daemon"
COMPONENT = f"{U1_MOONRAKER}/moonraker/components/scheduled_prints.py"
CODE = "/userdata/print-scheduler"


@pytest.fixture
def u1_run(tmp_path: Path) -> PrinterRun:
    root = pretend_u1(tmp_path / "printer")
    return PrinterRun(root, unpacked_tarball(tmp_path), RecordingRunner())


def test_everything_lasting_is_in_userdata(u1_run: PrinterRun) -> None:
    u1_run.install()

    assert u1_run.file(f"{CODE}/plugin/manifest.json").is_file()
    assert u1_run.file(f"{CODE}/standalone/uninstall.py").is_file()
    assert u1_run.file(f"{CODE}/var/settings.json").is_file()
    assert f"--state {CODE}/var/jobs.json" in u1_run.text(BOOT_SCRIPT)


def test_the_service_starts_at_boot_through_the_stock_script(u1_run: PrinterRun) -> None:
    u1_run.install()

    first, second = u1_run.text(HOOKED_SCRIPT).splitlines()[:2]
    assert first.startswith("#!")
    assert second.endswith(HOOK_MARK) and BOOT_SCRIPT in second
    assert os.access(u1_run.file(BOOT_SCRIPT), os.X_OK)


def test_the_line_goes_into_the_firmwares_copy_too(u1_run: PrinterRun) -> None:
    u1_run.install()

    assert INCLUDE_LINE in u1_run.text(U1_CONF)
    assert u1_run.text(U1_FIRMWARE_CONF) == u1_run.text(U1_CONF)
    assert u1_run.file(COMPONENT).is_symlink()
    assert "/etc/init.d/S61moonraker restart" in u1_run.runner.commands
    assert not any(command.startswith("systemctl") for command in u1_run.runner.commands)


def test_the_write_layer_is_never_turned_on_without_a_yes(tmp_path: Path) -> None:
    root = pretend_u1(tmp_path / "printer", write_layer_on=False)
    run = PrinterRun(root, unpacked_tarball(tmp_path), RecordingRunner())
    run.approve_write_layer = False

    with pytest.raises(InstallRefusedError, match="write layer"):
        run.install()

    assert not run.file("/oem/.debug").exists()
    assert run.text(U1_CONF) == MOONRAKER_CONF
    assert not run.file(CODE).exists()


def test_a_yes_keeps_the_wifi_before_the_layer_goes_on(tmp_path: Path) -> None:
    root = pretend_u1(tmp_path / "printer", write_layer_on=False)
    run = PrinterRun(root, unpacked_tarball(tmp_path), RecordingRunner())

    run.install()

    assert run.file("/oem/.debug").exists()
    assert "network=" in run.text("/userdata/cfg/wpa_config.conf")


def test_it_refuses_beside_bespok3ds_copy(u1_run: PrinterRun) -> None:
    u1_run.file("/userdata/bespok3d/usr/local/plugins/print-scheduler").mkdir(parents=True)

    with pytest.raises(InstallRefusedError, match="Bespok3d has this plugin"):
        u1_run.install()

    assert not u1_run.file(CODE).exists()


def test_the_installed_copy_repairs_itself_after_a_firmware_update(u1_run: PrinterRun) -> None:
    u1_run.install()
    for lost in (BOOT_SCRIPT, COMPONENT):
        u1_run.file(lost).unlink()
    u1_run.file(HOOKED_SCRIPT).write_text(INPUT_EVENT_DAEMON_SCRIPT, encoding="utf-8")
    u1_run.source_root = u1_run.file(CODE)

    u1_run.install()

    assert u1_run.file(BOOT_SCRIPT).is_file()
    assert u1_run.file(COMPONENT).is_symlink()
    assert HOOK_MARK in u1_run.text(HOOKED_SCRIPT)


def test_the_uninstall_leaves_the_stock_files_as_they_were(u1_run: PrinterRun) -> None:
    u1_run.install()
    u1_run.uninstall()

    assert u1_run.text(HOOKED_SCRIPT) == INPUT_EVENT_DAEMON_SCRIPT
    assert u1_run.text(U1_CONF) == MOONRAKER_CONF
    assert u1_run.text(U1_FIRMWARE_CONF) == MOONRAKER_CONF
    assert not u1_run.file(COMPONENT).is_symlink()
    assert not u1_run.file(BOOT_SCRIPT).exists()
    assert u1_run.file(f"{CODE}/var/settings.json").is_file()
