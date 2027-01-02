# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Placing the boot file, and starting and stopping the service, the way each printer does it."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from install_layout import SERVICE_NAME, SNAPMAKER_U1, InstallLayout, on_disk
from refusal import InstallRefusedError
from system_commands import CommandRunner, require_success

U1_BOOT_FILE_MODE = 0o755
UNIT_FILE_MODE = 0o644
SECONDS_BETWEEN_LOOKS = 1.0
LOOKS_AFTER_A_START = 20


def install_boot_file(root: Path, layout: InstallLayout, text: str, runner: CommandRunner) -> None:
    boot_file = on_disk(root, layout.boot_file)
    boot_file.write_text(text, encoding="utf-8")
    if layout.printer_kind == SNAPMAKER_U1:
        boot_file.chmod(U1_BOOT_FILE_MODE)
        return
    boot_file.chmod(UNIT_FILE_MODE)
    require_success(runner.run(["systemctl", "daemon-reload"]), "systemd did not reload its units")
    require_success(
        runner.run(["systemctl", "enable", SERVICE_NAME]), "systemd did not enable the service"
    )


def start_service(layout: InstallLayout, runner: CommandRunner) -> None:
    if layout.printer_kind == SNAPMAKER_U1:
        outcome = runner.run([str(layout.boot_file), "start"])
    else:
        outcome = runner.run(["systemctl", "restart", SERVICE_NAME])
    require_success(outcome, "The service did not start")


def require_an_answer(
    manifest: dict[str, Any], layout: InstallLayout, runner: CommandRunner
) -> None:
    """A service that was started and ended at once is not a running one, so it is asked."""
    port = manifest["install"]["service"][0]["ports"][0]
    question = ["curl", "-s", "-f", "--max-time", "2", f"http://127.0.0.1:{port}/health"]
    for _look in range(LOOKS_AFTER_A_START):
        if runner.run(question).succeeded:
            return
        time.sleep(SECONDS_BETWEEN_LOOKS)
    raise InstallRefusedError(
        f"The scheduler was started and does not answer on port {port}, so what is scheduled may "
        f"not start. Its log says why: {layout.log_file}. Run this again once that is settled."
    )


def stop_service(root: Path, layout: InstallLayout, runner: CommandRunner) -> None:
    """Stops a running copy before its files change. Nothing installed yet is nothing to stop."""
    if not on_disk(root, layout.boot_file).exists():
        return
    if layout.printer_kind == SNAPMAKER_U1:
        outcome = runner.run([str(layout.boot_file), "stop"])
    else:
        outcome = runner.run(["systemctl", "stop", SERVICE_NAME])
    require_success(outcome, "The running service did not stop")


def remove_boot_file(root: Path, layout: InstallLayout, runner: CommandRunner) -> None:
    boot_file = on_disk(root, layout.boot_file)
    if not boot_file.exists():
        return
    if layout.printer_kind == SNAPMAKER_U1:
        boot_file.unlink()
        return
    disabled = runner.run(["systemctl", "disable", SERVICE_NAME])
    require_success(disabled, "systemd did not disable the service")
    boot_file.unlink()
    require_success(runner.run(["systemctl", "daemon-reload"]), "systemd did not reload its units")
