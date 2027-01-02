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
from collections.abc import Callable, Sequence
from http import HTTPStatus
from http.client import HTTPException
from urllib.error import HTTPError

_log = logging.getLogger("bespok3d.print_scheduler")

NO_COMPONENT = "this Moonraker has no scheduled_prints component"

# How long to wait before each further try. A client that stays connected is told once, so an
# announcement lost to a busy Moonraker leaves it on an old schedule. A Moonraker that is down for
# longer than this ends its clients' connections, and they read the schedule afresh on return.
RETRY_AFTER_SECONDS = (2.0, 5.0, 15.0, 30.0)


class ScheduleAnnouncer:
    """Passes on that something changed, once per burst of changes."""

    def __init__(
        self,
        announce: Callable[[], None],
        retry_after_seconds: Sequence[float] = RETRY_AFTER_SECONDS,
    ) -> None:
        self._announce = announce
        self._retry_after_seconds = retry_after_seconds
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
        """Wait for a change, then announce it and whatever came with it, in a few tries."""
        self._changed.wait()
        problem = self._announced_or_problem()
        for pause in self._retry_after_seconds:
            if problem is None or problem == NO_COMPONENT:
                break
            # Another change ends the pause early. One announcement then covers both.
            self._changed.wait(pause)
            problem = self._announced_or_problem()
        if problem is not None and problem != self._logged_problem:
            _log.info("clients of Moonraker are not told of changes: %s", problem)
        self._logged_problem = problem

    def _announced_or_problem(self) -> str | None:
        """One try. None when Moonraker took it, otherwise what went wrong."""
        # Cleared before announcing, so a change that arrives meanwhile is announced as well.
        self._changed.clear()
        try:
            self._announce()
        except HTTPError as refused:
            missing = refused.code == HTTPStatus.NOT_FOUND
            return NO_COMPONENT if missing else str(refused)
        except (OSError, HTTPException, ValueError) as unreachable:
            return str(unreachable)
        return None
