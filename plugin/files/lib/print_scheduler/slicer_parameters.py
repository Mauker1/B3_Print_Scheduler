# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The slicer's own parameters, as a Snapmaker U1 expects them on its start command.

Snapmaker specific, and only ever sent with `SDCARD_PRINT_FILE_WITH_PARAMETERS`, which is the
U1's own command: a printer without it is started through Moonraker's plain start and is sent
none of this.

On a U1 the screen and SNorca do not send that command themselves. They ask Snapmaker's Moonraker
to start the file (`server.files.start_local_print`, websocket only), and Moonraker's
`start_print_advanced` (in `klippy_apis.py`) appends these parameters, read from the file's
metadata. This module writes the same list, in the same order and the same encoding, so a
scheduled start is the command the screen sends.

It matters because the command hands them to `SET_PRINT_TASK_PARAMETERS`, which clears the
printer's list of toolheads in use on every start and fills it again only from
`FILAMENT_USED_G` and `FILAMENT_USED_MM`. The start G-code reads that list before every step that
prepares a toolhead: the autoload from the side feeder (`SM_PRINT_AUTO_FEED`), the toolhead
check, the preheat, the pre-extrude and the flow calibration, and the unload at the end. Without
these parameters no toolhead counts as used, so all of that is skipped: a toolhead whose filament
waits at the feeder trips the runout sensor or prints in the air. The nozzle diameter and nozzle
type checks also run only when their parameters arrive, so the printer refuses a file sliced for
another nozzle rather than starting it.

The values are not ours to interpret. Each is written exactly as Moonraker writes it, Python's
own text for a number or a list, so the printer parses what it would have parsed from the screen.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

# Each parameter the printer reads, and the metadata field Moonraker fills it from, in the order
# Moonraker sends them. The weight is the one whose field has another name.
SLICER_PARAMETER_FIELDS = (
    ("LINE_WIDTH", "line_width"),
    ("LAYER_HEIGHT", "layer_height"),
    ("OUTER_WALL_SPEED", "outer_wall_speed"),
    ("NOZZLE_DIAMETER_LIST", "nozzle_diameter_list"),
    ("NOZZLE_TEMP", "nozzle_temp"),
    ("FILAMENT_TYPE", "filament_type"),
    ("FILAMENT_FLOW_RATIO", "filament_flow_ratio"),
    ("FILAMENT_DIAMETER", "filament_diameter"),
    ("FILAMENT_MAX_VOLUMETRIC_SPEED", "filament_max_volumetric_speed"),
    ("FILAMENT_USED_G", "filament_weight"),
    ("FILAMENT_USED_MM", "filament_used_mm"),
    ("OUTER_WALL_ACCELERATION", "outer_wall_acceleration"),
    ("FILAMENT_VOLUME_TYPE", "filament_volume_type"),
    ("PRINT_SEQUENCE", "print_sequence"),
    ("OUTER_WALL_SPEED_LIST", "outer_wall_speed_list"),
    ("OUTER_WALL_ACCELERATION_LIST", "outer_wall_acceleration_list"),
    ("PROCESS_FLOW_SUPPORT", "process_flow_support"),
    ("FILAMENT_IS_SUPPORT", "filament_is_support"),
    ("SLICER", "slicer"),
    ("SLICER_VERSION", "slicer_version"),
)

# The metadata keeps the slicer's own `;` separated text for the materials; the printer wants a
# list, with an empty slot named NONE.
FILAMENT_TYPE_FIELD = "filament_type"
EMPTY_SLOT_MATERIAL = "NONE"


def slicer_parameters(metadata: Mapping[str, Any]) -> tuple[str, ...]:
    """Every parameter the file's metadata has a value for, as `NAME="value"`."""
    return tuple(
        f'{parameter}="{_as_moonraker_writes_it(field, metadata[field])}"'
        for parameter, field in SLICER_PARAMETER_FIELDS
        if metadata.get(field) is not None
    )


def _as_moonraker_writes_it(field: str, value: Any) -> str:
    if field != FILAMENT_TYPE_FIELD:
        return str(value)
    materials = [material or EMPTY_SLOT_MATERIAL for material in str(value).split(";")]
    return str(materials)
