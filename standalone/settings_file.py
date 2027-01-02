# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The scheduler's settings without Bespok3d's app: a small JSON file, written once.

The service reads the same file the Bespok3d daemon would write, afresh each time, so an edit takes
effect without a restart. The names and defaults come from the manifest. A file that is already
there is the person's and is left alone.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def write_default_settings(settings_file: Path, manifest: dict[str, Any]) -> None:
    if settings_file.exists():
        return
    defaults = {field["key"]: field["default"] for field in manifest.get("config", [])}
    settings_file.write_text(json.dumps(defaults, indent=2) + "\n", encoding="utf-8")
