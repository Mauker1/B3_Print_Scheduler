# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The command that starts the service, read from the plugin's own manifest.

The manifest is the one place the service's arguments are written. Bespok3d's daemon fills in its
variables; here the installer fills them in with this install's folders, so the two installs run
the same command and a change to it is made once.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from install_layout import InstallLayout
from refusal import InstallRefusedError
from system_commands import CommandRunner

DAEMON_VARIABLE = "$BESPOK3D"
# The daemon writes the settings beside the package; here they are data, so an update keeps them.
SETTINGS_FILE_VARIABLE = "$BESPOK3D_PLUGINS/print-scheduler/user_vars.json"
PLUGIN_DIR_VARIABLE = "$BESPOK3D_PLUGINS/print-scheduler"
DATA_DIR_VARIABLE = "$BESPOK3D/var/lib/print-scheduler"
# The oldest Python the tests run the service on (.github/workflows/tests.yml).
PYTHON_CHECK = "import sys; sys.exit(sys.version_info < (3, 9))"


def refuse_an_old_python(service_words: list[str], runner: CommandRunner) -> None:
    interpreter = service_words[0]
    if runner.run([interpreter, "-c", PYTHON_CHECK]).succeeded:
        return
    raise InstallRefusedError(
        f"The scheduler needs Python 3.9 or newer, and {interpreter} on this printer is older "
        "or missing. Nothing was changed."
    )


def read_manifest(manifest_file: Path) -> dict[str, Any]:
    try:
        loaded = json.loads(manifest_file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as failure:
        unreadable = f"The plugin's manifest could not be read: {failure}"
        raise InstallRefusedError(unreadable) from failure
    if not isinstance(loaded, dict):
        raise InstallRefusedError("The plugin's manifest is not what this installer expects.")
    return loaded


def plugin_version(manifest: dict[str, Any]) -> str:
    return str(manifest.get("version", "unknown"))


def service_command(manifest: dict[str, Any], layout: InstallLayout) -> list[str]:
    """The service's command line, every variable replaced by a folder of this install."""
    service = manifest["install"]["service"][0]
    words = [str(service["command"]), *(str(argument) for argument in service["args"])]
    # A variable of the daemon's that is left over, and not a dollar sign in a folder's own name.
    placed_words = [placed_word(word, layout) for word in words]
    unknown_words = [word for word in placed_words if DAEMON_VARIABLE in word]
    if unknown_words:
        raise InstallRefusedError(
            f"The manifest names {unknown_words[0]}, which this installer does not know how to "
            "place. The installer is older than the plugin."
        )
    return placed_words


def placed_word(word: str, layout: InstallLayout) -> str:
    return (
        word.replace(SETTINGS_FILE_VARIABLE, str(layout.settings_file))
        .replace(PLUGIN_DIR_VARIABLE, str(layout.plugin_dir))
        .replace(DATA_DIR_VARIABLE, str(layout.data_dir))
    )
