# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A release brings its docs: what a test can hold of them (his rule, 2026-12-15).

What a person reads before installing (the store's description, the repo's README) and while
setting up (the plugin's own README, which the store page shows) has to keep up with what the
plugin does. Two things are mechanical and held here:

- **What the plugin offers is named** in all three. Where the plugin's own code can say what it
  offers, it is read from there, so a new per-print preference or a new page language fails the
  gate until all three name it: the preferences a job carries (its optional yes or no fields),
  and the languages under `locale/`. The rest of the list is short and written by hand.
- **The version has its changelog entry**, under a heading of the same number.

The rest takes judgment (does the README's section for a new feature say enough) and is the
release pull request's checklist (`.github/pull_request_template.md`).
"""

from __future__ import annotations

import dataclasses
import json
import re
from pathlib import Path

import pytest
from print_scheduler.jobs import Job

REPO = Path(__file__).parents[2]
PLUGIN = REPO / "plugin"
LOCALE = PLUGIN / "files" / "lib" / "print_scheduler" / "locale"

# The word a reader looks for, for each per-print preference a job carries.
PREFERENCE_WORDS = {
    "level_bed": "level",
    "record_timelapse": "timelapse",
}

# The word a reader looks for, for each language the page ships.
LANGUAGE_WORDS = {
    "en": "English",
    "pt-BR": "Portuguese",
}

# What no single list in the code holds, and every reader should still find.
FEATURE_WORDS = ("toolhead", "finish", "through Moonraker", "nozzle")

WHERE_PEOPLE_READ = ("the store's description", "README.md", "plugin/doc/README.md")


def manifest() -> dict[str, object]:
    return dict(json.loads((PLUGIN / "manifest.json").read_text(encoding="utf-8")))


def text_of(where: str) -> str:
    if where == "the store's description":
        return str(manifest()["description"])
    return (REPO / where).read_text(encoding="utf-8")


def preference_fields() -> set[str]:
    """A job's per-print preferences: the fields that may be yes, no, or left to the printer."""
    return {field.name for field in dataclasses.fields(Job) if field.type == "bool | None"}


def shipped_languages() -> set[str]:
    return {catalogue.stem for catalogue in LOCALE.glob("*.json")}


def test_every_preference_a_job_carries_has_a_word_here() -> None:
    assert preference_fields() == set(PREFERENCE_WORDS)


def test_every_language_the_page_ships_has_a_word_here() -> None:
    assert shipped_languages() == set(LANGUAGE_WORDS)


ALL_WORDS = (*PREFERENCE_WORDS.values(), *LANGUAGE_WORDS.values(), *FEATURE_WORDS)


@pytest.mark.parametrize("word", ALL_WORDS)
@pytest.mark.parametrize("where", WHERE_PEOPLE_READ)
def test_what_the_plugin_offers_is_named_where_people_read(word: str, where: str) -> None:
    assert word.lower() in text_of(where).lower(), (
        f"{where} does not name {word!r}: a release brings its docs"
    )


def test_the_version_has_its_changelog_entry() -> None:
    changelog = (PLUGIN / "doc" / "CHANGELOG.md").read_text(encoding="utf-8")
    version = re.escape(str(manifest()["version"]))
    assert re.search(rf"^## {version}$", changelog, re.M), "the version has no changelog entry"
