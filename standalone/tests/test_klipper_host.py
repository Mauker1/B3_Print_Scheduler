# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The whole install, and the uninstall, on a pretend Klipper host."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from printer_stand_ins import (
    ASVC,
    EXCLUDE,
    HOST_CONF,
    HOST_HOME,
    HOST_MOONRAKER,
    HOST_USER,
    INFO_COMMAND,
    MOONRAKER_CONF,
    MOONRAKER_SITE,
    STATE_COMMAND,
    PrinterRun,
    git_clone,
    moonraker_has,
    pretend_klipper_host,
    printing,
    unpacked_tarball,
    write_file,
)

from moonraker_files import EXCLUDE_LINE, INCLUDE_LINE
from nginx_site import INCLUDE_MARK
from refusal import InstallRefusedError
from service_command import PYTHON_CHECK
from system_commands import CommandOutcome

UNIT = "/etc/systemd/system/print-scheduler.service"
SITE = "/etc/nginx/sites-available/mainsail"
SECTION = f"{HOST_HOME}/printer_data/config/print-scheduler.cfg"
COMPONENT = f"{HOST_MOONRAKER}/moonraker/components/scheduled_prints.py"
DATA = f"{HOST_HOME}/printer_data/print-scheduler"
CODE = f"{HOST_HOME}/print-scheduler"


@pytest.fixture
def host_run(tmp_path: Path) -> PrinterRun:
    root = tmp_path / "printer"
    runner = pretend_klipper_host(root)
    return PrinterRun(root, unpacked_tarball(tmp_path), runner)


@pytest.fixture
def clone_run(tmp_path: Path) -> PrinterRun:
    root = tmp_path / "printer"
    runner = pretend_klipper_host(root)
    return PrinterRun(root, git_clone(root, tmp_path), runner)


def assert_untouched(run: PrinterRun) -> None:
    assert run.text(HOST_CONF) == MOONRAKER_CONF
    assert run.text(SITE) == MOONRAKER_SITE
    assert not run.file(UNIT).exists()
    assert not run.file(COMPONENT).is_symlink()


def test_the_unit_runs_the_manifests_command_as_klippers_user(host_run: PrinterRun) -> None:
    host_run.install()

    unit = host_run.text(UNIT)
    assert f"User={HOST_USER}\n" in unit
    assert f"ExecStart=/usr/bin/python3 -u {CODE}/plugin/files/bin/print-scheduler.py " in unit
    assert f"--state {DATA}/jobs.json" in unit
    assert f"--user-vars {DATA}/settings.json" in unit
    assert "$" not in unit


def test_moonraker_gets_the_component_its_section_and_one_line(host_run: PrinterRun) -> None:
    host_run.install()

    target = f"{CODE}/plugin/files/moonraker/scheduled_prints.py"
    assert os.readlink(host_run.file(COMPONENT)) == target
    assert host_run.file(target).is_file()
    assert "[scheduled_prints]" in host_run.text(SECTION)
    assert host_run.text(HOST_CONF) == f"{MOONRAKER_CONF}\n{INCLUDE_LINE}\n"
    assert host_run.text(f"{HOST_MOONRAKER}/.git/info/exclude") == f"{EXCLUDE}{EXCLUDE_LINE}\n"


def test_moonraker_is_restarted_last_and_then_asked(host_run: PrinterRun) -> None:
    host_run.install()

    after_the_service = host_run.runner.commands[-4:]
    assert after_the_service == [
        "systemctl restart print-scheduler",
        f"chown -R {HOST_USER}: {SECTION}",
        "systemctl restart moonraker",
        INFO_COMMAND,
    ]


def test_running_it_twice_adds_nothing_twice(host_run: PrinterRun) -> None:
    host_run.install()
    host_run.install()

    assert host_run.text(HOST_CONF).count(INCLUDE_LINE) == 1
    assert host_run.text(SITE).count(INCLUDE_MARK) == 1
    assert host_run.text(f"{HOST_HOME}/printer_data/moonraker.asvc") == f"{ASVC}print-scheduler\n"


def test_an_update_keeps_the_schedule_and_the_settings(host_run: PrinterRun) -> None:
    host_run.install()
    assert json.loads(host_run.text(f"{DATA}/settings.json"))["START_TOLERANCE_MINUTES"] == 5
    write_file(host_run.root, f"{DATA}/settings.json", '{"LANGUAGE": "pt-BR"}')
    write_file(host_run.root, f"{DATA}/jobs.json", "the schedule")

    host_run.install()

    assert host_run.text(f"{DATA}/settings.json") == '{"LANGUAGE": "pt-BR"}'
    assert host_run.text(f"{DATA}/jobs.json") == "the schedule"


def test_a_tarball_offers_no_updates_moonraker_could_not_do(host_run: PrinterRun) -> None:
    host_run.install()

    assert "[update_manager" not in host_run.text(SECTION)


def test_a_clone_runs_where_it_is_and_can_be_updated(clone_run: PrinterRun) -> None:
    clone_run.install()

    section = clone_run.text(SECTION)
    assert f"\n[update_manager print-scheduler]\ntype: git_repo\npath: {CODE}\n" in section
    assert "managed_services: print-scheduler moonraker" in section
    assert f"{CODE}/plugin/files/bin/print-scheduler.py" in clone_run.text(UNIT)


def test_uninstalling_leaves_a_clone_where_it_is(clone_run: PrinterRun) -> None:
    clone_run.install()
    clone_run.uninstall(remove_data=True)

    assert clone_run.file(f"{CODE}/plugin/manifest.json").is_file()
    assert not clone_run.file(UNIT).exists()


@pytest.mark.parametrize("state", ["printing", "paused"])
def test_a_print_stops_the_install_before_anything_changes(
    host_run: PrinterRun, state: str
) -> None:
    host_run.runner.answers[STATE_COMMAND] = printing(state)

    with pytest.raises(InstallRefusedError, match=f"A print is {state}"):
        host_run.install()

    assert_untouched(host_run)


def test_a_silent_moonraker_stops_the_install(host_run: PrinterRun) -> None:
    host_run.runner.answers[STATE_COMMAND] = CommandOutcome(7, "")

    with pytest.raises(InstallRefusedError, match="did not answer"):
        host_run.install()

    assert_untouched(host_run)


def test_a_moonraker_that_wants_a_login_says_what_to_change(host_run: PrinterRun) -> None:
    unauthorized = json.dumps({"error": {"code": 401, "message": "Unauthorized"}})
    host_run.runner.answers[STATE_COMMAND] = CommandOutcome(0, unauthorized)

    with pytest.raises(InstallRefusedError, match="trusted_clients"):
        host_run.install()

    assert_untouched(host_run)


def test_an_old_python_stops_the_install(host_run: PrinterRun) -> None:
    host_run.runner.answers[f"/usr/bin/python3 -c {PYTHON_CHECK}"] = CommandOutcome(1, "")

    with pytest.raises(InstallRefusedError, match="Python 3.9 or newer"):
        host_run.install()

    assert_untouched(host_run)


def test_somebody_elses_component_is_not_replaced(host_run: PrinterRun) -> None:
    write_file(host_run.root, COMPONENT, "not ours")

    with pytest.raises(InstallRefusedError, match="did not put"):
        host_run.install()

    assert host_run.text(COMPONENT) == "not ours"


@pytest.mark.parametrize(
    "answer",
    [
        CommandOutcome(7, ""),
        moonraker_has("file_manager"),
        moonraker_has("file_manager", failed=["scheduled_prints"]),
    ],
    ids=["never comes back", "starts without it", "could not load it"],
)
def test_moonrakers_files_are_put_back_when_the_component_is_not_there(
    host_run: PrinterRun, answer: CommandOutcome
) -> None:
    host_run.runner.answers[INFO_COMMAND] = answer

    with pytest.raises(InstallRefusedError, match="put back"):
        host_run.install()

    assert host_run.text(HOST_CONF) == MOONRAKER_CONF
    assert host_run.text(f"{HOST_MOONRAKER}/.git/info/exclude") == EXCLUDE
    assert not host_run.file(COMPONENT).is_symlink()
    assert not host_run.file(SECTION).exists()
    assert host_run.runner.commands[-1] == "systemctl restart moonraker"


def test_the_old_moonraker_answering_first_is_not_a_failure(host_run: PrinterRun) -> None:
    old_then_new = [moonraker_has("file_manager")] * 3 + [moonraker_has("scheduled_prints")]
    host_run.runner.in_turn[INFO_COMMAND] = old_then_new

    host_run.install()

    assert INCLUDE_LINE in host_run.text(HOST_CONF)


def test_the_uninstall_leaves_every_shared_file_as_it_was(host_run: PrinterRun) -> None:
    host_run.install()
    host_run.uninstall()

    assert_untouched(host_run)
    assert host_run.text(f"{HOST_MOONRAKER}/.git/info/exclude") == EXCLUDE
    assert host_run.text(f"{HOST_HOME}/printer_data/moonraker.asvc") == ASVC
    assert not host_run.file(CODE).exists()
    assert host_run.file(f"{DATA}/settings.json").is_file()


def test_the_uninstall_waits_for_a_print_but_not_for_moonraker(host_run: PrinterRun) -> None:
    host_run.install()
    host_run.runner.answers[STATE_COMMAND] = printing("printing")
    with pytest.raises(InstallRefusedError, match="A print is running"):
        host_run.uninstall()
    assert host_run.file(UNIT).exists()

    host_run.runner.answers[STATE_COMMAND] = CommandOutcome(7, "")
    host_run.uninstall(remove_data=True)

    assert_untouched(host_run)
    assert not host_run.file(DATA).exists()


def test_uninstalling_where_nothing_is_installed_changes_nothing(host_run: PrinterRun) -> None:
    host_run.uninstall()

    assert "systemctl restart moonraker" not in host_run.runner.commands
    assert_untouched(host_run)
