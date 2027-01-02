# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The file that starts the service at boot: a SysV script on a U1, a systemd unit elsewhere.

Both are templates in `templates/`, written for this repo, with `@@NAME@@` marks the only thing
filled in. Edit them as the files they are.
"""

from __future__ import annotations

import shlex
from pathlib import Path

from install_layout import SERVICE_NAME, SNAPMAKER_U1, InstallLayout
from refusal import InstallRefusedError

TEMPLATES = Path(__file__).resolve().parent / "templates"
U1_BOOT_TEMPLATE = TEMPLATES / "u1-boot-script.sh"
KLIPPER_HOST_UNIT_TEMPLATE = TEMPLATES / "klipper-host.service"
# /run is a tmpfs on the U1 (measured, 2026-11-27), so a stale pid file cannot outlive a reboot.
U1_PID_FILE = f"/run/{SERVICE_NAME}.pid"
TEMPLATE_MARK = "@@"
QUOTED_BY_SYSTEMD = "\\\"';"


def boot_file_text(layout: InstallLayout, service_words: list[str]) -> str:
    if layout.printer_kind == SNAPMAKER_U1:
        return u1_boot_script_text(U1_PID_FILE, str(layout.log_file), service_words)
    return filled_template(
        KLIPPER_HOST_UNIT_TEMPLATE,
        {
            "SERVICE_OWNER": layout.service_owner,
            "SERVICE_COMMAND": " ".join(systemd_word(word) for word in service_words),
            "LOG_FILE": without_specifiers(str(layout.log_file)),
        },
    )


def systemd_word(word: str) -> str:
    """One word of an `ExecStart` line, for systemd's own reading of it, which is not a shell's.

    It replaces `%n` and the like, and `$NAME`, inside quotes too, so each sign is doubled.
    """
    literal = without_specifiers(word).replace("$", "$$")
    if not any(sign.isspace() or sign in QUOTED_BY_SYSTEMD for sign in literal):
        return literal
    escaped = literal.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def without_specifiers(text: str) -> str:
    return text.replace("%", "%%")


def u1_boot_script_text(pid_file: str, log_file: str, service_words: list[str]) -> str:
    """The U1's boot script, with the service's command and where its pid and output go."""
    return filled_template(
        U1_BOOT_TEMPLATE,
        {"PID_FILE": pid_file, "LOG_FILE": log_file, "SERVICE_WORDS": shlex.join(service_words)},
    )


def filled_template(template: Path, values: dict[str, str]) -> str:
    text = template.read_text(encoding="utf-8")
    for name, value in values.items():
        text = text.replace(f"{TEMPLATE_MARK}{name}{TEMPLATE_MARK}", value)
    if TEMPLATE_MARK in text:
        raise InstallRefusedError(f"{template.name} has a mark the installer does not fill.")
    return text
