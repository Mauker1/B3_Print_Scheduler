# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The U1 boot script, run for real: started, not started twice, and stopped for certain.

Only where a `start-stop-daemon` and `/proc` exist (Linux; the U1 has BusyBox's).
"""

from __future__ import annotations

import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from boot_files import U1_BOOT_TEMPLATE, filled_template

SETTLE_SECONDS = 0.7
SAYS_ITS_WORDS = "import time; print(\"a 'quoted' $WORD\"); time.sleep(30)"
# Finishes what it is doing before it ends, as the scheduler does with a request.
ENDS_SLOWLY = """
import signal, sys, time
def finish(*_):
    time.sleep(1.5)
    print("finished")
    sys.exit(0)
signal.signal(signal.SIGTERM, finish)
print("ready to be stopped")
time.sleep(30)
"""

pytestmark = pytest.mark.skipif(
    shutil.which("start-stop-daemon") is None or not Path("/proc").is_dir(),
    reason="needs start-stop-daemon and /proc, as on the printer",
)


def boot_script(work_dir: Path, program: str) -> Path:
    script = work_dir / "S95print-scheduler"
    values = {
        "PID_FILE": str(work_dir / "service.pid"),
        "LOG_FILE": str(work_dir / "service.log"),
        "SERVICE_WORDS": shlex.join([sys.executable, "-u", "-c", program]),
    }
    script.write_text(filled_template(U1_BOOT_TEMPLATE, values), encoding="utf-8")
    script.chmod(0o755)
    return script


def wait_until_logged(log_file: Path, words: str) -> None:
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if log_file.is_file() and words in log_file.read_text():
            return
        time.sleep(0.05)
    raise AssertionError(f"{words!r} never came into the log")


def asked_to(script: Path, action: str) -> None:
    subprocess.run([str(script), action], check=True, timeout=30)


def test_the_service_runs_as_written_and_once(tmp_path: Path) -> None:
    script = boot_script(tmp_path, SAYS_ITS_WORDS)
    pid_file = tmp_path / "service.pid"
    asked_to(script, "start")
    time.sleep(SETTLE_SECONDS)
    try:
        first_pid = pid_file.read_text()
        asked_to(script, "start")
        assert pid_file.read_text() == first_pid
        assert "a 'quoted' $WORD" in (tmp_path / "service.log").read_text()
    finally:
        asked_to(script, "stop")
    assert not pid_file.exists()


def test_a_stop_returns_only_once_the_service_has_ended(tmp_path: Path) -> None:
    script = boot_script(tmp_path, ENDS_SLOWLY)
    asked_to(script, "start")
    wait_until_logged(tmp_path / "service.log", "ready to be stopped")

    asked_to(script, "stop")

    assert "finished" in (tmp_path / "service.log").read_text()


def test_stopping_what_does_not_run_is_no_failure(tmp_path: Path) -> None:
    asked_to(boot_script(tmp_path, SAYS_ITS_WORDS), "stop")
