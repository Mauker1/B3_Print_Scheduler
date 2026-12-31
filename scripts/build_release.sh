#!/usr/bin/env bash
# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# Build what a release tag publishes, into one folder, and the release notes beside it. The release
# workflow runs this; so can anyone, on their own machine, to see what a tag would publish before
# pushing it.
#
#   bash scripts/build_release.sh plugin-print-scheduler-v<version> [out-dir]
#
# It leaves the signed .b3, the package's store entry (print-scheduler.live.atom.json, written by the
# builder), and its README and CHANGELOG named print-scheduler-<version>-README.md and -CHANGELOG.md:
# the store page reads the docs released with the version it offers, and b3-builder's
# finalize-atom-urls finds them under exactly those names. The standalone tarball, the install
# without Bespok3d (standalone/README.md), goes beside them.
#
# Needs: jq, python3 and the b3-builder CLI (B3_BUILDER, default ~/.b3-builder's). The package is
# signed when B3D_SIGNING_KEY holds an armored private key (the builder reads it from there, never from argv),
# and left unsigned otherwise. Nothing here publishes: the workflow uploads what this leaves.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RELEASE_TAG="${1:?usage: scripts/build_release.sh plugin-print-scheduler-v<version> [out-dir]}"
OUT_DIR="${2:-$REPO_ROOT/dist/release}"
B3_BUILDER="${B3_BUILDER:-$HOME/.b3-builder/node_modules/.bin/b3-builder}"
ATOM_REPO="Mauker1/B3_Print_Scheduler"
PLUGIN_DIR="plugin"

cd "$REPO_ROOT"

# The tag names the plugin at the version its manifest declares, or nothing is built.
sh scripts/tag_version_guard.sh "$RELEASE_TAG"

plugin_name="$(jq -r '.name' "$PLUGIN_DIR/manifest.json")"
version="$(jq -r '.version' "$PLUGIN_DIR/manifest.json")"

# The changelog section of one version, without its heading: the release's notes.
changelog_section() {
    awk -v heading="## $version" '
        $0 == heading { inside = 1; next }
        inside && /^## / { exit }
        inside { print }
    ' "$PLUGIN_DIR/doc/CHANGELOG.md"
}

# The workflow uploads every file in the folder, so it starts empty: nothing from an earlier run can
# ride along. This script never deletes; empty it, or name another folder.
mkdir -p "$OUT_DIR"
OUT_DIR="$(cd "$OUT_DIR" && pwd)"
if [ -n "$(ls -A "$OUT_DIR")" ]; then
    echo "$OUT_DIR is not empty: empty it, or pass another folder" >&2
    exit 1
fi

"$B3_BUILDER" build --source "./$PLUGIN_DIR" --out "$OUT_DIR" --atom-repo "$ATOM_REPO"

# The README and CHANGELOG as release files, under the names b3-builder's release-doc-urls.ts looks
# for (docAssetName: <plugin>-<version>-<file>).
cp "$PLUGIN_DIR/doc/README.md" "$OUT_DIR/$plugin_name-$version-README.md"
cp "$PLUGIN_DIR/doc/CHANGELOG.md" "$OUT_DIR/$plugin_name-$version-CHANGELOG.md"

cp "$(python3 standalone/build_tarball.py)" "$OUT_DIR/"

changelog_section > "$OUT_DIR/release-notes.md"
if [ ! -s "$OUT_DIR/release-notes.md" ]; then
    echo "$PLUGIN_DIR/doc/CHANGELOG.md has no section for $version: write it before tagging" >&2
    exit 1
fi

echo "Built for $RELEASE_TAG into $OUT_DIR:"
ls -l "$OUT_DIR"
