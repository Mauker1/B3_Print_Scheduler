# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The nozzle a file was sliced for, against the ones fitted.

The rule has to be the printer's own, because the sentence it leads to says what the printer will
do. Two of these cases are real: a 0.6 file on a 0.4 nozzle and a high flow file on a standard one
were both refused by a Snapmaker U1, on 2026-12-20 and 2026-12-26.
"""

from __future__ import annotations

from dataclasses import replace
from http.client import IncompleteRead
from pathlib import Path
from typing import Any

import pytest
from print_scheduler import (
    FittedNozzle,
    JobRequest,
    ScheduleService,
    ScheduleStore,
    Settings,
    job_from_dict,
    nozzle_mismatches,
    nozzles_from_extruders,
    summarise,
)
from printer_stand_in import (
    BENCHY,
    LOADED_ON_THE_PRINTER,
    MAINLINE_METADATA,
    SINGLE_TOOL_METADATA,
    StandInPrinter,
)

NOW = 1_758_348_000.0
STANDARD_04 = FittedNozzle(0, 0.4, high_flow=False)
HIGH_FLOW_04 = FittedNozzle(0, 0.4, high_flow=True)
A_JOB = JobRequest(filename=BENCHY, start_at=NOW + 3600, bed_acknowledged=True)


def sliced_for(diameter: float, flow: str = "standard") -> dict[str, Any]:
    return {
        **SINGLE_TOOL_METADATA,
        "nozzle_diameter_list": [diameter] * 4,
        "filament_volume_type": ",".join([flow] * 4),
    }


def a_service(tmp_path: Path, printer: StandInPrinter) -> ScheduleService:
    return ScheduleService(
        ScheduleStore(tmp_path / "jobs.json"), printer, Settings(tmp_path / "user_vars.json")
    )


@pytest.mark.parametrize(
    ("diameter", "high_flow_slots", "fitted", "refused"),
    [
        (0.4, (), STANDARD_04, False),
        (0.4, (0,), HIGH_FLOW_04, False),
        # A high flow nozzle prints a standard file. Only the other way round is refused.
        (0.4, (), HIGH_FLOW_04, False),
        (0.4, (0,), STANDARD_04, True),
        (0.6, (), STANDARD_04, True),
        # Not knowing is not a mismatch.
        (0.0, (), STANDARD_04, False),
    ],
)
def test_the_rule_is_the_printers_own(
    diameter: float, high_flow_slots: tuple[int, ...], fitted: FittedNozzle, refused: bool
) -> None:
    assert bool(nozzle_mismatches(diameter, high_flow_slots, [(0, 0)], [fitted])) is refused


def test_only_the_toolheads_the_print_uses_are_compared() -> None:
    fitted = [STANDARD_04, FittedNozzle(1, 0.4, False), FittedNozzle(2, 0.6, False)]
    [found] = nozzle_mismatches(0.6, (), [(0, 1), (1, 2)], fitted)
    assert found.nozzle.toolhead == 1


def test_what_is_wrong_is_said_per_toolhead() -> None:
    fitted = [FittedNozzle(0, 0.4, True), FittedNozzle(1, 0.6, False), FittedNozzle(2, 0.4, False)]
    found = nozzle_mismatches(0.6, (0, 1), [(0, 0), (1, 1), (2, 2)], fitted)
    assert [(one.wrong_diameter, one.slots_needing_high_flow) for one in found] == [
        (True, ()), (False, (1,)), (True, ()),
    ]


def test_the_file_says_its_nozzle_and_which_slots_need_high_flow() -> None:
    metadata = {**sliced_for(0.6), "filament_volume_type": "high_flow,standard,standard,standard"}
    summary = summarise(BENCHY, metadata)
    assert summary.nozzle_diameter == 0.6
    assert [tool.high_flow for tool in summary.tools] == [True]


def test_a_mainline_file_says_its_one_diameter_and_nothing_about_flow() -> None:
    summary = summarise(BENCHY, MAINLINE_METADATA)
    assert summary.nozzle_diameter == 0.4
    assert not any(tool.high_flow for tool in summary.tools)


def test_the_u1s_extruders_say_what_is_fitted_and_mainlines_do_not() -> None:
    assert nozzles_from_extruders(
        {
            "extruder1": {"nozzle_diameter": 0.6, "nozzle_volume_type": "high_flow"},
            "extruder": {"nozzle_diameter": 0.4, "nozzle_volume_type": "standard"},
            "extruder2": {},
        }
    ) == (STANDARD_04, FittedNozzle(1, 0.6, high_flow=True))
    assert nozzles_from_extruders({"extruder": {"temperature": 21.0}}) == ()


def test_a_job_warns_until_the_nozzle_is_changed_and_is_never_refused(tmp_path: Path) -> None:
    printer = StandInPrinter(describes=sliced_for(0.6), nozzles=(STANDARD_04,))
    service = a_service(tmp_path, printer)
    service.add(A_JOB, NOW)
    [job] = service.schedule_payload()["jobs"]
    assert job["nozzle_diameter"] == 0.6
    assert [one["toolhead"] for one in job["nozzle_mismatches"]] == [0]
    printer.nozzles = (FittedNozzle(0, 0.6, high_flow=False),)
    assert service.schedule_payload()["jobs"][0]["nozzle_mismatches"] == []


def test_editing_a_job_records_the_new_files_nozzle(tmp_path: Path) -> None:
    printer = StandInPrinter(describes=sliced_for(0.6))
    service = a_service(tmp_path, printer)
    job = service.add(A_JOB, NOW)
    printer.describes = sliced_for(0.4, "high_flow")
    edited = service.update(job.job_id, A_JOB, NOW)
    assert (edited.nozzle_diameter, edited.high_flow_slots) == (0.4, (0,))


@pytest.mark.parametrize("problem", [OSError("no answer"), IncompleteRead(b"{")])
def test_a_printer_that_cannot_be_asked_warns_of_nothing(
    tmp_path: Path, problem: Exception
) -> None:
    class Unreachable(StandInPrinter):
        def fitted_nozzles(self) -> tuple[FittedNozzle, ...]:
            raise problem

    service = a_service(tmp_path, Unreachable(describes=sliced_for(0.6)))
    service.add(A_JOB, NOW)
    assert service.schedule_payload()["jobs"][0]["nozzle_mismatches"] == []


def test_the_nozzle_survives_a_restart_and_an_older_schedule_has_none(tmp_path: Path) -> None:
    service = a_service(tmp_path, StandInPrinter(describes=sliced_for(0.6, "high_flow")))
    saved = service.add(A_JOB, NOW).to_dict()
    assert job_from_dict(saved).high_flow_slots == (0,)
    del saved["nozzle_diameter"], saved["high_flow_slots"]
    assert job_from_dict(saved).nozzle_diameter == 0.0


def test_a_job_with_nothing_to_map_is_compared_on_the_files_own_numbering(tmp_path: Path) -> None:
    # The printer could not say what was loaded while the job was being scheduled.
    printer = StandInPrinter(describes=sliced_for(0.6), nozzles=(STANDARD_04,), loads=())
    service = a_service(tmp_path, printer)
    assert service.add(A_JOB, NOW).toolheads_seen == ()
    [job] = service.schedule_payload()["jobs"]
    assert [one["toolhead"] for one in job["nozzle_mismatches"]] == [0]


def test_a_map_offered_to_a_held_job_warns_before_it_is_accepted(tmp_path: Path) -> None:
    printer = StandInPrinter(describes=sliced_for(0.6), nozzles=(STANDARD_04,))
    service = a_service(tmp_path, printer)
    job = service.add(A_JOB, NOW)
    printer.loads = (replace(LOADED_ON_THE_PRINTER[0], colour="FF8040FF"),)
    service.tick(A_JOB.start_at)

    [held] = service.schedule_payload()["jobs"]
    offered = held["toolheads_proposal"]
    assert held["job_id"] == job.job_id and offered["acceptable"]
    assert [one["toolhead"] for one in offered["nozzle_mismatches"]] == [0]
    # The map the job had is the one in doubt, so the row itself says nothing about it.
    assert held["nozzle_mismatches"] == []

    printer.nozzles = (FittedNozzle(0, 0.6, high_flow=False),)
    [held] = service.schedule_payload()["jobs"]
    assert held["toolheads_proposal"]["nozzle_mismatches"] == []


def test_accepting_a_map_records_the_nozzle_of_a_job_from_before(tmp_path: Path) -> None:
    printer = StandInPrinter(describes=sliced_for(0.6, "high_flow"))
    service = a_service(tmp_path, printer)
    saved = service.add(A_JOB, NOW).to_dict()
    from_before: dict[str, Any] = {**saved, "toolheads_seen": None}
    del from_before["nozzle_diameter"], from_before["high_flow_slots"]
    ScheduleStore(tmp_path / "jobs.json").save([job_from_dict(from_before)])
    service = a_service(tmp_path, printer)
    service.tick(NOW)
    accepted = service.accept_toolheads(saved["job_id"], ((0, 0),), NOW)
    assert (accepted.nozzle_diameter, accepted.high_flow_slots) == (0.6, (0,))
