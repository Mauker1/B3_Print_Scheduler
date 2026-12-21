# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The two pieces of the Moonraker client that can be tested without a printer.

The command this builds is the one that actually starts prints, so it is worth asserting character
by character. A preference left unset must be absent from the command rather than sent as zero:
every parameter of `SDCARD_PRINT_FILE_WITH_PARAMETERS` is optional, and an omitted one keeps the
printer's current value while a sent one overwrites it.
"""

from __future__ import annotations

import io
from email.message import Message
from http.client import IncompleteRead
from urllib.error import HTTPError

from print_scheduler import (
    build_start_script,
    print_records_from_history,
    snapshot_from_status,
)
from print_scheduler.moonraker import printer_refusal, refusal_message

BENCHY = "3DBenchy_ASA_HF_48m40s.gcode"


def test_the_filename_is_quoted_because_real_files_have_spaces_in_their_names() -> None:
    spaced = "06_Baby Dragon Teen_PLA_HF_4h35m.gcode"
    assert build_start_script(spaced, None, None) == (
        f'SDCARD_PRINT_FILE_WITH_PARAMETERS FILENAME="{spaced}"'
    )


def test_an_unset_preference_is_left_out_of_the_command() -> None:
    assert build_start_script(BENCHY, None, None) == (
        f'SDCARD_PRINT_FILE_WITH_PARAMETERS FILENAME="{BENCHY}"'
    )


def test_preferences_are_sent_as_the_integers_the_printer_parses() -> None:
    assert build_start_script(BENCHY, True, False) == (
        f'SDCARD_PRINT_FILE_WITH_PARAMETERS FILENAME="{BENCHY}" BED_LEVEL=1 TIME_LAPSE_CAMERA=0'
    )


def test_one_preference_can_be_set_without_the_other() -> None:
    assert "TIME_LAPSE_CAMERA" not in build_start_script(BENCHY, True, None)
    assert "BED_LEVEL" not in build_start_script(BENCHY, None, True)


def test_no_slicer_parameter_is_sent_without_the_files_metadata() -> None:
    # They are the metadata's, written as Moonraker writes them (test_slicer_parameters.py), and
    # never made up: with no metadata there is nothing to send.
    script = build_start_script(BENCHY, True, True)
    for parameter in ("FILAMENT_FLOW_RATIO", "NOZZLE_TEMP", "LINE_WIDTH", "SLICER"):
        assert parameter not in script


def test_a_printer_with_no_toolhead_map_is_sent_nothing_about_one() -> None:
    script = build_start_script(BENCHY, True, True)
    assert "MAP_TABLE" not in script
    assert "EXTRUDER" not in script


def test_the_start_names_a_toolhead_for_every_slot_the_file_uses() -> None:
    assert build_start_script(BENCHY, True, False, ((0, 2),)) == (
        f'SDCARD_PRINT_FILE_WITH_PARAMETERS FILENAME="{BENCHY}" MAP_TABLE="[[0, 2]]" '
        "BED_LEVEL=1 TIME_LAPSE_CAMERA=0"
    )


def test_every_slot_gets_its_own_pair() -> None:
    script = build_start_script(BENCHY, None, None, ((0, 2), (1, 0)))
    assert 'MAP_TABLE="[[0, 2], [1, 0]]"' in script


def test_the_start_is_one_command_because_the_alternatives_are_wiped_by_it() -> None:
    # SET_PRINT_TASK_PARAMETERS, which this command calls with the same parameters, resets both
    # the toolhead map and the used list unconditionally before applying MAP_TABLE. Sending
    # SET_PRINT_EXTRUDER_MAP or SET_PRINT_USED_EXTRUDERS first is dead code that reads as live.
    script = build_start_script(BENCHY, True, True, ((0, 2),))
    assert len(script.splitlines()) == 1
    assert "SET_PRINT_EXTRUDER_MAP" not in script
    assert "SET_PRINT_USED_EXTRUDERS" not in script


def test_a_snapshot_is_read_out_of_a_moonraker_objects_query() -> None:
    snapshot = snapshot_from_status({
        "print_stats": {"state": "complete", "filename": BENCHY},
        "idle_timeout": {"state": "Idle"},
        "webhooks": {"state": "ready", "state_message": "Printer is ready"},
    })
    assert snapshot.reachable
    assert snapshot.klipper_state == "ready"
    assert snapshot.print_state == "complete"
    assert snapshot.printing_filename == BENCHY
    assert not snapshot.other_gcode_running


def test_idle_timeout_printing_means_some_gcode_is_running() -> None:
    snapshot = snapshot_from_status({
        "print_stats": {"state": "standby"},
        "idle_timeout": {"state": "Printing"},
        "webhooks": {"state": "ready"},
    })
    assert snapshot.print_state == "standby"
    assert snapshot.other_gcode_running


def test_a_query_missing_an_object_does_not_raise() -> None:
    # Moonraker omits an object it does not have rather than reporting it empty.
    snapshot = snapshot_from_status({})
    assert snapshot.reachable
    assert snapshot.klipper_state == ""


def test_the_history_carries_the_durations_a_projection_needs() -> None:
    records = print_records_from_history([{
        "job_id": "0000BE",
        "filename": BENCHY,
        "status": "completed",
        "start_time": 1789925226.453134,
        "end_time": 1789925865.193251,
        "total_duration": 638.6742317210301,
        "print_duration": 40.034649686014745,
    }])
    assert records[0].total_duration == 638.6742317210301
    assert records[0].print_duration == 40.034649686014745


def test_a_history_entry_missing_its_durations_reads_as_zero_rather_than_crashing() -> None:
    # Moonraker is the printer's, not ours, and a field we assume is a field that can be absent.
    records = print_records_from_history([{"job_id": "1", "filename": BENCHY}])
    assert records[0].total_duration == 0.0
    assert records[0].print_duration == 0.0


def test_a_refusal_keeps_the_printers_message_and_drops_the_traceback() -> None:
    answer = (
        '{"error": {"code": 400, "message": "SD busy", '
        '"traceback": "Traceback (most recent call last):"}}'
    )
    assert refusal_message(answer) == "SD busy"


def test_a_refusal_of_another_shape_is_kept_whole() -> None:
    assert refusal_message("502 Bad Gateway") == "502 Bad Gateway"
    assert refusal_message('{"result": "ok"}') == '{"result": "ok"}'
    assert refusal_message('{"error": {"message": ""}}') == '{"error": {"message": ""}}'


class CutShortAnswer(io.BytesIO):
    """An error answer whose connection closed before its declared length."""

    def read(self, size: int | None = -1) -> bytes:
        raise IncompleteRead(b"{\"error\": {\"mess", 120)


def refused_with(answer: io.BytesIO) -> HTTPError:
    return HTTPError("/printer/gcode/script", 400, "Bad Request", Message(), answer)


def test_a_refusal_with_an_empty_answer_says_the_http_status() -> None:
    assert printer_refusal(refused_with(io.BytesIO(b""))) == "HTTP Error 400: Bad Request"
    assert printer_refusal(refused_with(io.BytesIO(b"  \n"))) == "HTTP Error 400: Bad Request"


def test_a_refusal_cut_short_is_still_a_refusal_rather_than_an_exception() -> None:
    assert printer_refusal(refused_with(CutShortAnswer())) == "HTTP Error 400: Bad Request"


def test_a_refusal_with_words_keeps_them() -> None:
    answer = io.BytesIO(b'{"error": {"code": 400, "message": "SD busy", "traceback": "..."}}')
    assert printer_refusal(refused_with(answer)) == "SD busy"
