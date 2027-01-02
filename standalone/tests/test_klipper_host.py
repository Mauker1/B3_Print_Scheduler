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
    HEALTH_COMMAND,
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
    nginx_files,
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

    after_the_service = host_run.runner.commands[-6:]
    assert after_the_service == [
        "systemctl restart print-scheduler",
        HEALTH_COMMAND,
        STATE_COMMAND,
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
def test_the_scheduler_leaves_moonraker_when_the_component_is_not_there(
    host_run: PrinterRun, answer: CommandOutcome
) -> None:
    host_run.runner.answers[INFO_COMMAND] = answer

    with pytest.raises(InstallRefusedError, match="taken out of Moonraker"):
        host_run.install()

    assert host_run.text(HOST_CONF) == MOONRAKER_CONF
    assert host_run.text(f"{HOST_MOONRAKER}/.git/info/exclude") == EXCLUDE
    assert not host_run.file(COMPONENT).is_symlink()
    assert not host_run.file(SECTION).exists()
    assert host_run.runner.commands[-1] == "systemctl restart moonraker"


def test_a_moonraker_that_cannot_be_restarted_is_left_without_the_scheduler(
    host_run: PrinterRun,
) -> None:
    host_run.runner.answers["systemctl restart moonraker"] = CommandOutcome(1, "Job failed")

    with pytest.raises(InstallRefusedError, match="Job failed") as refusal:
        host_run.install()

    assert "restarted by hand" in str(refusal.value)
    assert host_run.text(HOST_CONF) == MOONRAKER_CONF
    assert not host_run.file(COMPONENT).is_symlink()
    assert host_run.runner.commands.count("systemctl restart moonraker") == 2


def test_a_job_that_starts_during_the_install_keeps_moonraker_running(
    host_run: PrinterRun,
) -> None:
    host_run.runner.after[HEALTH_COMMAND] = {STATE_COMMAND: printing("printing")}

    with pytest.raises(InstallRefusedError, match="A print started during the install"):
        host_run.install()

    assert "systemctl restart moonraker" not in host_run.runner.commands
    assert host_run.file(UNIT).is_file()
    assert host_run.text(HOST_CONF) == MOONRAKER_CONF

    host_run.runner.after.clear()
    host_run.runner.answers[STATE_COMMAND] = printing("complete")
    host_run.install()

    assert INCLUDE_LINE in host_run.text(HOST_CONF)
    assert "systemctl restart moonraker" in host_run.runner.commands


def test_a_print_during_an_update_leaves_moonrakers_part_in_place(host_run: PrinterRun) -> None:
    host_run.install()
    host_run.runner.commands.clear()
    host_run.runner.after[HEALTH_COMMAND] = {STATE_COMMAND: printing("printing")}

    with pytest.raises(InstallRefusedError, match="A print started during the install"):
        host_run.install()

    assert "systemctl restart moonraker" not in host_run.runner.commands
    assert INCLUDE_LINE in host_run.text(HOST_CONF)
    assert host_run.file(COMPONENT).is_symlink()


def test_a_print_after_a_failed_component_is_not_cut_off_by_the_second_restart(
    host_run: PrinterRun,
) -> None:
    host_run.runner.answers[INFO_COMMAND] = moonraker_has("file_manager")
    host_run.runner.after[INFO_COMMAND] = {STATE_COMMAND: printing("printing")}

    with pytest.raises(InstallRefusedError, match="by hand after the print"):
        host_run.install()

    assert host_run.text(HOST_CONF) == MOONRAKER_CONF
    assert host_run.runner.commands.count("systemctl restart moonraker") == 1


@pytest.mark.parametrize(
    "health, said",
    [
        (CommandOutcome(0, ""), "was started again"),
        (CommandOutcome(7, ""), "may or may not start"),
    ],
    ids=["it answers", "it does not"],
)
def test_an_update_that_fails_starts_the_scheduler_again_and_says_so(
    host_run: PrinterRun, health: CommandOutcome, said: str
) -> None:
    host_run.install()
    host_run.runner.commands.clear()
    chown = f"chown -R {HOST_USER}: {CODE} {DATA} {HOST_HOME}/printer_data/logs/print-scheduler.log"
    host_run.runner.answers[chown] = CommandOutcome(1, "not permitted")
    host_run.runner.answers[HEALTH_COMMAND] = health

    with pytest.raises(InstallRefusedError, match=said) as refusal:
        host_run.install()

    assert "not permitted" in str(refusal.value)
    stopped = host_run.runner.commands.index("systemctl stop print-scheduler")
    assert "systemctl restart print-scheduler" in host_run.runner.commands[stopped:]
    assert "systemctl restart moonraker" not in host_run.runner.commands


def test_a_first_install_that_fails_starts_nothing(host_run: PrinterRun) -> None:
    host_run.runner.answers["nginx -t"] = CommandOutcome(1, "nginx says no")

    with pytest.raises(InstallRefusedError, match="nginx says no"):
        host_run.install()

    assert "systemctl restart print-scheduler" not in host_run.runner.commands


def test_a_service_that_ends_at_once_is_not_called_running(host_run: PrinterRun) -> None:
    host_run.runner.answers[HEALTH_COMMAND] = CommandOutcome(7, "")

    with pytest.raises(InstallRefusedError, match="does not answer on port 8095"):
        host_run.install()

    assert host_run.text(HOST_CONF) == MOONRAKER_CONF
    assert "systemctl restart moonraker" not in host_run.runner.commands


def test_a_tarball_never_replaces_the_files_of_a_clone(
    clone_run: PrinterRun, tmp_path: Path
) -> None:
    edited = write_file(clone_run.root, f"{CODE}/plugin/files/notes.txt", "not committed yet")
    clone_run.source_root = unpacked_tarball(tmp_path / "download")

    with pytest.raises(InstallRefusedError, match="git clone"):
        clone_run.install()

    assert edited.read_text() == "not committed yet"
    assert_untouched(clone_run)


def test_uninstalling_from_a_tarball_leaves_a_clone_too(
    clone_run: PrinterRun, tmp_path: Path
) -> None:
    clone_run.install()
    clone_run.source_root = unpacked_tarball(tmp_path / "download")
    clone_run.uninstall()

    assert clone_run.file(f"{CODE}/plugin/manifest.json").is_file()
    assert not clone_run.file(UNIT).exists()


def test_a_clone_that_moved_is_followed_everywhere(clone_run: PrinterRun) -> None:
    clone_run.install()
    moved = clone_run.file(f"{HOST_HOME}/3D Printing")
    moved.mkdir()
    clone_run.source_root = clone_run.source_root.rename(moved / "100%n $HOME")

    clone_run.install()

    new_code = f"{HOST_HOME}/3D Printing/100%n $HOME"
    site = clone_run.text(SITE)
    assert site.count(INCLUDE_MARK) == 1
    assert f'include "{new_code}/plugin/files/etc/nginx/locations/print-scheduler.conf";' in site
    assert os.readlink(clone_run.file(COMPONENT)).startswith(new_code)
    assert f"path: {new_code}\n" in clone_run.text(SECTION)
    # systemd replaces %n and $HOME inside quotes too, unless each sign is doubled.
    escaped = f"{HOST_HOME}/3D Printing/100%%n $$HOME"
    assert f'-u "{escaped}/plugin/files/bin/print-scheduler.py"' in clone_run.text(UNIT)
    assert CODE + "/" not in site + clone_run.text(UNIT) + clone_run.text(SECTION)


@pytest.mark.parametrize("failing", ["nginx -t", "nginx -s reload"])
def test_a_change_nginx_does_not_take_is_undone_and_can_be_tried_again(
    host_run: PrinterRun, failing: str
) -> None:
    host_run.runner.answers[failing] = CommandOutcome(1, "nginx says no")
    with pytest.raises(InstallRefusedError, match="nginx says no"):
        host_run.install()
    assert host_run.text(SITE) == MOONRAKER_SITE

    del host_run.runner.answers[failing]
    host_run.runner.commands.clear()
    host_run.install()

    assert "nginx -s reload" in host_run.runner.commands
    assert INCLUDE_MARK in host_run.text(SITE)


@pytest.mark.parametrize("failing", ["nginx -t", "systemctl restart moonraker"])
def test_an_uninstall_that_stopped_halfway_can_be_run_again(
    clone_run: PrinterRun, failing: str
) -> None:
    clone_run.install()
    clone_run.runner.answers[failing] = CommandOutcome(1, "no")
    with pytest.raises(InstallRefusedError):
        clone_run.uninstall()

    del clone_run.runner.answers[failing]
    clone_run.runner.commands.clear()
    clone_run.uninstall()

    assert_untouched(clone_run)
    assert "systemctl restart moonraker" in clone_run.runner.commands


def test_the_uninstall_leaves_every_shared_file_as_it_was(host_run: PrinterRun) -> None:
    host_run.install()
    host_run.uninstall()

    assert_untouched(host_run)
    assert host_run.text(f"{HOST_MOONRAKER}/.git/info/exclude") == EXCLUDE
    assert host_run.text(f"{HOST_HOME}/printer_data/moonraker.asvc") == ASVC
    assert not host_run.file(CODE).exists()
    assert host_run.file(f"{DATA}/settings.json").is_file()


def test_a_second_moonraker_site_does_not_stop_the_uninstall(host_run: PrinterRun) -> None:
    host_run.install()
    nginx_files(host_run.root, "fluidd", absolute_link=True)

    host_run.uninstall()

    assert_untouched(host_run)
    assert host_run.text("/etc/nginx/sites-available/fluidd") == MOONRAKER_SITE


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


def test_somebody_elses_link_is_neither_replaced_nor_removed(host_run: PrinterRun) -> None:
    theirs = "/home/maker/their-fork/scheduled_prints.py"
    link = host_run.file(COMPONENT)
    link.symlink_to(theirs)
    with pytest.raises(InstallRefusedError, match="did not put"):
        host_run.install()
    assert os.readlink(link) == theirs
    assert not host_run.file(CODE).exists()

    link.unlink()
    host_run.install()
    link.unlink()
    link.symlink_to(theirs)
    host_run.uninstall()

    assert os.readlink(link) == theirs


def test_a_print_that_starts_during_the_uninstall_keeps_moonraker_running(
    host_run: PrinterRun,
) -> None:
    host_run.install()
    host_run.runner.commands.clear()
    host_run.runner.after["systemctl stop print-scheduler"] = {STATE_COMMAND: printing("printing")}

    with pytest.raises(InstallRefusedError, match="still installed"):
        host_run.uninstall()

    assert "systemctl restart moonraker" not in host_run.runner.commands
    assert INCLUDE_LINE in host_run.text(HOST_CONF)
    # Its page too: a restart of the printer would start the scheduler again.
    assert INCLUDE_MARK in host_run.text(SITE)

    host_run.runner.after.clear()
    host_run.runner.answers[STATE_COMMAND] = printing("complete")
    host_run.uninstall()

    assert_untouched(host_run)
