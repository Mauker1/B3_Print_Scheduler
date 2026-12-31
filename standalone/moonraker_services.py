# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The service's name in Moonraker's `moonraker.asvc`, so Moonraker may restart it.

Only on a host where the file exists: Moonraker writes its own default list when there is none,
and a file holding only our name would take the defaults away. Moonraker reads it when it starts.
"""

from __future__ import annotations

from pathlib import Path


def add_service_name(services_file: Path, service_name: str) -> bool:
    """Adds the name once. False when there is no such file to add it to."""
    if not services_file.is_file():
        return False
    text = services_file.read_text(encoding="utf-8")
    if service_name in listed_names(text):
        return True
    separator = "" if not text or text.endswith("\n") else "\n"
    services_file.write_text(f"{text}{separator}{service_name}\n", encoding="utf-8")
    return True


def remove_service_name(services_file: Path, service_name: str) -> None:
    if not services_file.is_file():
        return
    lines = services_file.read_text(encoding="utf-8").splitlines(keepends=True)
    kept_lines = [line for line in lines if line.strip() != service_name]
    services_file.write_text("".join(kept_lines), encoding="utf-8")


def listed_names(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines()]
