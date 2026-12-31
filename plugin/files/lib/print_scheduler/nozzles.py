# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Whether the nozzles fitted are the ones a job was sliced for.

The printer makes this check itself, at the start, and refuses. For a job due at six in the morning
that is eight hours too late to be told, so it is said while somebody is still looking.

A warning and never a refusal. A nozzle can be changed before the job is due, and what the printer
says is fitted is what somebody told it, not something it measured. The rule is the Snapmaker U1's
own (`print_task_config.py`): the diameter has to be the same on every toolhead the print uses, and
a filament sliced for high flow needs a high flow nozzle, while a high flow nozzle takes either.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass
from typing import Any

from print_scheduler.jobs import Job
from print_scheduler.printer import FittedNozzle

# The printer's own tolerance for calling two diameters the same.
SAME_DIAMETER_WITHIN_MM = 0.001


@dataclass(frozen=True)
class NozzleMismatch:
    """One toolhead whose nozzle the printer would refuse this job for, and what is wrong."""

    nozzle: FittedNozzle
    wrong_diameter: bool
    # The slots on this toolhead that need the high flow it does not have.
    slots_needing_high_flow: tuple[int, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            **self.nozzle.to_dict(),
            "wrong_diameter": self.wrong_diameter,
            "slots_needing_high_flow": list(self.slots_needing_high_flow),
        }


def nozzle_mismatches(
    diameter: float,
    high_flow_slots: Collection[int],
    pairs: Iterable[tuple[int, int]],
    fitted: Sequence[FittedNozzle],
) -> tuple[NozzleMismatch, ...]:
    """The toolheads of a slot to toolhead map that do not have the nozzle the file wants.

    A file that does not say its diameter, and a toolhead the printer does not describe, are both
    left out: not knowing is not a mismatch.
    """
    slots_on: dict[int, list[int]] = {}
    for slot, toolhead in pairs:
        slots_on.setdefault(toolhead, []).append(slot)
    found = []
    for nozzle in fitted:
        slots = slots_on.get(nozzle.toolhead, [])
        needing = () if nozzle.high_flow else tuple(s for s in slots if s in high_flow_slots)
        differs = abs(nozzle.diameter - diameter) > SAME_DIAMETER_WITHIN_MM
        wrong_diameter = bool(slots and diameter and differs)
        if wrong_diameter or needing:
            found.append(NozzleMismatch(nozzle, wrong_diameter, needing))
    return tuple(found)


def mismatches_of(job: Job, fitted: Sequence[FittedNozzle]) -> tuple[NozzleMismatch, ...]:
    """The same for a waiting job, on the map it is going to start on."""
    return nozzle_mismatches(job.nozzle_diameter, job.high_flow_slots, _pairs_of(job), fitted)


def _pairs_of(job: Job) -> list[tuple[int, int]]:
    """The job's slot to toolhead pairs, by the same reading of its map as `needs_of`.

    A job recorded with nothing to map runs the file's own numbering, slot 0 on T0. Its slots are
    then the ones it recorded something about. A job with no record at all is waiting for somebody
    to confirm its map, and until then there is no telling.
    """
    if job.toolheads_seen is None:
        return []
    if job.toolheads_seen:
        return [(one.slot, one.toolhead) for one in job.toolheads_seen]
    slots = {slot for slot, _grams in job.slot_grams} | set(job.high_flow_slots)
    return [(slot, slot) for slot in sorted(slots)]
