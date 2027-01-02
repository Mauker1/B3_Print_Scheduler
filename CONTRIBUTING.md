<!--
SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
SPDX-License-Identifier: AGPL-3.0-or-later
-->

# Contributing

Thanks for working on a Bespok3d plugin. Bespok3d is a printer-agnostic plugin manager for Klipper
printers that runs on stock firmware, with no custom-firmware flashing. This repo publishes the
`print-scheduler` plugin as a signed `.b3` package that the desktop app installs onto a printer through
the on-printer daemon.

The plugin lets you pick a sliced file that is already on the printer and a time for it to start, and
starts it for you at that time. It refuses far more often than it starts, and every refusal is recorded
with a reason.

## Before you write code

Read [CLAUDE.md](CLAUDE.md). It is the contract for changes here: the plugin model (a plugin declares
WHAT the printer should end up with, never a script that runs on the printer), the non-negotiables
(RULE ZERO: no em-dash or en-dash; every identifier carries domain meaning; nesting beyond one level
is suspicious; rule of three; extend upstream additively; never commit a real secret or LAN value),
and the working procedure. If you use an AI assistant (many contributors do), point it at that file;
`AGENTS.md` sends non-Claude tools there too.

**Writing a plugin of your own?** The full plugin documentation lives with the build tool:
[Bespok3d/b3-builder/doc](https://github.com/Bespok3d/b3-builder/tree/main/doc). It covers the
anatomy of a plugin, its manifest and its `.b3` package, the six kinds of plugin, signing, the
release Action, channels, local testing and publishing.

## Quick start: from clone to pull request

Six steps. A change is ready for review when all six are done and the gate is green.

### 1. Install the tools

| Tool | Why | macOS | Linux |
| --- | --- | --- | --- |
| git 2.23 or newer | `git switch` and cloning submodules in one pass | preinstalled, or `brew install git` | `sudo apt install git` |
| Python 3.11 | the printer's runtime; the gate pins it and refuses to run on another version | `brew install python@3.11`, or `brew install uv` | install `uv` (`curl -LsSf https://astral.sh/uv/install.sh \| sh`) and the gate provisions 3.11 itself |
| Node 20 or newer | runs the shared detectors (the em-dash guard, workflow pinning) | `brew install node` | `nvm install 20`; distro packages are usually older than 20 |
| shellcheck | lints this repo's shell scripts | `brew install shellcheck` | `sudo apt install shellcheck` |
| GitHub CLI (optional) | opens the pull request from the terminal | `brew install gh` | see [cli.github.com](https://cli.github.com) |

You also need an SSH key on your GitHub account (`ssh -T git@github.com` should greet you by name).
This repo is private, and so is `Bespok3d/lib_bespok3d`, which it carries as a submodule. Ask the
maintainer for read access to both before you clone: access to one does not imply access to the other,
because this repo lives in a personal namespace and the shared gate library lives in the Bespok3d org.

The gate builds its own Python tool venv under `lib_bespok3d/tooling/` the first time you run it.
Nothing is installed into your system Python.

**This plugin has no runtime dependencies.** It is written against the Python standard library only, so
there is nothing to `pip install` before the tests will run, no `requirements.txt`, no baked wheels, and
no arm64 wheel to go looking for. Keep it that way: a dependency here has to earn a venv on the printer,
and so far none has.

### 2. Clone with the submodule

`lib_bespok3d` carries the shared gate helpers and the workspace detectors, and nothing in this repo
checks out green without it. Changes are made on `dev`, so clone that branch:

```sh
git clone --recurse-submodules --branch dev git@github.com:Mauker1/B3_Print_Scheduler.git
cd B3_Print_Scheduler
```

Already cloned, or seeing `lib_bespok3d/tooling/gate-lib.sh: No such file or directory`? Run this
once from the repo root:

```sh
git submodule sync --recursive && git submodule update --init --recursive
```

The submodule is pinned to an absolute SSH URL, `git@github.com:Bespok3d/lib_bespok3d.git`, rather
than to the relative `../lib_bespok3d.git` that sibling repos use. A relative URL resolves against this
repo's origin, and this repo is not in the Bespok3d org, so it would look for the gate library in the
wrong namespace and fail with a confusing "Repository not found".

The practical consequence is that you should clone this repo over SSH. Cloning over HTTPS still fetches
the submodule over SSH and stops on a permission error. The fix is either to use SSH, or to tell git to
rewrite the protocol for you:

```sh
git config --global url."https://github.com/".insteadOf "git@github.com:"
```

### 3. Branch off `dev`

```sh
git switch dev && git pull
git switch -c <short-name-for-your-change>
```

### 4. Make the change

Only what your user story needs. Keep `plugin/doc/README.md` and `plugin/doc/CHANGELOG.md` current when
behavior or config changes, and add a regression test in the same change. The rules the reviewer applies
are in [CLAUDE.md](CLAUDE.md), and RULE ZERO (no em-dash, no en-dash) covers your commit message too.

Two things specific to this plugin are easy to get wrong:

- **Every URL the page emits must be relative.** nginx publishes the plugin under a prefix, strips it
  before proxying, and never tells the service what it was. An absolute path such as a `Location: /`
  redirect sends the user to the printer dashboard, and it tests perfectly against the service port.
- **What the printer can do is read from the printer.** Macro names, the timelapse component, and a
  file's tool and material data are fetched from Moonraker when they are needed. Do not hardcode a macro
  name, and do not render a control for a capability that was not found.

### 5. Run the gate until it is green

```sh
bash scripts/check.sh
```

It runs the shared workspace detectors (release-trigger, manifest-origin, workflow pinning, the em-dash
guard, shellcheck) plus ruff, mypy and pytest over the plugin's Python. On a failure, fix the cause. If a
detector is genuinely wrong about one line, justify that one line at the smell
(`# gate-allow <metric>: <reason>`); never mute a check to make a number go down.

**Check that shellcheck actually ran.** Where it is not installed, `shellcheck_repo` prints
`skipped (not installed)` and the summary still says all checks passed, with a check count that quietly
differs from the one the maintainer sees. If you touched any shell, confirm the line in the output.

### 6. Commit, push and open the pull request

```sh
git commit -am "<what changed and why>"
git push -u origin <your-branch>
gh pr create --base dev --fill      # or open the link that git push prints
```

The pull request targets `dev`. CI runs the plugin's tests on it as the `tests` check
(`.github/workflows/tests.yml`, which runs `plugin/tests/run.sh`), and a pull request cannot merge
until that check is green. CI cannot run the rest of the gate, because the gate needs the private
`lib_bespok3d` submodule and the repo's own token cannot read it. A green `tests` check is therefore
not a green gate: run `scripts/check.sh` yourself before you push.

## Tests

Tests live in `plugin/tests/` and run against a stand-in Moonraker and an injected clock, so no printer
is needed and no test waits on real time. A test describes a situation as data: what the printer
reported, what the file's metadata said, and what time it is.

Three kinds of test carry most of the weight here.

- **Manifest tests**, for the promises that only fail after an install: every placed file exists, every
  service argument naming a plugin file points at a real one, the declared port is the one the service
  is told to bind, and every path in the router is a path the nginx location actually serves.
- **Decision tests**, one per outcome in the table in `plugin/doc/README.md`. A job either starts or is
  cancelled with a reason, and there is a test for each reason, including the two that matter most: a
  job that came due while the printer was off, and a job that came due while the printer was busy.
- **Page tests**, which are cheap assertions on the rendered HTML and stand in for a browser the gate
  does not have. The page must emit no absolute path of its own, and no form control may share a name
  with a property of `HTMLFormElement`. Both of those shipped as real bugs in a sibling plugin and both
  passed every server-side test.

A fix ships with a regression test in the same change: one that fails on the old behaviour and passes on
the new.

## Checking the page in a browser

The gate covers the plugin's Python. It cannot cover whether a button does anything, and in a
sibling plugin that gap shipped two bugs that every server-side test passed.

```sh
pip install playwright && playwright install chromium
python3 scripts/check-in-browser.py
```

Most managed Python installations now refuse to install into themselves, so if that first line is
rejected, put it in a virtualenv instead. `.venv` at the repo root is already ignored:

```sh
python3 -m venv .venv
.venv/bin/pip install playwright
.venv/bin/playwright install chromium
.venv/bin/python scripts/check-in-browser.py
```

It serves the real page against a stand-in printer and drives it in headless Chromium: that the
file list, the tool display and the estimate are on screen before anything is clicked, that
scheduling is refused until a file, a time and the promise about the bed are all there, that
scheduling and cancelling actually change the lists, and that a multi tool file explains itself
and stays refused. It fails on a console error too.

Run it after touching the page. Nothing runs it for you, and it is not in the gate because a
browser download is a lot to ask of someone working on a printer plugin. The two rules it taught a
sibling plugin are in the suite instead, as cheap assertions on the rendered HTML: no form control
may share a name with a property of HTMLFormElement, and the page may not emit an absolute path.
That second one cannot be checked by this harness, which serves the page at the root where a
relative URL and an absolute one both happen to work.

## Running it against a real printer without installing it

The service is standard library Python that talks to Moonraker over HTTP, so it does not need the
daemon, nginx, or a `.b3` to run. Point it at any printer on your network:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 plugin/files/bin/print-scheduler.py \
  --moonraker http://<printer>:7125 \
  --bind 127.0.0.1 --port 8095 \
  --state /tmp/sched.json --user-vars /tmp/vars.json
```

Then open `http://127.0.0.1:8095/`. Your browser only talks to this service and this service talks
to Moonraker, so there is no cross origin problem to solve.

`PYTHONDONTWRITEBYTECODE=1` matters: the entry point puts `plugin/files/lib` on the path, so
without it Python leaves `__pycache__` under `plugin/files/`, which is exactly what
`test_nothing_that_should_not_ship_is_under_files` refuses to let into a package.

This is how the plugin gets exercised against a printer that is not a Snapmaker U1. It reads and
it renders; starting a print that way starts a real print, so do it deliberately.

## Building locally

The builder is installed into its own prefix. Do not use `npx b3-builder`: it resolves to whatever copy
npm cached earlier, which silently builds against an out of date manifest schema. And do not run a plain
`npm install` here: with no `package.json` in this repo it installs into the nearest one above it.

```sh
npm install --prefix ~/.b3-builder github:Bespok3d/b3-builder
~/.b3-builder/node_modules/.bin/b3-builder build \
  --source ./plugin --out dist --atom-repo Mauker1/B3_Print_Scheduler
```

No `--bake` is needed while the plugin has no Python dependencies. Check what you produced before
installing it:

```sh
unzip -l dist/print-scheduler-<version>.b3
unzip -p dist/print-scheduler-<version>.b3 manifest.json | jq '.files[].path'
```

Nothing may be in the archive that is not in `files[]`: the daemon refuses a package with an unlisted
member, so a stray `.DS_Store` is a failed install, not a cosmetic problem.

Install it for testing by dragging the `.b3` onto the Bespok3d desktop app window. Nothing needs to be
published to test it. Bump the patch version on every build you test, so you are never wondering which
one is installed.

## Release

Work reaches `main` in two steps:

1. Each change is its own branch off `dev`, merged into `dev` by a pull request.
2. When `dev` holds the next version, a pull request from `dev` into `main` brings it there.
   `plugin/manifest.json` and `plugin/doc/CHANGELOG.md` must already agree on that version.
   Merge it with a merge commit, not a squash or a rebase, so the commits on `dev`, and any tag
   already on one of them, stay reachable from `main`.

Before the tag, the release's pull request carries its docs, as its checklist says
(`.github/pull_request_template.md`): the store's description in `plugin/manifest.json`, the
repo's README and `plugin/doc/README.md`. `plugin/tests/test_release_docs.py` fails the gate when
one of them leaves out a per-print preference, a page language, the toolheads or the finish time,
or when the version has no changelog entry.

Then tag the merge on `main` with this plugin's name and that exact number, and push the tag:

```sh
git checkout main
git pull
git tag plugin-print-scheduler-v<version>
git push origin plugin-print-scheduler-v<version>
```

A push to a branch publishes nothing. CI runs the tests against the tagged commit, then
`scripts/build_release.sh` with the `b3-builder` CLI pinned in `release.yml`, which packs and signs
the `.b3` and packs the standalone tarball; it cuts a release with both, the README and CHANGELOG,
and opens a pull request
adding the plugin's atom to `Bespok3d/main-index` from this account's fork; the index maintainers
accept it. The same script shows on your own machine what a tag would publish
(`bash scripts/build_release.sh plugin-print-scheduler-v<version>`, unsigned without
`B3D_SIGNING_KEY`). Keep the builder pin at the version `Bespok3d/main-index` checks submissions
with: the index refuses an atom that leaves out a field its builder derives from the signed
package. That needs two repo secrets:
`REGISTRY_SIGNING_KEY` (the publisher key, whose public half is in `Mauker1/bespok3d-publisher`)
and `CONTRIBUTOR_TOKEN` (a classic token of this account with the `public_repo` scope only, 90 days).
Before pushing a release tag, press Sync fork on `Mauker1/main-index` if it is behind: the token has
no `workflow` scope, so GitHub refuses a push to the fork that brings in upstream workflow changes,
and the release then goes out without its index pull request.
Do not hand-edit `index.json`, the `.atom.json`, `index.json.sig`, or anything under `dist/`: those
are generated and signed by CI.

**A run that failed after the release was created** (the store entry step or the index pull
request, say) cannot simply be re-run: `gh release create` refuses a tag that already has a
release, which is what keeps a run from ever overwriting what was published. Nor can the published
release be reused, because a re-run builds and signs the package again, and the store entry it
writes describes that new package, not the one on the release. So delete the release, keep the tag,
fix the cause, and re-run the workflow, which publishes the release again from the same tagged
commit.

- **First close the index pull request, if the failed run opened one**, and check that it was not
  merged. A re-run opens a new one rather than updating it, and the old one points at the files of
  the release about to be deleted: merged later, it would list downloads that no longer exist.
- **Only a cause outside the tagged commit is fixed this way**: a secret, an expired token, the
  fork out of sync, the index briefly refusing. A re-run builds from the commit the tag names, so a
  fix to `release.yml`, its pinned builder or Action, or anything else in the repo does not reach
  it. That fix goes out as a new version, with a tag of its own.
- **A release the store already lists stays.** It is fixed by a new version, never deleted.

```sh
gh release delete plugin-print-scheduler-v<version> --repo Mauker1/B3_Print_Scheduler
```

### Hotfix

A fix that cannot wait for the next release from `dev` starts from `main`:

1. Branch `hotfix/<what>` off `main`. Fix it, bump the patch version in `plugin/manifest.json`,
   write its `plugin/doc/CHANGELOG.md` entry in the same change, and run the gate.
2. Open a pull request into `main`, merge it with a merge commit once `tests` is green, and tag the
   merge on `main` as for any release.
3. Bring `main` back into `dev` through a branch, never directly:

   ```sh
   git checkout dev
   git pull
   git checkout -b sync/main-into-dev
   git merge main
   git push -u origin sync/main-into-dev
   ```

   Then open a pull request into `dev` and merge it with a merge commit. Not a squash: a squash
   gives `dev` the changes without the history, so the next pull request from `dev` into `main`
   would carry the hotfix again and could conflict with itself. Conflicts are usually only the
   version in `plugin/manifest.json` and `plugin/doc/CHANGELOG.md`: keep both changelog entries,
   newest first, and keep `dev`'s next version above the hotfix's. Resolve them on this branch, not
   with GitHub's conflict editor, which would write the resolution onto `main`, where the ruleset
   refuses it.

## What a good change looks like

- Scoped to a clear user story; only what the story needs.
- Follows the rules in CLAUDE.md; passes the gate green.
- Ships a regression test in the same change.
- Keeps `plugin/doc/README.md` and `plugin/doc/CHANGELOG.md` current when it changes behavior or config.

## Constraints

- The maintainer owns git history and releases; submit changes as a pull request against `dev`.
- Never SSH-mutate or reconfigure a live printer without explicit authorization; a serial port on a
  printer may be a live Klipper MCU link. Read-only diagnosis is fine.
- This plugin starts prints. Anything that widens what it will start, or narrows what it refuses, is a
  change to a safety surface and needs the reasoning written down in the pull request, not just the
  code.

## Signing off your work

Every commit must carry a `Signed-off-by` line. It is your statement that you wrote the change, or
that you otherwise have the right to contribute it, under the terms of the Developer Certificate of
Origin (<https://developercertificate.org/>). Git writes the line for you:

```sh
git commit -s -m "your message"
```

A pull request whose commits are not signed off cannot be merged.

## Licence

This repository is under the GNU Affero General Public License, version 3 or later. The full text is in
[LICENSE](LICENSE).

By contributing you agree that your contribution is licensed under those same terms. You keep the
copyright in what you write. There is no copyright assignment and no contributor licence agreement to
sign.
