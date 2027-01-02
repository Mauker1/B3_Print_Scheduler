# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Finding the web interface's nginx site, and the one line this install adds to it.

The plugin's location file has to sit inside the `server` block that proxies Moonraker, because
it uses that block's `apiserver` upstream and answers on the same address. On the U1 that is the
`fluidd` site and on a Klipper host with Mainsail the `mainsail` one (both measured).
The line carries a mark, so the uninstaller removes exactly what the installer added, and finds
it whatever other sites were enabled since.
"""

from __future__ import annotations

import re
from pathlib import Path, PurePosixPath

from install_layout import followed, on_disk
from refusal import InstallRefusedError

NGINX_MAIN_CONFIG = PurePosixPath("/etc/nginx/nginx.conf")
NGINX_SHARED_CONFIGS = PurePosixPath("/etc/nginx/conf.d")
NGINX_SITES_ENABLED = PurePosixPath("/etc/nginx/sites-enabled")
MOONRAKER_PROXY = "http://apiserver"
INCLUDE_MARK = "# print-scheduler, standalone install"

APISERVER_UPSTREAM = re.compile(r"^\s*upstream\s+apiserver\s*\{", re.MULTILINE)
SERVER_BLOCK = re.compile(r"^\s*server\s*\{", re.MULTILINE)
NGINX_COMMENT = re.compile(r"#[^\n]*")
BRACE_DEPTH_STEP = {"{": 1, "}": -1}


def moonraker_site(root: Path) -> Path:
    """The one enabled site that proxies Moonraker, with its link followed so the link stays."""
    moonraker_sites = enabled_sites_with(root, MOONRAKER_PROXY)
    if len(moonraker_sites) == 1:
        return moonraker_sites[0]
    raise InstallRefusedError(
        f"Expected one nginx site in {NGINX_SITES_ENABLED} that proxies Moonraker, and found "
        f"{len(moonraker_sites)}, so the installer does not know where its line goes."
    )


def sites_with_our_line(root: Path) -> list[Path]:
    return enabled_sites_with(root, INCLUDE_MARK)


def enabled_sites_with(root: Path, wanted_text: str) -> list[Path]:
    sites_enabled = on_disk(root, NGINX_SITES_ENABLED)
    enabled = sorted(sites_enabled.iterdir()) if sites_enabled.is_dir() else []
    sites = [followed(root, site) for site in enabled]
    return [site for site in sites if wanted_text in readable_text(site)]


def require_apiserver_upstream(root: Path) -> None:
    shared = on_disk(root, NGINX_SHARED_CONFIGS)
    configs = [on_disk(root, NGINX_MAIN_CONFIG), moonraker_site(root)]
    configs += sorted(shared.glob("*.conf")) if shared.is_dir() else []
    if any(APISERVER_UPSTREAM.search(readable_text(config)) for config in configs):
        return
    raise InstallRefusedError(
        "nginx defines no apiserver upstream, which the plugin's page relies on."
    )


def with_include(site_text: str, location_file: PurePosixPath) -> str:
    """The site with our include line at the end of its server block, once.

    A line of ours that names another folder goes: nginx would not start again once that is gone.
    """
    include_line = f"    include {nginx_word(location_file)};  {INCLUDE_MARK}\n"
    if include_line in site_text:
        return site_text
    site_text = without_include(site_text)
    code = NGINX_COMMENT.sub(lambda comment: " " * len(comment.group()), site_text)
    server_blocks = list(SERVER_BLOCK.finditer(code))
    if len(server_blocks) != 1:
        raise InstallRefusedError(
            f"The nginx site has {len(server_blocks)} server blocks; the installer only knows "
            "where its line goes in a site with one."
        )
    closing = closing_brace(code, server_blocks[0].end() - 1)
    line_start = site_text.rfind("\n", 0, closing) + 1
    return site_text[:line_start] + include_line + site_text[line_start:]


def nginx_word(path: PurePosixPath) -> str:
    """A path as one word of nginx's configuration, spaces and all."""
    escaped = str(path).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def without_include(site_text: str) -> str:
    kept_lines = [line for line in site_text.splitlines(keepends=True) if INCLUDE_MARK not in line]
    return "".join(kept_lines)


def closing_brace(code: str, opening: int) -> int:
    depth = 0
    for index in range(opening, len(code)):
        depth += BRACE_DEPTH_STEP.get(code[index], 0)
        if depth == 0:
            return index
    raise InstallRefusedError("The nginx site's server block never closes.")


def readable_text(config: Path) -> str:
    try:
        return config.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
