# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Test setup.

The installer's files sit flat in `standalone/`, the way they sit in the unpacked tarball, where
one imports another by its bare name. The folder goes on the path here, appended, never inserted.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

STANDALONE_DIR = Path(__file__).resolve().parent.parent

if str(STANDALONE_DIR) not in sys.path:
    sys.path.append(str(STANDALONE_DIR))


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch: pytest.MonkeyPatch) -> None:
    """What never comes back is asked as often as ever, without the pauses."""
    monkeypatch.setattr("moonraker_requests.SECONDS_BETWEEN_LOOKS", 0.0)
    monkeypatch.setattr("service_control.SECONDS_BETWEEN_LOOKS", 0.0)
