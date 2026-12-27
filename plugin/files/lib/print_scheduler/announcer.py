# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Telling Moonraker's clients that the schedule changed.

On a thread of its own, because the schedule says it changed while holding its lock, and on the
same path that starts prints. A Moonraker that is slow to answer must never be the reason a job
started late, so saying it changed only raises a flag, and this thread does the talking.

Nothing here is retried. An announcement that did not arrive means Moonraker was not there, and
every client reads the schedule afresh when Moonraker comes back.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from http import HTTPStatus
from http.client import HTTPException
from urllib.error import HTTPError

_log = logging.getLogger("bespok3d.print_scheduler")

NO_COMPONENT = "this Moonraker has no scheduled_prints component"


class ScheduleAnnouncer:
    """Passes on that something changed, once per burst of changes."""

    def __init__(self, announce: Callable[[], None]) -> None:
        self._announce = announce
        self._changed = threading.Event()
        # The last problem logged, so a printer without the component is one line in the log and
        # not one line per change.
        self._logged_problem: str | None = None

    def schedule_changed(self) -> None:
        """Note a change. Returns at once, whatever Moonraker is doing."""
        self._changed.set()

    def keep_announcing(self) -> None:
        """Announce every change from now on. Runs until the process ends."""
        while True:
            self.announce_next()

    def announce_next(self) -> None:
        """Wait for a change, then announce it and whatever came with it."""
        self._changed.wait()
        # Cleared before announcing, so a change that arrives meanwhile is announced as well.
        self._changed.clear()
        problem = self._problem_announcing()
        if problem is not None and problem != self._logged_problem:
            _log.info("clients of Moonraker are not told of changes: %s", problem)
        self._logged_problem = problem

    def _problem_announcing(self) -> str | None:
        try:
            self._announce()
        except HTTPError as refused:
            missing = refused.code == HTTPStatus.NOT_FOUND
            return NO_COMPONENT if missing else str(refused)
        except (OSError, HTTPException, ValueError) as unreachable:
            return str(unreachable)
        return None
