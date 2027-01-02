# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The U1's write layer, turned on with the user's yes, and the Wi-Fi kept safe first.

`/etc` on a U1 is an overlay whose upper layer `S01aoverlayfs` deletes at every boot unless
`/oem/.debug` exists (read from the script on a U1, 2026-11-27). A firmware update removes the
flag and the layer; `/userdata` survives. Bespok3d's enrollment does the same three things in the
same order of concern, and this is written for this repo from that description:
the screen's saved Wi-Fi goes into use, the saved network is kept in `/userdata` with
`/etc/wpa_supplicant.conf` linked to it, and then the flag. The flag comes last, so a failure
before it leaves the layer to be wiped at the next boot as before.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path, PurePosixPath

from install_layout import followed, on_disk
from refusal import InstallRefusedError

WRITE_LAYER_FLAG = PurePosixPath("/oem/.debug")
LIVE_WIFI_CONFIG = PurePosixPath("/etc/wpa_supplicant.conf")
KEPT_WIFI_CONFIG = PurePosixPath("/userdata/cfg/wpa_config.conf")
SCREEN_WIFI_COPY = PurePosixPath("/oem/printer_data/gui/wpa_supplicant.conf")
# Where a saved network can be, most current first: the config the screen last connected with,
# the one Wi-Fi starts from at boot, and the screen's own saved copy.
WIFI_SOURCES = (PurePosixPath("/tmp/wpa_supplicant.conf"), LIVE_WIFI_CONFIG, SCREEN_WIFI_COPY)
SAVED_NETWORK = "network="


def write_layer_is_on(root: Path) -> bool:
    return on_disk(root, WRITE_LAYER_FLAG).exists()


def turn_write_layer_on(root: Path) -> str:
    """Turns the layer on and says, in one sentence, what became of the Wi-Fi."""
    put_screen_wifi_in_use(root)
    wifi_sentence = keep_wifi_in_userdata(root)
    on_disk(root, WRITE_LAYER_FLAG).touch()
    return wifi_sentence


def put_screen_wifi_in_use(root: Path) -> None:
    """A live config that is already a link is left alone: copying would write through it."""
    live_config = on_disk(root, LIVE_WIFI_CONFIG)
    screen_copy = on_disk(root, SCREEN_WIFI_COPY)
    if live_config.is_symlink() or not holds_saved_network(screen_copy):
        return
    shutil.copyfile(screen_copy, live_config)


def keep_wifi_in_userdata(root: Path) -> str:
    kept_config = on_disk(root, KEPT_WIFI_CONFIG)
    source = first_saved_network(root)
    if source is None:
        return "No saved Wi-Fi network was found, so there was none to keep (a wired printer)."
    kept_config.parent.mkdir(parents=True, exist_ok=True)
    if source != kept_config:
        shutil.copy2(source, kept_config)
    link_live_config(root)
    return f"The saved Wi-Fi network is kept in {KEPT_WIFI_CONFIG}, safe from firmware updates."


def first_saved_network(root: Path) -> Path | None:
    for printer_path in WIFI_SOURCES:
        candidate = followed(root, on_disk(root, printer_path))
        if holds_saved_network(candidate):
            return candidate
    return None


def link_live_config(root: Path) -> None:
    live_config = on_disk(root, LIVE_WIFI_CONFIG)
    if live_config.is_symlink() and os.readlink(live_config) == str(KEPT_WIFI_CONFIG):
        return
    new_link = live_config.with_name(".wpa_supplicant.conf.print-scheduler")
    if new_link.is_symlink() or new_link.exists():
        new_link.unlink()
    new_link.symlink_to(str(KEPT_WIFI_CONFIG))
    new_link.replace(live_config)
    if os.readlink(live_config) != str(KEPT_WIFI_CONFIG):
        raise InstallRefusedError("The live Wi-Fi config could not be linked to the kept one.")


def holds_saved_network(config: Path) -> bool:
    try:
        return SAVED_NETWORK in config.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
