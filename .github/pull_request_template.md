<!-- For a release pull request, keep the checklist and tick it. For any other change, delete it. -->

## What changes

## Release checklist (a release brings its docs)

- [ ] `plugin/manifest.json` version bumped, and its `plugin/doc/CHANGELOG.md` entry says what changed for the user and why (the gate checks the entry exists)
- [ ] **The store's description** (`plugin/manifest.json`, `description`) says what is new; the gate checks that it names each per-print preference, each page language and the toolheads and finish time
- [ ] **README.md** (the repo's): its Status section says what is new; the gate checks the same words
- [ ] **plugin/doc/README.md** (the user docs the store page shows): what is new is in its section, and the rules table if a refusal changed; the gate checks the same words
- [ ] A new page language: its catalogue under `plugin/files/lib/print_scheduler/locale/`, and its word in `plugin/tests/test_release_docs.py`
- [ ] Tested on a printer: which printer, what was tried
- [ ] After the merge: the main-index fork synced, the tag on the merge commit, the store pull request read before merging
