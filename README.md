<!--
SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
SPDX-License-Identifier: AGPL-3.0-or-later
-->

# B3 Print Scheduler

A [Bespok3d](https://github.com/Bespok3d) plugin that starts a print at a time you choose.

Pick a sliced file that is already on the printer, pick when it should start, and the printer starts
it for you. Upload in the evening, print at six.

The scheduler refuses far more often than it starts. It will not start a job on a printer that is
not idle, it will not start a job whose time has already passed, and it records a reason for every
job it did not start. It cannot see the bed, and it does not pretend to.

Bespok3d runs on stock Klipper firmware, so nothing here needs a custom firmware flash. The plugin
ships as a signed `.b3` package that the Bespok3d desktop app installs onto the printer. It also
installs [without Bespok3d](standalone/README.md), on a Klipper printer or a Snapmaker U1.

## Status

Working, and proven on hardware. It schedules a print, starts it at the time you chose, and says
what became of it. It measures how long your own printer spends getting ready rather than
guessing, separately for prints that level the bed and prints that do not, so the finish time it
projects is your printer's rather than a number somebody wrote down. Multi tool files are matched
to the toolheads by colour and material, and refused up front when the machine cannot run them.
Each job carries its own choice of bed levelling and timelapse where the printer offers them, and
the page is in English and Brazilian Portuguese. On a Snapmaker U1 a scheduled start sends what
the printer's own screen sends, so each toolhead the print uses loads its filament from the side
feeder first, as it does for a print started at the printer.

Since 0.8.0 every job says which nozzle its file was sliced for, with a warning while you schedule
when a toolhead has another one fitted. The schedule can also be read and changed through Moonraker, by a small component that
passes every request to the scheduler. It is what a card in Fluidd or Mainsail would use.

Since 0.8.1 it also installs without Bespok3d ([how](standalone/README.md)), and it runs on Python
3.9 or newer.

Tested against a Snapmaker U1 running Klipper and Moonraker, and against an Ender 2 Pro Max
running mainline Klipper, Moonraker and Mainsail. Nothing in it is specific to either.

### What uninstalling does, and does not do

Uninstalling removes the plugin, its settings and its web location, and the scheduler with them,
so nothing scheduled can start while it is uninstalled. **It does not delete your schedule.** The
schedule lives in a data directory, which the Bespok3d daemon preserves across an uninstall by
design so that plugins do not throw away your data, and a reinstall picks it up again. The plugin
README says what then happens to jobs whose time passed in the meantime. If you want a scheduled
print gone for good, cancel it in the plugin before uninstalling.

## Layout

```text
plugin/                 the plugin, and the unit b3-builder packs
  manifest.json         the release contract; bumping its version cuts a release
  files/                the payload, mirroring where things land on the printer
    bin/                the entry point the manifest names
    lib/print_scheduler/ the service itself
    moonraker/          the Moonraker component, which only passes requests on
    etc/nginx/locations/ the plugin's own nginx location file
    etc/moonraker/      the config section that loads the component
  doc/                  user-facing docs, linked from the catalog entry
  tests/                runs against a stand-in Moonraker and an injected clock
scripts/check.sh        the gate
standalone/             the installer for a printer without Bespok3d, and its tests
lib_bespok3d/           submodule: shared gate helpers and workspace detectors
```

## Build

```sh
npm install --prefix ~/.b3-builder github:Bespok3d/b3-builder
~/.b3-builder/node_modules/.bin/b3-builder build \
  --source ./plugin --out dist --atom-repo Mauker1/B3_Print_Scheduler
```

Install it for testing by dragging the resulting `.b3` onto the Bespok3d desktop app window. Nothing
needs to be published to test it.

## The gate

```sh
bash scripts/check.sh
```

Green before anything is done. It needs the `lib_bespok3d` submodule, so clone with
`--recurse-submodules`.

## Contributing

[CONTRIBUTING.md](CONTRIBUTING.md) has the full setup, the release path and the licence terms.
[CLAUDE.md](CLAUDE.md) is the contract for changes, for humans and for AI assistants alike.

## Licence

GNU Affero General Public License v3.0 or later. See [LICENSE](LICENSE).
