# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Asking Moonraker what the printer is doing, and restarting it when the printer is idle.

Moonraker reads its config and its components only when it starts, so an install restarts it, and
the installer asks first whether a print is running. Afterwards it asks Moonraker whether the
component loaded, because a Moonraker that does not come back takes the whole web interface with it.
The requests go to the printer's own loopback through `curl`, behind the same command seam as
everything else.
"""

from __future__ import annotations

import json
import time
from typing import Any

from install_layout import SNAPMAKER_U1, InstallLayout
from refusal import InstallRefusedError
from system_commands import CommandRunner, require_success

MOONRAKER = "http://127.0.0.1:7125"
STATE_QUERY = f"{MOONRAKER}/printer/objects/query?print_stats=state"
INFO_QUERY = f"{MOONRAKER}/server/info"
COMPONENT_NAME = "scheduled_prints"
BUSY_STATES = frozenset({"printing", "paused"})
HTTP_UNAUTHORIZED = 401

U1_MOONRAKER_SCRIPT = "/etc/init.d/S61moonraker"
SECONDS_BETWEEN_LOOKS = 2.0
# Moonraker answers within seconds of a start; a small board that is busy can take far longer.
LOOKS_AFTER_A_RESTART = 45
ANSWERS_THAT_SETTLE_IT = 10


def asked(runner: CommandRunner, address: str) -> dict[str, Any] | None:
    """Moonraker's answer, or None when there was none to read."""
    outcome = runner.run(["curl", "-s", "--max-time", "5", address])
    if not outcome.succeeded:
        return None
    try:
        answer = json.loads(outcome.output)
    except ValueError:
        return None
    return answer if isinstance(answer, dict) else None


def refuse_unless_idle(runner: CommandRunner) -> None:
    """Stop, before anything has changed, unless the printer is known not to be printing."""
    answer = asked(runner, STATE_QUERY)
    if answer is None:
        raise InstallRefusedError(
            f"Moonraker did not answer at {MOONRAKER}, so it is not known whether a print is "
            "running. Nothing was changed. Run this again once Moonraker is up."
        )
    if error_code(answer) == HTTP_UNAUTHORIZED:
        raise InstallRefusedError(
            "Moonraker asks this printer itself for a login, and the scheduler has none to give. "
            "Add 127.0.0.1 to trusted_clients in the [authorization] section of moonraker.conf, "
            "restart Moonraker and run this again. Nothing was changed."
        )
    state = print_state(answer)
    if state in BUSY_STATES:
        raise InstallRefusedError(
            f"A print is {state}, and this restarts Moonraker. Nothing was changed. Run this "
            "again after the print."
        )


def is_busy(runner: CommandRunner) -> bool:
    """Whether a print is known to be running. No answer is not a yes."""
    return print_state(asked(runner, STATE_QUERY) or {}) in BUSY_STATES


def error_code(answer: dict[str, Any]) -> int | None:
    error = answer.get("error")
    return error.get("code") if isinstance(error, dict) else None


def print_state(answer: dict[str, Any]) -> str:
    """Klipper's print state, or an empty text while Klipper has none to give."""
    try:
        return str(answer["result"]["status"]["print_stats"]["state"])
    except (KeyError, TypeError):
        return ""


def restart_moonraker(layout: InstallLayout, runner: CommandRunner) -> None:
    command = ["systemctl", "restart", "moonraker"]
    if layout.printer_kind == SNAPMAKER_U1:
        command = [U1_MOONRAKER_SCRIPT, "restart"]
    require_success(runner.run(command), "Moonraker did not restart")


def component_problem(runner: CommandRunner) -> str | None:
    """Why the component is not there after a restart, or None once it is.

    One answer without it proves nothing: a U1's boot script does not wait for the old Moonraker to
    end, so the first answers can still be the old one's.
    """
    problem = "Moonraker did not come back after the restart"
    answers_without_it = 0
    for _look in range(LOOKS_AFTER_A_RESTART):
        answer = asked(runner, INFO_QUERY)
        if answer is not None and "result" in answer:
            found = problem_in(answer["result"])
            if found is None:
                return None
            problem = found
            answers_without_it += 1
        if answers_without_it == ANSWERS_THAT_SETTLE_IT:
            return problem
        time.sleep(SECONDS_BETWEEN_LOOKS)
    return problem


def problem_in(server_info: dict[str, Any]) -> str | None:
    if COMPONENT_NAME in server_info.get("failed_components", []):
        return f"Moonraker could not load the {COMPONENT_NAME} component (its log says why)"
    if COMPONENT_NAME not in server_info.get("components", []):
        return f"Moonraker started without the {COMPONENT_NAME} component"
    return None
