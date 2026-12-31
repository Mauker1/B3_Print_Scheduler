#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Uninstall Print Scheduler installed without Bespok3d. Run as root; see README.md."""

from __future__ import annotations

import sys

# Run with sudo from a git clone, this would leave caches its owner cannot remove.
sys.dont_write_bytecode = True

from standalone_cli import run_uninstall  # noqa: E402  the line above comes first

if __name__ == "__main__":
    sys.exit(run_uninstall(sys.argv[1:]))
