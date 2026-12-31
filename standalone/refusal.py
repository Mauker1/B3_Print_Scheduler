# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The one way the installer stops: a reason, worded for the person at the printer."""

from __future__ import annotations


class InstallRefusedError(Exception):
    """A reason not to go on. The entry points print it and exit non-zero."""
