# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Running the printer's own commands (nginx, systemctl, the boot script) behind one seam.

The tests replace the runner with one that records what would have run, so nothing in the test
suite ever reloads a real nginx or starts a real service.
"""

from __future__ import annotations

import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from refusal import InstallRefusedError

COMMAND_TIMEOUT_SECONDS = 120
COMMAND_NOT_RUN = 127


@dataclass(frozen=True)
class CommandOutcome:
    """What a command answered: its exit status and its output, errors included."""

    exit_status: int
    output: str

    @property
    def succeeded(self) -> bool:
        return self.exit_status == 0


class CommandRunner(Protocol):
    def run(self, command: Sequence[str]) -> CommandOutcome: ...


class PrinterCommands:
    """Runs a command on this machine. A command that cannot start is a failure, never a crash."""

    def run(self, command: Sequence[str]) -> CommandOutcome:
        try:
            completed = subprocess.run(
                list(command),
                capture_output=True,
                text=True,
                timeout=COMMAND_TIMEOUT_SECONDS,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as failure:
            return CommandOutcome(COMMAND_NOT_RUN, str(failure))
        return CommandOutcome(completed.returncode, completed.stdout + completed.stderr)


def require_success(outcome: CommandOutcome, what_failed: str) -> None:
    """Stop with the command's own words when it failed."""
    if outcome.succeeded:
        return
    raise InstallRefusedError(f"{what_failed}:\n{outcome.output.strip()}")
