# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A scheduled start on a Snapmaker U1 carries the slicer's parameters, as the screen's does.

The regression: a job on a toolhead whose filament waited at the side feeder started without the
autoload, then tripped the runout sensor or printed in the air, while the same file started from
the screen loaded first. The printer's list of toolheads in use is rebuilt on every start from
`FILAMENT_USED_G` and `FILAMENT_USED_MM` alone, and the scheduler sent neither.

`EXPECTED_FROM_MOONRAKER` is not written by hand. It is what Snapmaker's own Moonraker
(`klippy_apis._fill_metadata`, firmware 2.2.0) produced for `CUBE_METADATA`, which is Snapmaker's
own metadata parser's reading of a real sliced file (`Cube_PLA_4m39s.gcode`, SnapmakerOrca 2.4.2).
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote, unquote

import pytest
from print_scheduler import MoonrakerPrinter, StartRefusedError, build_start_script

CUBE = "Cube_PLA_4m39s.gcode"

CUBE_METADATA: dict[str, Any] = {
    "line_width": 0.42,
    "layer_height": 0.2,
    "outer_wall_speed": 200.0,
    "nozzle_diameter_list": [0.4, 0.4, 0.4, 0.4],
    "nozzle_temp": [225.0, 220.0, 220.0, 220.0],
    "filament_type": "TPU;PLA;PLA;PLA",
    "filament_flow_ratio": [1.045, 0.98, 0.966, 0.966],
    "filament_diameter": [1.75, 1.75, 1.75, 1.75],
    "filament_max_volumetric_speed": [2.8, 15.0, 20.0, 20.0],
    "filament_weight": [0.0, 2.64, 0.0, 0.0],
    "filament_used_mm": [0.0, 830.14, 0.0, 0.0],
    "outer_wall_acceleration": 5000.0,
    "filament_volume_type": ["standard", "standard", "standard", "standard"],
    "print_sequence": "by layer",
    "outer_wall_speed_list": [200.0, 500.0],
    "outer_wall_acceleration_list": [5000.0, 5000.0],
    "process_flow_support": ["standard", "high_flow"],
    "filament_is_support": [0, 0, 0, 0],
    "slicer": "SnapmakerOrca",
    "slicer_version": "2.4.2",
    # Fields the start does not read, which must not leak into it.
    "estimated_time": 279,
    "filament_colour": "#FFFFFF;#E2DEDB;#000000;#FF8040",
}

EXPECTED_FROM_MOONRAKER = (
    f'SDCARD_PRINT_FILE_WITH_PARAMETERS FILENAME="{CUBE}" LINE_WIDTH="0.42" LAYER_HEIGHT="0.2" '
    'OUTER_WALL_SPEED="200.0" NOZZLE_DIAMETER_LIST="[0.4, 0.4, 0.4, 0.4]" '
    'NOZZLE_TEMP="[225.0, 220.0, 220.0, 220.0]" '
    "FILAMENT_TYPE=\"['TPU', 'PLA', 'PLA', 'PLA']\" "
    'FILAMENT_FLOW_RATIO="[1.045, 0.98, 0.966, 0.966]" '
    'FILAMENT_DIAMETER="[1.75, 1.75, 1.75, 1.75]" '
    'FILAMENT_MAX_VOLUMETRIC_SPEED="[2.8, 15.0, 20.0, 20.0]" '
    'FILAMENT_USED_G="[0.0, 2.64, 0.0, 0.0]" FILAMENT_USED_MM="[0.0, 830.14, 0.0, 0.0]" '
    'OUTER_WALL_ACCELERATION="5000.0" '
    "FILAMENT_VOLUME_TYPE=\"['standard', 'standard', 'standard', 'standard']\" "
    'PRINT_SEQUENCE="by layer" OUTER_WALL_SPEED_LIST="[200.0, 500.0]" '
    'OUTER_WALL_ACCELERATION_LIST="[5000.0, 5000.0]" '
    "PROCESS_FLOW_SUPPORT=\"['standard', 'high_flow']\" "
    'FILAMENT_IS_SUPPORT="[0, 0, 0, 0]" SLICER="SnapmakerOrca" SLICER_VERSION="2.4.2"'
)


def test_the_start_carries_what_moonraker_sends_for_the_screen() -> None:
    assert build_start_script(CUBE, None, None, (), CUBE_METADATA) == EXPECTED_FROM_MOONRAKER


def test_the_toolheads_in_use_reach_the_printer() -> None:
    script = build_start_script(CUBE, None, None, (), CUBE_METADATA)
    assert 'FILAMENT_USED_G="[0.0, 2.64, 0.0, 0.0]"' in script
    assert 'FILAMENT_USED_MM="[0.0, 830.14, 0.0, 0.0]"' in script


def test_the_slicer_parameters_follow_the_toolhead_map_and_the_preferences() -> None:
    script = build_start_script(CUBE, True, False, ((1, 2),), CUBE_METADATA)
    assert script.startswith(
        f'SDCARD_PRINT_FILE_WITH_PARAMETERS FILENAME="{CUBE}" MAP_TABLE="[[1, 2]]" '
        'BED_LEVEL=1 TIME_LAPSE_CAMERA=0 LINE_WIDTH="0.42" '
    )


def test_an_empty_material_slot_is_named_none_as_moonraker_names_it() -> None:
    script = build_start_script(CUBE, None, None, (), {"filament_type": "PLA;;PETG"})
    assert script.endswith("FILAMENT_TYPE=\"['PLA', 'NONE', 'PETG']\"")


def test_a_field_the_slicer_did_not_write_is_left_out() -> None:
    script = build_start_script(CUBE, None, None, (), {"filament_used_mm": [12.5]})
    assert script == (
        f'SDCARD_PRINT_FILE_WITH_PARAMETERS FILENAME="{CUBE}" FILAMENT_USED_MM="[12.5]"'
    )


# ---- the start, through Moonraker ----------------------------------------------------------


class RecordingU1(MoonrakerPrinter):
    """A U1's Moonraker, answering from a script and keeping each script it was asked to run."""

    def __init__(self, metadata: dict[str, Any] | Exception) -> None:
        super().__init__("http://printer.invalid")
        self.metadata = metadata
        self.scripts_run: list[str] = []

    def _request(
        self, path: str, method: str, timeout_seconds: float, body: Any = None
    ) -> Any:
        if path == "/printer/gcode/help":
            return {"result": {"SDCARD_PRINT_FILE_WITH_PARAMETERS": "Loads a SD file"}}
        if path == f"/server/files/metadata?filename={quote(CUBE)}":
            if isinstance(self.metadata, Exception):
                raise self.metadata
            return {"result": self.metadata}
        if path.startswith("/printer/gcode/script?script="):
            self.scripts_run.append(unquote(path.removeprefix("/printer/gcode/script?script=")))
            return {"result": "ok"}
        raise OSError(f"HTTP 404 for {path}")


def test_a_u1_start_reads_the_files_metadata_and_sends_it() -> None:
    printer = RecordingU1(CUBE_METADATA)
    printer.start_print(CUBE, None, None, ())
    assert printer.scripts_run == [EXPECTED_FROM_MOONRAKER]


def test_a_start_whose_metadata_cannot_be_read_is_refused_not_sent() -> None:
    # Without the metadata the printer would prepare no toolhead, which is the defect itself.
    printer = RecordingU1(OSError("HTTP 503"))
    with pytest.raises(StartRefusedError, match="metadata"):
        printer.start_print(CUBE, None, None, ())
    assert printer.scripts_run == []
