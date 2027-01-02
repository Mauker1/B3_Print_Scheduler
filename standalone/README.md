<!--
SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
SPDX-License-Identifier: AGPL-3.0-or-later
-->

# Installing Print Scheduler without Bespok3d

The same service, page and Moonraker component as the Bespok3d plugin, installed by a small Python
program you run on the printer. It is one or the other: if Bespok3d has the plugin installed,
uninstall it there first. The installer refuses until you do.

It works on two kinds of printer:

- **A Klipper printer on a Raspberry Pi or similar**, where Klipper and Moonraker run as the systemd
  services `klipper` and `moonraker` (a KIAUH or MainsailOS install, for example), with Fluidd or
  Mainsail behind nginx. It needs Python 3.9 or newer, which `python3 --version` tells you.
  Several printers on one computer are not supported yet.
- **A Snapmaker U1** on stock firmware.

**State: installed, installed again and uninstalled on a Klipper printer on a Raspberry Pi
(2027-01-02). On a Snapmaker U1 it has only run against pretend printers so far.**

Installing restarts Moonraker, so do it between prints. The installer refuses while one is running.
If a print starts while it works, it leaves Moonraker alone and asks you to run it again afterwards.

## On a Klipper printer

Over SSH, as your usual user:

```sh
cd ~
git clone https://github.com/Mauker1/B3_Print_Scheduler.git print-scheduler
sudo python3 ~/print-scheduler/standalone/install.py
```

The page is then at `http://<printer>/print-scheduler/`.

**Updating:** it is on the update page of Fluidd and Mainsail, beside Klipper and Moonraker. The
installer adds it. When a release's notes ask for it, run the installer again too.

## On a Snapmaker U1

1. Download `print-scheduler-<version>-standalone.tar.gz` from the release, and copy it to the
   printer:

   ```sh
   scp print-scheduler-<version>-standalone.tar.gz root@<printer>:/tmp/
   ```

2. Log in, unpack it and run the installer:

   ```sh
   ssh root@<printer>
   cd /tmp && python3 -m tarfile -e print-scheduler-<version>-standalone.tar.gz .
   python3 print-scheduler-<version>-standalone/standalone/install.py
   ```

3. **The write layer.** A U1 throws away changes to its system files at every boot unless its write
   layer is on (the file `/oem/.debug`). The service needs it to start at boot. If it is off, the
   installer explains this and asks before turning it on, and keeps your saved Wi-Fi in `/userdata`
   first. Answer anything but yes and nothing is changed. `--yes` answers it unasked.

**Updating:** run the installer from a newer tarball.

**After a firmware update** the write layer, the boot script, the component and the nginx line are
gone. Your schedule and settings are not. Run the installed copy again to put everything back:

```sh
python3 /userdata/print-scheduler/standalone/install.py
```

The tarball works on a Klipper printer too, with `sudo`, but it cannot be updated from the web
interface. It refuses where there is a git clone already, so that it never replaces its files.

## Settings

Without the Bespok3d app, the settings are a small file. An edit takes effect without a restart.

| Setting | What it is | Default |
| --- | --- | --- |
| `START_TOLERANCE_MINUTES` | How many minutes late a job may still start | 5 |
| `SETTLED_JOBS_KEPT` | How many finished and cancelled jobs the list shows | 25 |
| `LANGUAGE` | The page's language until a reader picks another: `en` or `pt-BR` | `en` |

The file is `~/printer_data/print-scheduler/settings.json`, and on a U1
`/userdata/print-scheduler/var/settings.json`.

## Uninstalling

```sh
sudo python3 ~/print-scheduler/standalone/uninstall.py
```

On a U1, `python3 /userdata/print-scheduler/standalone/uninstall.py`. It takes out everything the
table below lists and restarts Moonraker. The schedule and the settings stay unless you add
`--remove-data`. A git clone is left for you to delete.

## What the installer changes

| | Klipper printer | Snapmaker U1 |
| --- | --- | --- |
| Code | the clone, or `~/print-scheduler/` | `/userdata/print-scheduler/` |
| Schedule and settings | `~/printer_data/print-scheduler/` | `/userdata/print-scheduler/var/` |
| Log | `~/printer_data/logs/print-scheduler.log` | `/userdata/print-scheduler/var/print-scheduler.log` |
| Start at boot | `/etc/systemd/system/print-scheduler.service` | `/etc/init.d/S95print-scheduler`, started by one marked line in the stock `/etc/init.d/S99input-event-daemon` |
| Web page | one marked `include` line in the nginx site | the same |
| Moonraker component | a link, `scheduled_prints.py`, in Moonraker's `components` folder | the same |
| Moonraker config | `print-scheduler.cfg` beside `moonraker.conf`, and one include line | the same, and the line in the firmware's own copy too |
| Other | the name in `moonraker.asvc`; the link's name in Moonraker's `.git/info/exclude`, so its update page does not warn about it | the write layer and the kept Wi-Fi, after your yes |

If nginx refuses its line, the line is taken out again. If Moonraker does not come back with the
component, everything of the scheduler's is taken out of Moonraker and the installer restarts it once
more, unless a print has started by then. It tells you when you have to restart Moonraker yourself.
The scheduler stays installed, with its own page, which needs a working Moonraker. An install or uninstall that stops halfway can be run again.

## For developers

`python3 standalone/build_tarball.py` packs the tarball into `dist/`. The installer reads the
service's command from `plugin/manifest.json`, so this install and Bespok3d's run the same command.
The tests in `tests/` install the real tarball into pretend printers under a temporary folder;
nothing in them touches a real nginx, systemd or Moonraker.
