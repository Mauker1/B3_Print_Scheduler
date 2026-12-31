# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Saying that the schedule changed, without ever holding the schedule up."""

from __future__ import annotations

import logging
import threading
import time
from email.message import Message as Headers
from pathlib import Path
from urllib.error import HTTPError

import pytest
from print_scheduler import (
    NO_COMPONENT,
    JobRequest,
    ScheduleAnnouncer,
    ScheduleRejectedError,
    ScheduleService,
    ScheduleStore,
    Settings,
)
from printer_stand_in import BENCHY, StandInPrinter

NOW = 1_758_348_000.0
A_JOB = JobRequest(filename=BENCHY, start_at=NOW + 3600, bed_acknowledged=True)


def a_schedule_that_counts(tmp_path: Path) -> tuple[ScheduleService, list[str]]:
    changes: list[str] = []
    service = ScheduleService(
        ScheduleStore(tmp_path / "jobs.json"),
        StandInPrinter(),
        Settings(tmp_path / "user_vars.json"),
    )
    service.tell_of_changes(lambda: changes.append("changed"))
    return service, changes


def test_adding_and_cancelling_each_say_so(tmp_path: Path) -> None:
    service, changes = a_schedule_that_counts(tmp_path)
    job = service.add(A_JOB, NOW)
    assert len(changes) == 1
    service.cancel(job.job_id, NOW)
    assert len(changes) == 2


def test_a_tick_with_nothing_due_says_nothing(tmp_path: Path) -> None:
    service, changes = a_schedule_that_counts(tmp_path)
    service.add(A_JOB, NOW)
    changes.clear()
    for later in range(3):
        service.tick(NOW + later)
    assert changes == []


def test_a_job_that_starts_says_so(tmp_path: Path) -> None:
    service, changes = a_schedule_that_counts(tmp_path)
    service.add(A_JOB, NOW)
    changes.clear()
    service.tick(A_JOB.start_at)
    assert changes


def test_a_refused_job_says_nothing(tmp_path: Path) -> None:
    service, changes = a_schedule_that_counts(tmp_path)
    with pytest.raises(ScheduleRejectedError):
        service.add(JobRequest(filename=BENCHY, start_at=NOW + 3600), NOW)
    assert changes == []


def test_a_moonraker_that_hangs_does_not_hold_the_schedule() -> None:
    released, asked = threading.Event(), threading.Event()

    def hang() -> None:
        asked.set()
        released.wait(10)

    announcer = ScheduleAnnouncer(hang)
    threading.Thread(target=announcer.keep_announcing, daemon=True).start()
    announcer.schedule_changed()
    assert asked.wait(5)
    began = time.monotonic()
    announcer.schedule_changed()
    assert time.monotonic() - began < 1
    released.set()


def test_changes_that_arrive_together_are_announced_once() -> None:
    announced: list[str] = []
    announcer = ScheduleAnnouncer(lambda: announced.append("changed"))
    for _ in range(5):
        announcer.schedule_changed()
    announcer.announce_next()
    assert announced == ["changed"]


def test_a_printer_without_the_component_is_one_line_in_the_log(
    caplog: pytest.LogCaptureFixture,
) -> None:
    def not_found() -> None:
        raise HTTPError("http://127.0.0.1", 404, "Not Found", Headers(), None)

    logger = logging.getLogger("bespok3d.print_scheduler")
    logger.addHandler(caplog.handler)
    caplog.set_level(logging.INFO, logger=logger.name)
    announcer = ScheduleAnnouncer(not_found)
    try:
        for _ in range(3):
            announcer.schedule_changed()
            announcer.announce_next()
    finally:
        logger.removeHandler(caplog.handler)
    assert len({id(one) for one in caplog.records if NO_COMPONENT in one.getMessage()}) == 1


def test_an_unreachable_moonraker_does_not_end_the_announcing() -> None:
    answers = iter([OSError("refused"), None])
    announced: list[str] = []

    def announce() -> None:
        problem = next(answers)
        if problem is not None:
            raise problem
        announced.append("changed")

    announcer = ScheduleAnnouncer(announce)
    for _ in range(2):
        announcer.schedule_changed()
        announcer.announce_next()
    assert announced == ["changed"]
