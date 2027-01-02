# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The scheduler page.

Three rules govern everything here, and the first two shipped as real defects in a sibling plugin
while every server-side test passed.

Every URL this page emits is relative. nginx publishes the plugin under a prefix and strips it
before proxying, so the service never learns what the browser called it. An absolute path here
points at the printer dashboard instead of at us, and it tests perfectly against the service port.

No form control may share a name with a property of HTMLFormElement. This page uses no form at all
and gives no control a `name`, which sidesteps it entirely; the test stays as a guard for whoever
adds the first one.

Nothing from the printer is ever put into innerHTML. Filenames come from a slicer and a person, and
one of the files on the machine this was written against is called `顶盖前靴_TPU_13m5s.gcode`.
Everything is set with textContent.
"""

from __future__ import annotations

import json
from typing import Any

from print_scheduler.messages import ENGLISH, catalogue, known_tags

# Raw, so that a backslash in here means what JavaScript means by it rather than what Python
# does. The page holds a regular expression and two control characters, and Python would either
# eat them or warn about them on the way past.
PAGE_TEMPLATE = r"""<!DOCTYPE html>
<html lang="__LANGUAGE__">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Print Scheduler</title>
<style>
/* Bespok3d's palette, light and dark, and the card language of the Layer Intervalometer page,
   so two plugins from the same hands look like one family. System fonts and nothing fetched:
   the printer serves this page with no internet behind it. */
:root {
  color-scheme: light dark;
  --bg: oklch(96.5% 0.008 180); --bg-elev: oklch(99% 0.004 180);
  --bg-sunken: oklch(93.5% 0.012 180);
  --ink: oklch(22% 0.02 220); --ink-2: oklch(38% 0.018 220); --ink-3: oklch(54% 0.015 220);
  --line: oklch(89% 0.012 200); --line-strong: oklch(80% 0.018 200);
  --accent: oklch(52% 0.1 195); --accent-fg: oklch(99% 0.005 180);
  --accent-soft: oklch(52% 0.1 195 / 0.18); --accent-tint: oklch(94% 0.025 195);
  --ok: oklch(50% 0.13 155); --ok-bg: oklch(95% 0.04 155);
  --warn: oklch(55% 0.14 65); --warn-bg: oklch(96% 0.05 80);
  --bad: oklch(52% 0.16 25); --bad-bg: oklch(95.5% 0.035 25);
  --shadow: 0 1px 2px oklch(30% 0.02 60 / 0.06), 0 2px 8px oklch(30% 0.02 60 / 0.05);
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: oklch(20% 0.012 215); --bg-elev: oklch(24.5% 0.014 215);
    --bg-sunken: oklch(17% 0.012 215);
    --ink: oklch(96% 0.006 180); --ink-2: oklch(82% 0.01 200); --ink-3: oklch(64% 0.014 210);
    --line: oklch(32% 0.014 210); --line-strong: oklch(42% 0.018 205);
    --accent: oklch(74% 0.11 195); --accent-fg: oklch(16% 0.02 215);
    --accent-soft: oklch(74% 0.11 195 / 0.24); --accent-tint: oklch(30% 0.05 195);
    --ok: oklch(78% 0.14 155); --ok-bg: oklch(29% 0.06 155);
    --warn: oklch(80% 0.13 75); --warn-bg: oklch(29% 0.06 75);
    --bad: oklch(75% 0.14 25); --bad-bg: oklch(30% 0.06 25);
    --shadow: 0 1px 2px oklch(0% 0 0 / 0.3), 0 4px 14px oklch(0% 0 0 / 0.25);
  }
}
* { box-sizing: border-box; }
[hidden] { display: none !important; }
body { margin: 0 auto; max-width: 1180px; padding: 16px 16px 40px; background: var(--bg);
  color: var(--ink); font: 15px/1.5 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
h1 { font-size: 20px; margin: 0; } h2 { font-size: 15px; margin: 0; }
p { margin: 0; }
input, select, button { font: inherit; color: inherit; }
label { cursor: pointer; }
/* For a screen reader only: a sentence the eye already gets from a picture beside it. */
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0);
  white-space: nowrap; }
.quiet, .facts { font-size: 13px; color: var(--ink-3); }
.chip { font: 12px ui-monospace, Menlo, monospace; padding: 2px 8px; border-radius: 999px;
  border: 1px solid var(--line); }
.pill { display: inline-flex; align-items: center; gap: 6px; padding: 3px 10px;
  border-radius: 999px; font-size: 13px; font-weight: 600; white-space: nowrap; }
.pill::before { content: ""; width: 8px; height: 8px; border-radius: 50%;
  background: currentColor; }
/* Named apart from .warn and .stop, which are whole notices with a border and a box. */
.pill.is-ok { color: var(--ok); background: var(--ok-bg); }
.pill.is-warn { color: var(--warn); background: var(--warn-bg); }
.pill.is-bad { color: var(--bad); background: var(--bad-bg); }
.pill.is-idle { color: var(--ink-3); background: var(--bg-sunken); }
.tags { display: flex; flex-wrap: wrap; gap: 4px; }
.tag { font-size: 12px; padding: 1px 8px; border-radius: 999px; background: var(--bg-sunken);
  color: var(--ink-2); }
.tag.is-warned { background: var(--warn-bg); color: var(--ink); font-weight: 600; }
.tag.mine { background: var(--accent-tint); color: var(--accent); font-weight: 600; }
button { padding: 8px 14px; border-radius: 10px; border: 1px solid var(--line-strong);
  background: var(--bg-elev); font-weight: 600; cursor: pointer; }
button.small { padding: 4px 10px; font-size: 13px; border-radius: 8px; }
button.primary { background: var(--accent); color: var(--accent-fg); border-color: var(--accent); }
button.danger { color: var(--bad); }
button.armed { color: var(--accent-fg); background: var(--bad); border-color: var(--bad); }
button:disabled { opacity: 0.5; cursor: not-allowed; }
.field, select, input[type=search], input[type=datetime-local] { padding: 7px 10px;
  border: 1px solid var(--line-strong); border-radius: 8px; background: var(--bg);
  min-width: 0; }
.warn { padding: 10px 12px; border-left: 4px solid var(--warn); background: var(--warn-bg);
  border-radius: 0 10px 10px 0; font-size: 14px; display: flex; flex-direction: column;
  gap: 6px; align-items: flex-start; }
.stop { padding: 10px 12px; border-left: 4px solid var(--bad); background: var(--bad-bg);
  border-radius: 0 10px 10px 0; font-size: 14px; }
.warn .quiet { color: var(--ink-2); }

.top, .card { background: var(--bg-elev); border: 1px solid var(--line); border-radius: 14px;
  padding: 16px; box-shadow: var(--shadow); }
.top { display: grid; gap: 6px 16px; grid-template-columns: 1fr auto; align-items: center;
  margin-bottom: 16px; }
.title-row { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
.next-up { text-align: right; min-width: 0; }
.next-up b { display: block; font-size: 16px; overflow-wrap: anywhere; }
.top > .wide { grid-column: 1 / -1; }
.cards { display: flex; flex-direction: column; gap: 16px; }
.card { display: flex; flex-direction: column; gap: 12px; min-width: 0; }
.card-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.count { font: 12px ui-monospace, Menlo, monospace; color: var(--ink-3); }
.attention { border-color: var(--warn); }
.side { display: flex; flex-direction: column; gap: 16px; min-width: 0; }

/* The form, as numbered steps that fill in as each is done */
.step { display: grid; grid-template-columns: 28px minmax(0, 1fr); gap: 4px 12px; }
.step + .step { border-top: 1px solid var(--line); padding-top: 14px; }
.num { width: 26px; height: 26px; border-radius: 50%; display: grid; place-items: center;
  font-size: 13px; font-weight: 700; background: var(--bg-sunken); color: var(--ink-2); }
.step.done .num { background: var(--accent); color: var(--accent-fg); }
.step-body { display: flex; flex-direction: column; gap: 10px; min-width: 0; }
.step-title { font-weight: 600; }
.finder { display: flex; flex-wrap: wrap; gap: 8px; }
.finder input { flex: 1 1 10rem; }
.files { list-style: none; margin: 0; padding: 4px; border: 1px solid var(--line);
  border-radius: 12px; background: var(--bg-sunken); display: flex; flex-direction: column;
  gap: 4px; max-height: 300px; overflow-y: auto; }
.files > .quiet { padding: 8px; }
.file { display: grid; grid-template-columns: 52px minmax(0, 1fr) 16px; gap: 12px;
  align-items: center; width: 100%; text-align: left; padding: 6px 10px 6px 6px;
  border-radius: 9px; border: 1px solid transparent; background: transparent; font-weight: 400; }
.file:hover { background: var(--bg-elev); }
.file[aria-pressed=true] { background: var(--bg-elev); border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-soft); }
.file[aria-pressed=true]::after { content: "\2713"; color: var(--accent); font-weight: 700; }
.file img, .file .noshot { width: 52px; height: 52px; border-radius: 8px; object-fit: contain;
  background: var(--bg-elev); border: 1px solid var(--line); }
.file-name, .job-title { font-weight: 600; overflow-wrap: anywhere; }
.stats { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; }
.stat { background: var(--bg-sunken); border-radius: 10px; padding: 8px 10px; min-width: 0; }
.stat b { display: block; font-size: 17px; font-variant-numeric: tabular-nums;
  overflow-wrap: anywhere; }
.stat span { font-size: 12px; color: var(--ink-3); }

#file-facts, #preferences { display: flex; flex-direction: column; gap: 8px; }
.tools { display: flex; flex-direction: column; gap: 8px; }
.tool { display: grid; grid-template-columns: auto auto minmax(0, 1fr); gap: 10px;
  align-items: center; padding: 8px 10px; border: 1px solid var(--line); border-radius: 10px;
  font-size: 14px; }
.tool-file, .tool-pick { display: flex; align-items: center; gap: 8px; min-width: 0; }
.tool-pick select { flex: 1; min-width: 0; }
.mark { flex: none; width: 18px; text-align: center; font-weight: 700; }
.mark.is-ok { color: var(--ok); }
.mark.is-bad { color: var(--warn); }
.warn ul { margin: 4px 0; padding-left: 20px; }
.tool:not(:has(select)) { grid-template-columns: minmax(0, 1fr); }
.arrow { color: var(--ink-3); }
.swatch { width: 18px; height: 18px; border-radius: 50%; border: 1px solid var(--line-strong);
  flex: none; background: var(--bg-sunken); }
.check { display: flex; flex-direction: row; gap: 10px; align-items: flex-start; }
.check input { margin: 3px 0 0; width: 18px; height: 18px; accent-color: var(--accent);
  flex: none; }

.whenpick { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
/* One affordance, not two. The native indicator opens the same picker the button does, and two
   controls doing one thing in the same field reads as an accident. */
.whenpick input[type=datetime-local]::-webkit-calendar-picker-indicator { display: none; }
.whenpick button { display: inline-flex; align-items: center; gap: 6px; }
.whenpick button svg { width: 16px; height: 16px; fill: currentColor; }
.quick { display: flex; flex-wrap: wrap; gap: 6px; }
.quick button { padding: 3px 12px; border-radius: 999px; border-style: dashed; font-size: 13px;
  font-weight: 500; color: var(--ink-2); background: transparent; }
.finish { padding: 8px 10px; border-radius: 10px; background: var(--accent-tint);
  font-size: 14px; font-weight: 600; }

/* A switch that is still the checkbox itself, so a label, a keyboard and a test all reach it
   the way they reach any other. */
.toggles { display: flex; flex-wrap: wrap; gap: 10px 28px; }
.toggle { display: flex; align-items: center; gap: 10px; }
.toggle input { appearance: none; -webkit-appearance: none; margin: 0; flex: none;
  width: 40px; height: 24px; border-radius: 999px; background: var(--line-strong);
  position: relative; cursor: pointer; transition: background 0.15s; }
.toggle input::before { content: ""; position: absolute; top: 3px; left: 3px; width: 18px;
  height: 18px; border-radius: 50%; background: white; transition: transform 0.15s; }
.toggle input:checked { background: var(--accent); }
.toggle input:checked::before { transform: translateX(16px); }
.toggle input:focus-visible { outline: 3px solid var(--accent-soft); outline-offset: 1px; }

.promise { display: flex; gap: 12px; align-items: flex-start; padding: 12px 14px;
  border: 1px solid var(--warn); background: var(--warn-bg); border-radius: 12px; }
.promise input { width: 20px; height: 20px; margin: 1px 0 0; accent-color: var(--accent);
  flex: none; }
.promise label { display: flex; flex-direction: column; }
.promise label b { font-weight: 600; }
.promise:has(input:checked) { border-color: var(--ok); background: var(--ok-bg); }

.submit { display: flex; align-items: center; gap: 10px 14px; flex-wrap: wrap;
  border-top: 1px solid var(--line); padding-top: 14px; }
.submit #save { padding: 10px 22px; font-size: 16px; }
.submit-row { display: flex; align-items: center; gap: 10px 14px; flex-wrap: wrap; width: 100%; }
.needed { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap;
  gap: 4px 14px; font-size: 13px; color: var(--ink-3); }
.needed li::before { content: "\25CB"; margin-right: 5px; }
.needed li.have { color: var(--ok); }
.needed li.have::before { content: "\2713"; }
#form-problem:empty, #save-blocked:empty { display: none; }

/* The jobs, each a card with its time in a block of its own */
.jobs { display: flex; flex-direction: column; gap: 10px; }
.job { display: grid; grid-template-columns: minmax(76px, max-content) minmax(0, 1fr); gap: 12px;
  padding: 10px; border: 1px solid var(--line); border-radius: 12px; background: var(--bg); }
.when { border-radius: 10px; background: var(--accent-tint); color: var(--accent);
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  padding: 6px 10px; text-align: center; line-height: 1.2; }
.when span { font-size: 11px; font-weight: 600; text-transform: uppercase;
  letter-spacing: 0.02em; white-space: nowrap; }
.when b { font-size: 20px; font-variant-numeric: tabular-nums; white-space: nowrap; }
.job.held .when { background: var(--warn-bg); color: var(--warn); }
.job-body { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
.job-head { display: flex; align-items: center; gap: 8px; min-width: 0; }
.job-head img, .job-head .noshot { width: 32px; height: 32px; border-radius: 6px; flex: none;
  object-fit: contain; background: var(--bg-elev); border: 1px solid var(--line); }
.job-actions { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 4px; }
.job .warn, .job .stop { margin-top: 4px; }
/* A settled job is history: one line of what became of it, and no time block. */
.settled-list .job { grid-template-columns: minmax(0, 1fr); }
.settled-list .job-actions { margin-top: 2px; }

details.fold > summary { cursor: pointer; list-style: none; display: flex; align-items: center;
  gap: 10px; }
details.fold > summary::-webkit-details-marker { display: none; }
details.fold > summary .count { margin-left: auto; }
details.fold > summary::after { content: "\203A"; color: var(--ink-3); font-size: 20px;
  transition: transform 0.15s; }
details.fold[open] > summary::after { transform: rotate(90deg); }
details.fold[open] > summary { margin-bottom: 12px; }
.fold-foot { display: flex; justify-content: flex-end; margin-top: 10px; }
.fold-foot:empty { display: none; }

footer { display: flex; justify-content: space-between; align-items: center; gap: 12px;
  flex-wrap: wrap; margin-top: 16px; padding: 0 4px; font-size: 13px; color: var(--ink-3); }
#language-pick { display: flex; align-items: center; gap: 8px; }

@media (min-width: 860px) {
  .cards { display: grid; grid-template-columns: repeat(12, minmax(0, 1fr)); align-items: start; }
  .attention { grid-column: span 12; }
  .form { grid-column: span 7; }
  .side { grid-column: span 5; }
}
@media (max-width: 859px) {
  .top { grid-template-columns: 1fr; }
  .next-up { text-align: left; }
  .stats { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .tool { grid-template-columns: minmax(0, 1fr); }
  .tool .arrow { display: none; }
  /* The time goes across the top of the card, so the rest keeps the width it needs. */
  .job { grid-template-columns: minmax(0, 1fr); }
  .when { flex-direction: row; justify-content: flex-start; gap: 10px; padding: 6px 12px; }
  /* The button stays in reach on a phone, however far down the form somebody is. */
  .submit { position: sticky; bottom: 0; background: var(--bg-elev); margin: 0 -16px -16px;
    padding: 12px 16px; border-radius: 0 0 14px 14px;
    box-shadow: 0 -6px 16px oklch(30% 0.02 60 / 0.08); }
  .submit #save { width: 100%; }
}
</style>
</head>
<body>
<header class="top">
  <div class="title-row">
    <h1>Print Scheduler</h1>
    <span class="chip">__VERSION__</span>
    <span class="pill is-idle" id="printer-pill" data-i18n="page.pill-asking">Asking</span>
  </div>
  <div class="next-up" id="next-up" hidden></div>
  <p class="quiet wide tagline" data-i18n="page.tagline">Start a print at a time you choose.</p>
  <p class="quiet wide" id="printer-line"
    data-i18n="page.asking-the-printer">Asking the printer...</p>
  <div class="wide" id="clock-warning"></div>
  <div class="wide" id="settings-warning"></div>
</header>

<main class="cards">

<section class="card attention" id="attention" hidden>
  <div class="card-head">
    <h2 data-i18n="page.waiting-for-you">Waiting for you</h2>
    <span class="pill is-warn" id="attention-count"></span>
  </div>
  <div id="held-notice"></div>
  <div id="waiting" class="jobs"></div>
</section>

<section class="card form">
<div class="card-head">
  <h2 id="form-heading" data-i18n="page.schedule-a-print">Schedule a print</h2>
  <button class="small" id="stop-editing" hidden data-i18n="page.stop-editing">Stop editing</button>
</div>

<div class="step" id="step-file">
  <span class="num">1</span>
  <div class="step-body">
    <label class="step-title" for="file-search"
      data-i18n="page.file-on-the-printer">File already on the printer</label>
    <div class="finder">
      <input type="search" id="file-search" placeholder="Search by name" autocomplete="off"
        data-i18n-placeholder="page.search-by-name">
      <select id="file-sort" aria-label="Sort the files" data-i18n-aria-label="page.sort-the-files">
        <option value="newest" data-i18n="page.sort-newest">Newest first</option>
        <option value="oldest" data-i18n="page.sort-oldest">Oldest first</option>
        <option value="printed" data-i18n="page.sort-printed">Last printed</option>
        <option value="name" data-i18n="page.sort-name">Name A to Z</option>
        <option value="name-back" data-i18n="page.sort-name-back">Name Z to A</option>
      </select>
    </div>
    <div id="file-list" class="files"><p class="quiet" data-i18n="page.loading">Loading...</p></div>
    <p class="quiet" id="file-count"></p>
    <div id="file-stats" class="stats" hidden></div>
  </div>
</div>

<div class="step" id="step-tools" hidden>
  <span class="num">2</span>
  <div class="step-body">
    <span class="step-title" data-i18n="page.toolheads">Toolheads</span>
    <div id="file-facts"></div>
  </div>
</div>

<div class="step" id="step-when">
  <span class="num" data-step-number>2</span>
  <div class="step-body">
    <label class="step-title" for="start-at" data-i18n="page.start-it-at">When</label>
    <div class="whenpick">
      <input type="datetime-local" id="start-at">
      <button type="button" id="pick-time"><span data-i18n="page.pick-a-time">Pick a time</span><svg
        viewBox="0 0 24 24" aria-hidden="true"
        ><path d="M7 2v2H5a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6a2 2 0 0
        0-2-2h-2V2h-2v2H9V2H7zm12 7v10H5V9h14z"/></svg></button>
    </div>
    <div class="quick" id="quick-picks"></div>
    <p class="quiet" id="start-help"></p>
    <p class="finish" id="finish-preview" hidden></p>
    <div id="overlap-preview"></div>
  </div>
</div>

<div class="step done" id="step-options" hidden>
  <span class="num" data-step-number>3</span>
  <div class="step-body">
    <span class="step-title" data-i18n="page.on-the-printer">On the printer</span>
    <div id="preferences"></div>
  </div>
</div>

<div class="step" id="step-bed">
  <span class="num" data-step-number>3</span>
  <div class="step-body">
    <div id="form-bed-warning"></div>
    <div class="promise">
      <input type="checkbox" id="bed-clear">
      <label for="bed-clear"><b data-i18n="page.bed-will-be-clear">The bed will be clear</b><span
        class="quiet" data-i18n="page.bed-is-your-word">The printer cannot see it, so this is
        your word, not a check.</span></label>
    </div>
  </div>
</div>

<div class="submit">
  <div class="submit-row">
    <button class="primary" id="save" aria-describedby="save-blocked" disabled
      data-i18n="page.schedule-it">Schedule it</button>
    <ul class="needed" id="save-checklist" aria-hidden="true"></ul>
  </div>
  <p class="quiet sr-only" id="save-blocked"></p>
  <div id="form-problem"></div>
</div>
</section>

<div class="side">
<section class="card">
  <div class="card-head">
    <h2 data-i18n="page.scheduled">Scheduled</h2>
    <span class="count" id="pending-count"></span>
  </div>
  <div id="pending" class="jobs"><p class="quiet" data-i18n="page.loading">Loading...</p></div>
</section>

<section class="card">
  <details class="fold" id="settled-fold">
    <summary><h2 data-i18n="page.already-settled">Already settled</h2><span class="count"
      id="settled-count"></span></summary>
    <div id="settled" class="jobs settled-list"><p class="quiet"
      data-i18n="page.loading">Loading...</p></div>
    <div class="fold-foot" id="clear-settled"></div>
  </details>
</section>
</div>
</main>

<footer>
  <span>print-scheduler __VERSION__</span>
  <div id="language-pick"></div>
</footer>

<script>
// ---- what the page says ------------------------------------------------------------------------
// Every catalogue rides inside the page rather than being fetched. Two of them are a few
// kilobytes, it costs no round trip, and it is what lets one reader choose a language without
// changing what the printer serves everybody else.
var CATALOGUES = __CATALOGUES__;
var PRINTER_LANGUAGE = "__LANGUAGE__";
var ENGLISH = "en";
// Per browser, per printer, and never sent anywhere: the server does not know a reader chose.
var LANGUAGE_MEMORY = "print-scheduler.language";

function rememberedLanguage() {
  try { return window.localStorage.getItem(LANGUAGE_MEMORY) || ""; }
  catch (blocked) { return ""; }
}

// Storage can be off, full, or refused in a private window. None of that is worth an error on a
// page whose job is to start prints; the reader simply follows the printer again.
function rememberLanguage(tag) {
  try {
    if (tag) { window.localStorage.setItem(LANGUAGE_MEMORY, tag); }
    else { window.localStorage.removeItem(LANGUAGE_MEMORY); }
  } catch (blocked) { return; }
}

function languageNow() {
  var remembered = rememberedLanguage();
  if (remembered && CATALOGUES[remembered]) { return remembered; }
  return CATALOGUES[PRINTER_LANGUAGE] ? PRINTER_LANGUAGE : ENGLISH;
}

var language = languageNow();

// The same rules as messages.py, for the same reason: a missing key, a missing catalogue or a
// mistyped placeholder falls back rather than throwing. A typo in a translation must not be able
// to stop a print from being scheduled.
function t(key, values) {
  var supplied = values || {};
  var filled = {};
  for (var name in supplied) {
    if (Object.prototype.hasOwnProperty.call(supplied, name)) {
      filled[name] = renderedValue(supplied[name]);
    }
  }
  var template = templateFor(key, filled);
  if (template === null) { return String(key); }
  return template.replace(/\{(\w+)\}/g, function (whole, name) {
    return Object.prototype.hasOwnProperty.call(filled, name) ? String(filled[name]) : whole;
  });
}

// A value may be a message of its own, which is how "2 minutes" reaches the middle of a sentence
// with its number and its unit still together.
function renderedValue(value) {
  if (value && typeof value === "object" && typeof value.message === "string") {
    return t(value.message, value.values);
  }
  if (Array.isArray(value)) { return joinedWith("list.separator", value); }
  return value;
}

function joinedWith(separatorKey, items) {
  return items.map(renderedValue).join(t(separatorKey));
}

function templateFor(key, values) {
  var tags = [language, ENGLISH];
  for (var index = 0; index < tags.length; index += 1) {
    var chosen = oneOrOther((CATALOGUES[tags[index]] || {})[key], values);
    if (chosen !== null) { return chosen; }
  }
  return null;
}

function oneOrOther(entry, values) {
  if (typeof entry === "string") { return entry; }
  if (!entry || typeof entry !== "object") { return null; }
  var wanted = values.count === 1 ? "one" : "other";
  var chosen = entry[wanted] !== undefined ? entry[wanted] : entry.other;
  return typeof chosen === "string" ? chosen : null;
}

// The static half of the page is written in English in the markup and translated here. A reader
// on another language may see English for one paint, which is the accepted cost of keeping the
// page itself language neutral so that each reader can choose their own.
function applyStaticText() {
  document.documentElement.lang = language;
  eachNodeWith("data-i18n", function (node, key) { node.textContent = t(key); });
  eachNodeWith("data-i18n-placeholder", function (node, key) { node.placeholder = t(key); });
  eachNodeWith("data-i18n-aria-label", function (node, key) {
    node.setAttribute("aria-label", t(key));
  });
}

function eachNodeWith(attribute, apply) {
  var nodes = document.querySelectorAll("[" + attribute + "]");
  for (var index = 0; index < nodes.length; index += 1) {
    apply(nodes[index], nodes[index].getAttribute(attribute));
  }
}

// Relative, always. This page is published under a prefix it is never told about, so an absolute
// path here would point at the printer dashboard rather than at this plugin.
var CLOCK_SKEW_TOLERANCE_SECONDS = 120;
var REFRESH_MILLISECONDS = 10000;
var FILES_REFRESH_MILLISECONDS = 15000;

// `chosenMap` is null while the scheduler chooses, and slot to toolhead once the person has
// changed any one of them. `acknowledged` holds the slots the person has agreed may print from
// a different material, and is never carried into another job: agreeing once is for this one.
var state = { jobs: [], printer: null, summary: null, editing: null, setup: null,
              files: [], chosen: "", armedToClear: false, dismissing: false,
              chosenMap: null, acknowledged: {} };
// A long list is slow to build and pointless to read. Past this, search is the way in.
var MOST_FILES_TO_DRAW = 40;

function element(tag, className, text) {
  var made = document.createElement(tag);
  if (className) { made.className = className; }
  if (text !== undefined && text !== null) { made.textContent = String(text); }
  return made;
}

function replaceChildren(target, children) {
  target.textContent = "";
  children.forEach(function (child) { target.appendChild(child); });
}

function api(path, options) {
  return fetch(path, options).then(function (response) {
    return response.text().then(function (text) {
      var payload = {};
      try { payload = text ? JSON.parse(text) : {}; } catch (ignored) { payload = {}; }
      if (response.ok) { return payload; }
      if (response.status === 401 || response.status === 403) {
        throw new Error(t("page.sign-in-again"));
      }
      // The service sends the key and the values beside the English, so a refusal reads in the
      // reader's language rather than in the one the printer happens to be set to.
      if (payload.error_key) { throw new Error(t(payload.error_key, payload.error_values)); }
      throw new Error(payload.error || t("page.request-failed", { status: response.status }));
    });
  });
}

function postJson(path, body) {
  return api(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body)
  });
}

// Dates and times in the language the page is read in. Where the browser already speaks that
// language, its own variety wins, so a reader in Britain keeps a 24 hour clock on an English page;
// where it does not, the page's language decides, so a Portuguese page never says "Sun".
function dateLocale() {
  var browser = (navigator.language || "").toLowerCase();
  var primary = language.split("-")[0].toLowerCase();
  return browser.split("-")[0] === primary ? undefined : language;
}

function whenLocal(epochSeconds) {
  if (!epochSeconds) { return t("page.an-unknown-time"); }
  return new Date(epochSeconds * 1000).toLocaleString(dateLocale());
}

function howLong(seconds) {
  if (!seconds) { return null; }
  // A 26 second file exists on this printer, and "about 0m" helps nobody.
  if (seconds < 60) { return t("page.seconds-short", { count: Math.round(seconds) }); }
  var hours = Math.floor(seconds / 3600);
  var minutes = Math.round((seconds % 3600) / 60);
  return hours ? t("page.hours-and-minutes-short", { hours: hours, minutes: minutes })
               : t("page.minutes-short", { count: minutes });
}

function setupVaries(setup) {
  if (!setup) { return false; }
  var shortest = howLong(setup.shortest);
  var longest = howLong(setup.longest);
  return Boolean(shortest && longest && shortest !== longest);
}

function describeSetup(setup) {
  if (!setup) { return null; }
  if (setupVaries(setup)) {
    return t("page.setup-range",
             { shortest: howLong(setup.shortest), longest: howLong(setup.longest) });
  }
  return howLong(setup.typical);
}

function sameDay(first, second) {
  return new Date(first * 1000).toDateString() === new Date(second * 1000).toDateString();
}

// A finish said as briefly as it can be: the clock time alone on the day the job starts, the day
// as well when it runs past midnight. Seconds were never information here, only noise.
function finishMoment(epochSeconds, startAt) {
  if (sameDay(epochSeconds, startAt)) { return clockTime(epochSeconds); }
  return dayWord(epochSeconds) + " " + clockTime(epochSeconds);
}

// A single clock time is a claim this printer cannot support: its setup time comes in two
// clusters nine minutes apart, so the middle of them is a moment almost no print finishes at.
// When the ends of the range read differently, both are shown.
function describeFinish(job, setup) {
  var from = job.projected_finish_from;
  var to = job.projected_finish_to;
  var fromText = from ? finishMoment(from, job.start_at) : "";
  var toText = to ? finishMoment(to, job.start_at) : "";
  // A range is said only when its two ends read differently. Finish times are said to the minute,
  // so a setup that varies by seconds would otherwise read "between 18:16 and 18:16".
  if (setupVaries(setup) && fromText && toText && fromText !== toText) {
    return t("page.finish-between", { from: fromText, to: toText });
  }
  // Two whole sentences rather than one with a clause bolted on: where the clause goes is a
  // decision each language makes for itself.
  var when = { when: finishMoment(job.projected_finish, job.start_at) };
  return setup ? t("page.finish-around", when) : t("page.finish-around-without-setup", when);
}

function showProblem(target, message) {
  replaceChildren(target, message ? [element("p", "stop", message)] : []);
}

// ---- the printer line -------------------------------------------------------------------------

function describePrinter(printer) {
  if (!printer.reachable) {
    return t("page.printer-not-answering", { message: printer.klipper_message });
  }
  if (printer.print_state === "printing") {
    return t("page.printing-now", { filename: printer.printing_filename });
  }
  if (printer.print_state === "complete") { return t("page.finished-not-dismissed"); }
  if (printer.print_state === "cancelled") { return t("page.cancelled-not-dismissed"); }
  if (printer.klipper_state !== "ready") {
    // Klipper's own word for its state, left as Klipper says it: a machine's vocabulary is
    // what somebody searches for when they go looking for what it means.
    return t("page.klipper-reports", { state: printer.klipper_state });
  }
  return t("page.idle-and-ready");
}

// The pill at the top is the same reading in two words and a colour, for the reader who only
// glances. The sentence under it stays, because it is the one that says why.
function printerPill(printer) {
  if (!printer.reachable) { return ["bad", t("page.pill-not-answering")]; }
  if (printer.print_state === "printing") { return ["ok", t("page.pill-printing")]; }
  if (printer.print_state === "paused") { return ["warn", t("page.pill-paused")]; }
  if (showsAFinishedPrint(printer)) { return ["warn", t("page.pill-bed-to-clear")]; }
  if (printer.klipper_state !== "ready") { return ["warn", t("page.pill-not-ready")]; }
  return ["ok", t("page.pill-ready")];
}

function renderPrinter() {
  var printer = state.printer;
  if (!printer) { return; }
  var pill = printerPill(printer);
  var pillNode = document.getElementById("printer-pill");
  pillNode.className = "pill is-" + pill[0];
  pillNode.textContent = pill[1];
  pillNode.removeAttribute("data-i18n");
  var tolerance = Math.round(printer.tolerance_minutes);
  document.getElementById("printer-line").textContent = t("page.printer-line", {
    printer: describePrinter(printer),
    tolerance: { message: "duration.minutes", values: { count: tolerance } }
  });

  renderIgnoredSettings(printer.settings_ignored || []);
  renderFormBedWarning(printer);

  var skew = Math.abs(printer.printer_time - (Date.now() / 1000));
  var warning = document.getElementById("clock-warning");
  if (skew > CLOCK_SKEW_TOLERANCE_SECONDS) {
    replaceChildren(warning, [element("p", "warn", t("page.clocks-differ", {
      apart: { message: "duration.minutes", values: { count: Math.round(skew / 60) } }
    }))]);
  } else {
    replaceChildren(warning, []);
  }
}

function showsAFinishedPrint(printer) {
  return Boolean(printer && printer.reachable && printer.klipper_state === "ready" &&
    (printer.print_state === "complete" || printer.print_state === "cancelled"));
}

// Beside the promise about the bed, because that is the moment the question matters: a job
// scheduled while the printer shows a finished print will wait for you when it is due, and the
// way to stop that is right here. The button is shown from the page's copy of the state, which
// can be seconds old, so it is only an offer: whether the printer may actually be cleared is
// asked of the printer again when it is pressed, because the command behind it stops a print
// that is running. An error is deliberately not offered: a print that failed deserves somebody
// walking over to the printer.
function renderFormBedWarning(printer) {
  if (state.dismissing) { return; }
  var target = document.getElementById("form-bed-warning");
  if (!showsAFinishedPrint(printer)) { replaceChildren(target, []); return; }
  var warning = element("div", "warn");
  warning.appendChild(element("p", null, t("page.form-bed-warning")));
  warning.appendChild(actionButton(t("page.i-cleared-the-bed"), dismissTheFinishedPrint));
  replaceChildren(target, [warning]);
}

// The label is the promise. Pressing it is saying the bed is clear, and there is no second
// click because there is nothing further to confirm: this is the person's word, and they have
// just given it.
function dismissTheFinishedPrint() {
  state.dismissing = true;
  var button = document.querySelector("#form-bed-warning button");
  if (button) { button.disabled = true; }
  postJson("./printer/dismiss", {}).then(function () {
    state.dismissing = false;
    return Promise.all([loadPrinter(), loadJobs()]);
  }).catch(function (problem) {
    state.dismissing = false;
    // Left on screen until the next poll redraws it, by which time the printer's newer state
    // says for itself what changed.
    replaceChildren(document.getElementById("form-bed-warning"),
                    [element("p", "stop", problem.message)]);
  });
}

// A setting the plugin cannot use falls back to its default, and says so here as well as in
// the log. The person who typed it is looking at the app, not at a file on the printer, and a
// printer quietly behaving differently from the number on screen is the failure to avoid.
function renderIgnoredSettings(sentences) {
  var target = document.getElementById("settings-warning");
  if (!sentences.length) { replaceChildren(target, []); return; }
  replaceChildren(target, sentences.map(function (sentence) {
    return element("p", "warn", sentence);
  }));
}

// ---- the file you picked ----------------------------------------------------------------------

// A file numbers its filaments by slicer slot; the printer numbers its hardware by
// toolhead. They are not the same, and the first scheduled print on real hardware went
// into ASA because slot 0 was assumed to mean toolhead 0.
function assignmentFor(plan, slot) {
  if (!plan || !plan.assignments) { return null; }
  for (var index = 0; index < plan.assignments.length; index += 1) {
    if (plan.assignments[index].slot === slot) { return plan.assignments[index]; }
  }
  return null;
}

// Four whole sentences rather than one built by appending, because where the weight and the
// toolhead go in a line is a decision each language makes.
//
// A toolhead is named only when one was chosen. Saying "no toolhead" where the printer does not
// report what is loaded reads as a machine with no toolhead, which is not the situation: there
// is simply nothing to choose between. Where a choice failed, the refusal says so below in its
// own words, and repeating it on every row adds nothing.
function describeSlot(tool, plan) {
  var assignment = assignmentFor(plan, tool.slot);
  var values = {
    slot: tool.slot,
    material: tool.filament_type || t("page.filament"),
    grams: tool.used_grams ? tool.used_grams.toFixed(1) : "",
    toolhead: assignment ? assignment.toolhead : ""
  };
  if (assignment && tool.used_grams) { return t("page.slot-with-grams-on-toolhead", values); }
  if (assignment) { return t("page.slot-on-toolhead", values); }
  if (tool.used_grams) { return t("page.slot-with-grams", values); }
  return t("page.slot", values);
}

function mismatchedColours(plan) {
  if (!plan || !plan.assignments) { return []; }
  // Both values, because the difference is often a typo's worth and a bare "they differ"
  // reads as a wrong spool when it is nothing of the kind.
  return plan.assignments.filter(function (one) { return one.colours_differ; })
    .map(function (one) {
      return t("page.colour-mismatch-slot", {
        slot: one.slot, toolhead: one.toolhead,
        wanted: one.wanted_colour, loaded: one.loaded_colour
      });
    });
}

function renderFileFacts() {
  var target = document.getElementById("file-facts");
  var summary = state.summary;
  renderFileStats(summary);
  // The step is there only while there is a file whose filaments it can describe.
  document.getElementById("step-tools").hidden = !summary;
  if (!summary) { replaceChildren(target, []); numberTheSteps(); return; }

  var choosing = aMapApplies(summary);
  var parts = [];
  if (summary.tools.length) {
    var tools = element("div", choosing ? "tools choosing" : "tools");
    summary.tools.forEach(function (tool) { tools.appendChild(slotRow(tool, summary, choosing)); });
    parts.push(tools);
  } else {
    parts.push(element("p", "quiet", t("page.no-material-stated")));
  }
  if (choosing) { parts = parts.concat(aboutTheChosenMap()); }
  var short = filamentWarning(shortOfFilament(summary));
  if (short) { parts.push(short); }
  var otherNozzle = nozzleWarning(summary);
  if (otherNozzle) { parts.push(otherNozzle); }

  if (summary.plan && !summary.plan.applicable && summary.tools.length > 1) {
    parts.push(element("p", "quiet", t("page.no-toolhead-tracking")));
  }

  // The scheduler's own reasons only while the scheduler is choosing. Once the person has
  // chosen, its map is not the one that will run, and its complaints about it are beside the
  // point.
  if (!state.chosenMap && planProblem(summary.plan)) {
    parts.push(element("p", "stop", planProblem(summary.plan)));
    if (choosing) { parts.push(element("p", "quiet", t("page.choose-them-yourself"))); }
  } else if (!state.chosenMap && mismatchedColours(summary.plan).length) {
    parts.push(element("p", "warn", t("page.colour-mismatch", {
      slots: joinedWith("list.separator-clauses", mismatchedColours(summary.plan))
    })));
  }
  replaceChildren(target, parts);
  numberTheSteps();
}

// One slot to a row: what the file wants, and beside it the toolhead it will come from. With a
// picker beside it the slot's own line names no toolhead: the picker already does.
function slotRow(tool, summary, choosing) {
  var row = element("div", "tool");
  var wanted = element("span", "tool-file");
  wanted.appendChild(swatchOf(tool.colour));
  wanted.appendChild(element("span", null, describeSlot(tool, choosing ? null : summary.plan)));
  row.appendChild(wanted);
  if (!choosing) { return row; }
  row.appendChild(element("span", "arrow", "→"));
  var pick = element("span", "tool-pick");
  var loaded = loadedToolhead(toolheadFor(tool.slot));
  pick.appendChild(swatchOf(loaded && loaded.present ? loaded.colour : ""));
  pick.appendChild(toolheadPicker(tool));
  var mark = nozzleMark(tool);
  if (mark) { pick.appendChild(mark); }
  row.appendChild(pick);
  return row;
}

// The printer reports a toolhead's colour as bare hex, F4A925, while a slicer writes #F4A925, and
// CSS ignores the first form without a word. So both are read the same way here.
var BARE_HEX_COLOUR = /^(?:[0-9a-f]{6}|[0-9a-f]{8})$/i;

function cssColour(colour) {
  var text = String(colour || "").trim();
  return BARE_HEX_COLOUR.test(text) ? "#" + text : text;
}

function swatchOf(colour) {
  var swatch = element("span", "swatch");
  if (colour) { swatch.style.background = cssColour(colour); }
  return swatch;
}

// What the file says about itself, as tiles. The setup tile is the printer's own measurement for
// the levelling choice on the form, because that choice is most of the difference.
function renderFileStats(summary) {
  var target = document.getElementById("file-stats");
  var tiles = [];
  if (summary) {
    tiles.push([howLong(summary.estimated_seconds), t("page.stat-printing")]);
    tiles.push([describeSetup(setupForTheForm()), t("page.stat-setup")]);
    if (summary.bed_temperature) {
      tiles.push([t("page.degrees", { degrees: summary.bed_temperature }), t("page.stat-bed")]);
    }
    if (summary.chamber_temperature) {
      tiles.push([t("page.degrees", { degrees: summary.chamber_temperature }),
                  t("page.stat-chamber")]);
    }
    if (summary.layer_count) { tiles.push([String(summary.layer_count), t("page.stat-layers")]); }
    if (summary.nozzle_diameter) {
      tiles.push([t("page.nozzle", { diameter: millimetres(summary.nozzle_diameter) }),
                  someSlotNeedsHighFlow(summary) ? t("page.stat-nozzle-high-flow")
                                                 : t("page.stat-nozzle")]);
    }
  }
  var shown = tiles.filter(function (tile) { return Boolean(tile[0]); });
  target.hidden = !shown.length;
  replaceChildren(target, shown.map(function (tile) {
    var stat = element("div", "stat");
    stat.appendChild(element("b", null, tile[0]));
    stat.appendChild(element("span", null, tile[1]));
    return stat;
  }));
}

// ---- the nozzle -------------------------------------------------------------------------------
//
// The printer refuses a file sliced for another nozzle, and only at the start. The rule is the
// service's (nozzles.py), and it is here too for the reason the filament's is: only the page knows
// which toolhead each slot is on while somebody is still choosing. A waiting job's row gets the
// service's own answer.

function millimetres(diameter) { return diameter.toLocaleString(dateLocale()); }

function someSlotNeedsHighFlow(summary) {
  return summary.tools.some(function (tool) { return tool.high_flow; });
}

function describeNozzle(diameter, highFlow) {
  var values = { diameter: millimetres(diameter) };
  return highFlow ? t("page.nozzle-high-flow", values) : t("page.nozzle", values);
}

function nozzleOn(toolhead) {
  return ((state.summary && state.summary.nozzles) || []).filter(function (one) {
    return one.toolhead === toolhead;
  })[0] || null;
}

function nozzleSuits(tool, nozzle) {
  var wanted = state.summary.nozzle_diameter;
  return !(wanted && Math.abs(wanted - nozzle.diameter) > 0.001) &&
    (nozzle.high_flow || !tool.high_flow);
}

// One entry per toolhead, shaped like the service's, in the toolheads' own order.
function nozzlesThatDiffer(summary) {
  return (summary.nozzles || []).map(function (nozzle) {
    var tools = summary.tools.filter(function (tool) {
      return toolheadFor(tool.slot) === nozzle.toolhead && !nozzleSuits(tool, nozzle);
    });
    return tools.length ? {
      toolhead: nozzle.toolhead, diameter: nozzle.diameter, high_flow: nozzle.high_flow,
      slots_needing_high_flow: tools.filter(function (tool) {
        return tool.high_flow && !nozzle.high_flow;
      }).map(function (tool) { return tool.slot; })
    } : null;
  }).filter(Boolean);
}

// What is fitted, said so that what is missing is in it: "0.6 mm" alone reads as a match.
function describeFitted(one) {
  return one.slots_needing_high_flow.length
    ? t("page.nozzle-not-high-flow", { diameter: millimetres(one.diameter) })
    : describeNozzle(one.diameter, one.high_flow);
}

function oneNozzleDiffers(summary, one, everySlot) {
  var values = { toolhead: one.toolhead, fitted: describeFitted(one) };
  if (!summary.nozzle_diameter) { return t("page.one-nozzle-not-high-flow", values); }
  values.wanted = describeNozzle(summary.nozzle_diameter,
                                 everySlot || one.slots_needing_high_flow.length > 0);
  return t("page.one-nozzle-differs", values);
}

function nozzleWarning(summary) {
  var differing = aMapApplies(summary) ? nozzlesThatDiffer(summary) : [];
  if (!differing.length) { return null; }
  var everySlot = summary.tools.every(function (tool) { return tool.high_flow; });
  var warning = element("div", "warn");
  if (differing.length === 1) {
    warning.appendChild(element("p", null, oneNozzleDiffers(summary, differing[0], everySlot)));
    return warning;
  }
  // A file can say that it needs high flow without saying a size. The size is then not named,
  // because the only one at hand is the fitted nozzle's, and that is not what the file wants.
  warning.appendChild(element("p", null, summary.nozzle_diameter
    ? t("page.nozzles-differ", { wanted: describeNozzle(summary.nozzle_diameter, everySlot) })
    : t("page.nozzles-not-high-flow")));
  var list = element("ul");
  differing.forEach(function (one) {
    var values = { toolhead: one.toolhead, fitted: describeFitted(one),
                   slots: joinedWith("list.separator", one.slots_needing_high_flow) };
    // Where only some slots need high flow, the line says which one this toolhead is failing.
    list.appendChild(element("li", null, one.slots_needing_high_flow.length && !everySlot
      ? t("page.nozzle-on-toolhead-for-slots", values) : t("page.nozzle-on-toolhead", values)));
  });
  warning.appendChild(list);
  warning.appendChild(element("p", null, t("page.nozzles-differ-note")));
  return warning;
}

// Beside each toolhead, so it is clear which one to change while choosing. Nothing on a printer
// that does not say what is fitted.
function nozzleMark(tool) {
  var nozzle = nozzleOn(toolheadFor(tool.slot));
  if (!nozzle || !(state.summary.nozzle_diameter || tool.high_flow)) { return null; }
  var suits = nozzleSuits(tool, nozzle);
  var mark = element("span", suits ? "mark is-ok" : "mark is-bad", suits ? "\u2713" : "!");
  mark.setAttribute("role", "img");
  mark.setAttribute("aria-label", suits ? t("page.nozzle-matches")
                                        : t("page.nozzle-does-not-match"));
  return mark;
}

function jobNozzle(job) {
  if (!job.nozzle_diameter) { return ""; }
  var values = { diameter: millimetres(job.nozzle_diameter) };
  return (job.high_flow_slots || []).length ? t("page.job-nozzle-high-flow", values)
                                            : t("page.job-nozzle", values);
}

// For a waiting job, and for a map offered to a held one: both carry the service's own answer.
function jobNozzleWarning(job) {
  var differing = job.nozzle_mismatches || [];
  if (!differing.length) { return ""; }
  if (differing.length === 1) {
    return t("page.job-one-nozzle-differs",
             { toolhead: differing[0].toolhead, fitted: describeFitted(differing[0]) });
  }
  return t("page.job-nozzles-differ", { toolheads: inPlainList(differing.map(function (one) {
    return "T" + one.toolhead;
  })) });
}

// ---- choosing the toolheads yourself ----------------------------------------------------------
//
// One map at a time, never a mixture. Changing any slot makes the whole map the person's,
// starting from what the scheduler had chosen, because a scheduler left to fill in the rest
// would quietly rearrange the other slots around the one somebody moved.

function aMapApplies(summary) {
  return Boolean(summary && summary.plan && summary.plan.applicable && summary.tools.length &&
    summary.loaded && summary.loaded.length);
}

function toolheadFor(slot) {
  if (state.chosenMap) {
    return Object.prototype.hasOwnProperty.call(state.chosenMap, slot)
      ? state.chosenMap[slot] : null;
  }
  var assignment = assignmentFor(state.summary && state.summary.plan, slot);
  return assignment ? assignment.toolhead : null;
}

function loadedToolhead(index) {
  var loaded = (state.summary && state.summary.loaded) || [];
  for (var position = 0; position < loaded.length; position += 1) {
    if (loaded[position].index === index) { return loaded[position]; }
  }
  return null;
}

function describeToolhead(one) {
  if (!one.present) { return t("page.toolhead-option-empty", { index: one.index }); }
  var values = { index: one.index, material: one.filament_type || t("page.filament"),
                 colour: one.colour };
  var nozzle = nozzleOn(one.index);
  if (!nozzle) {
    return one.colour ? t("page.toolhead-option", values)
                      : t("page.toolhead-option-without-colour", values);
  }
  // The colour goes last, because a narrow screen cuts the end off and the swatch says it too.
  var fitted = { toolhead: t("page.toolhead-option-without-colour", values), colour: one.colour,
                 nozzle: describeNozzle(nozzle.diameter, nozzle.high_flow) };
  return one.colour ? t("page.toolhead-with-nozzle-and-colour", fitted)
                    : t("page.toolhead-with-nozzle", fitted);
}

function toolheadPicker(tool) {
  var select = document.createElement("select");
  select.setAttribute("aria-label", t("page.toolhead-for-slot", { slot: tool.slot }));
  var current = toolheadFor(tool.slot);
  if (current === null) { select.appendChild(anOption("", t("page.choose-a-toolhead"))); }
  state.summary.loaded.forEach(function (one) {
    var option = anOption(String(one.index), describeToolhead(one));
    // Shown, so the list reads as the printer does, and not choosable: nothing would come out.
    option.disabled = !one.present;
    select.appendChild(option);
  });
  select.value = current === null ? "" : String(current);
  select.addEventListener("change", function () { chooseToolhead(tool.slot, select.value); });
  return select;
}

function chooseToolhead(slot, value) {
  if (!state.chosenMap) { state.chosenMap = theSchedulersMap(); }
  if (value === "") { delete state.chosenMap[slot]; }
  else { state.chosenMap[slot] = Number(value); }
  // Agreement was given for the toolhead that was on screen, not for whichever replaced it.
  delete state.acknowledged[slot];
  renderFileFacts();
  refreshSaveButton();
}

function theSchedulersMap() {
  var map = {};
  var plan = state.summary && state.summary.plan;
  ((plan && plan.assignments) || []).forEach(function (one) { map[one.slot] = one.toolhead; });
  return map;
}

function backToAutomatic() {
  state.chosenMap = null;
  state.acknowledged = {};
  renderFileFacts();
  refreshSaveButton();
}

function sameMaterial(wanted, loaded) {
  return Boolean(wanted) && wanted.trim().toUpperCase() === (loaded || "").trim().toUpperCase();
}

// Only a person's map can put a slot on another material; the scheduler never does.
function slotsOnADifferentMaterial() {
  if (!state.chosenMap || !state.summary) { return []; }
  return state.summary.tools.filter(function (tool) {
    var one = loadedToolhead(toolheadFor(tool.slot));
    return Boolean(one && tool.filament_type) &&
      !sameMaterial(tool.filament_type, one.filament_type);
  });
}

function slotsWithoutAToolhead() {
  if (!state.chosenMap || !state.summary) { return []; }
  return state.summary.tools.filter(function (tool) { return toolheadFor(tool.slot) === null; });
}

function slotsSharingAToolhead() {
  var byToolhead = {};
  state.summary.tools.forEach(function (tool) {
    var toolhead = toolheadFor(tool.slot);
    if (toolhead === null) { return; }
    (byToolhead[toolhead] = byToolhead[toolhead] || []).push(tool.slot);
  });
  return Object.keys(byToolhead).filter(function (toolhead) {
    return byToolhead[toolhead].length > 1;
  }).map(function (toolhead) {
    return t("page.slots-share-a-toolhead", {
      slots: joinedWith("list.separator", byToolhead[toolhead]), toolhead: toolhead
    });
  });
}

function aboutTheChosenMap() {
  var parts = [];
  if (state.chosenMap) {
    var chosen = element("div", "warn");
    chosen.appendChild(element("p", null, t("page.you-chose-the-toolheads")));
    chosen.appendChild(actionButton(t("page.back-to-automatic"), backToAutomatic));
    parts.push(chosen);
  } else {
    parts.push(element("p", "quiet", t("page.picked-by-the-scheduler")));
  }
  slotsSharingAToolhead().forEach(function (sentence) {
    parts.push(element("p", "warn", sentence));
  });
  slotsOnADifferentMaterial().forEach(function (tool) { parts.push(materialAgreement(tool)); });
  return parts;
}

// Per slot, naming both materials, because agreeing to print PLA from the ASA toolhead is not
// agreeing to anything else, and a single box for the whole map would read as that.
function materialAgreement(tool) {
  var toolhead = toolheadFor(tool.slot);
  var id = "different-material-" + tool.slot;
  var agreement = checkbox(id, t("page.different-material", {
    slot: tool.slot, wanted: tool.filament_type, toolhead: toolhead,
    loaded: loadedToolhead(toolhead).filament_type || t("page.filament")
  }), Boolean(state.acknowledged[tool.slot]));
  agreement.className = "check warn";
  agreement.querySelector("input").addEventListener("change", function (event) {
    if (event.target.checked) { state.acknowledged[tool.slot] = true; }
    else { delete state.acknowledged[tool.slot]; }
    refreshSaveButton();
  });
  return agreement;
}

// ---- what is left on the spool ----------------------------------------------------------------
//
// A warning and nothing more: running out is something the printer can recover from, by
// refilling or by pausing for a new spool. The service sends what Spoolman says each toolhead's
// spool has left, and the page works out the shortfall, because only the page knows which
// toolhead each slot is on while somebody is still choosing.

// The toolhead a slot will print from: the map on screen where there is one, and the file's own
// numbering, slot 0 on T0, on a printer with no map to make.
function toolheadOfSlot(summary, tool) {
  return aMapApplies(summary) ? toolheadFor(tool.slot) : tool.slot;
}

// Added up per toolhead, because two slots on one spool take from the same spool, and either
// alone may fit where both together do not. Flagged only when more is needed than is left: both
// numbers are estimates, and a warning for every spool that is merely close would stop being read.
function shortOfFilament(summary) {
  var left = {};
  (summary.filament_left || []).forEach(function (one) { left[one.toolhead] = one.grams; });
  var needed = {};
  summary.tools.forEach(function (tool) {
    var toolhead = toolheadOfSlot(summary, tool);
    if (!tool.used_grams || toolhead === null || left[toolhead] === undefined) { return; }
    needed[toolhead] = (needed[toolhead] || 0) + tool.used_grams;
  });
  return Object.keys(needed).map(Number).sort(function (a, b) { return a - b; })
    .filter(function (toolhead) { return needed[toolhead] > left[toolhead]; })
    .map(function (toolhead) {
      return { toolhead: toolhead, needed: needed[toolhead], left: left[toolhead] };
    });
}

// Left is rounded down and needed rounded up, so the two numbers on screen never read as equal
// when one is in fact more than the other. Inside a box that is already a warning it draws no
// border of its own, so it does not read as a second, separate one.
function filamentWarning(short, inside) {
  if (!short || !short.length) { return null; }
  var warning = element("div", inside ? null : "warn");
  short.forEach(function (one) {
    warning.appendChild(element("p", null, t("page.filament-short", {
      toolhead: one.toolhead,
      left: Math.max(0, Math.floor(one.left)),
      needed: Math.ceil(one.needed)
    })));
  });
  warning.appendChild(element("p", "quiet", t("page.filament-short-note")));
  return warning;
}

function chosenPairs() {
  if (!state.chosenMap) { return null; }
  return Object.keys(state.chosenMap).map(Number).sort(function (a, b) { return a - b; })
    .map(function (slot) { return [slot, state.chosenMap[slot]]; });
}

function mapFromPairs(pairs) {
  if (!pairs) { return null; }
  var map = {};
  pairs.forEach(function (pair) { map[pair[0]] = pair[1]; });
  return map;
}

// Why no toolhead will do, in the reader's language. The English sentence comes with it and is
// what a row written before the key existed falls back to.
function planProblem(plan) {
  if (!plan) { return ""; }
  if (plan.problem_key) { return t(plan.problem_key, plan.problem_values); }
  return plan.problem || "";
}

function renderPreferences() {
  var target = document.getElementById("preferences");
  var offered = Boolean(state.printer && state.printer.supports_print_preferences);
  document.getElementById("step-options").hidden = !offered;
  numberTheSteps();
  if (!offered) {
    replaceChildren(target, []);
    return;
  }
  if (document.getElementById("level-bed")) { return; }
  var toggles = element("div", "toggles");
  toggles.appendChild(toggle("level-bed", t("page.level-the-bed"), true));
  toggles.appendChild(toggle("record-timelapse", t("page.record-a-timelapse"), true));
  replaceChildren(target, [
    toggles,
    element("p", "quiet", t("page.preferences-are-the-printer-s"))
  ]);
  // Levelling is most of the difference in setup time, so the tiles and the finish follow it.
  document.getElementById("level-bed").addEventListener("change", function () {
    renderFileStats(state.summary);
    refreshSaveButton();
  });
}

// A checkbox drawn as a switch. It stays a checkbox, so everything that reads one still works.
function toggle(id, labelText, checked) {
  var wrapper = checkbox(id, labelText, checked);
  wrapper.className = "toggle";
  return wrapper;
}

// The steps are numbered by what is on screen: a printer with no toolheads to map or no
// settings of its own to offer shows fewer of them, and a gap in the count reads as a bug.
function numberTheSteps() {
  var shown = document.querySelectorAll(".step:not([hidden]) .num");
  for (var position = 0; position < shown.length; position += 1) {
    shown[position].textContent = String(position + 1);
  }
}

function checkbox(id, labelText, checked) {
  var wrapper = element("div", "check");
  var box = document.createElement("input");
  box.type = "checkbox";
  box.id = id;
  box.checked = checked;
  var label = element("label", null, labelText);
  label.htmlFor = id;
  wrapper.appendChild(box);
  wrapper.appendChild(label);
  return wrapper;
}

function preferenceValue(id) {
  var box = document.getElementById(id);
  return box ? box.checked : null;
}

// ---- the schedule -----------------------------------------------------------------------------

function jobHeadline(job) {
  // A held job starts when somebody answers, not at its time, so "Starts" would be a promise the
  // row cannot keep. Its projections are left out by the service for the same reason.
  if (job.state === "scheduled" && job.hold_reason) {
    var due = { when: whenLocal(job.start_at) };
    return job.start_at <= Date.now() / 1000 ? t("page.was-due-held", due)
                                            : t("page.due-held", due);
  }
  if (job.state === "scheduled") { return t("page.starts-at", { when: whenLocal(job.start_at) }); }
  if (job.state === "starting") { return t("page.starting-now"); }
  if (job.state === "started") { return t("page.started-at", { when: whenLocal(job.decided_at) }); }
  return t("page.did-not-run", { why: whyItDidNotRun(job) });
}

// The key and its values where the job has them, and the stored English where it does not. A row
// settled before this existed keeps the sentence it was written with, which is the whole reason
// there was nothing to migrate.
function whyItDidNotRun(job) {
  if (job.detail_key) { return t(job.detail_key, job.detail_values); }
  return job.detail || "";
}

// What this job asked the printer for, as tags. Invisible once a job was scheduled until 0.1, and
// worth seeing: levelling is most of the difference between a two minute setup and a ten minute
// one, so this is the reason two rows can carry very different times.
function choicesOf(job) {
  var tags = [];
  if (job.level_bed === true) { tags.push([t("page.levelling"), "tag"]); }
  else if (job.level_bed === false) { tags.push([t("page.no-levelling"), "tag"]); }
  if (job.record_timelapse === true) { tags.push([t("page.timelapse"), "tag"]); }
  else if (job.record_timelapse === false) { tags.push([t("page.no-timelapse"), "tag"]); }
  if (jobNozzle(job)) {
    tags.push([jobNozzle(job), jobNozzleWarning(job) ? "tag is-warned" : "tag"]);
  }
  if (job.toolheads_chosen) { tags.push([t("page.toolheads-chosen-by-you"), "tag mine"]); }
  return tags;
}

// A space between the tags, so the row still reads as words to anything that reads its text.
function tagsOf(job) {
  var choices = choicesOf(job);
  if (!choices.length) { return null; }
  var row = element("div", "tags");
  choices.forEach(function (choice, position) {
    if (position) { row.appendChild(document.createTextNode(" ")); }
    row.appendChild(element("span", choice[1], choice[0]));
  });
  return row;
}

// The job payload does not carry the file's details, and asking the printer for them on every
// jobs poll would be a round trip every few seconds. The file list already knows, so a job
// borrows from it. A file that has gone from the printer since it was scheduled gets the
// placeholder, which is the honest answer to a preview nobody can produce any more.
function fileBehind(filename) {
  for (var index = 0; index < state.files.length; index += 1) {
    if (state.files[index].filename === filename) { return state.files[index]; }
  }
  return null;
}

function jobThumbnail(job) {
  var file = fileBehind(job.filename);
  if (!file || !file.has_thumbnail) { return element("span", "noshot"); }
  var picture = document.createElement("img");
  picture.loading = "lazy";
  picture.alt = "";
  picture.src = "./thumbnail?filename=" + encodeURIComponent(job.filename);
  return picture;
}

function isHeld(job) { return job.state === "scheduled" && Boolean(job.hold_reason); }

function isSettled(job) { return job.state === "started" || job.state === "cancelled"; }

// The word above a time: today and tomorrow by name, any other day by the browser's own
// weekday, because those are the two a person checks a schedule for.
function dayWord(epochSeconds) {
  var moment = new Date(epochSeconds * 1000);
  var today = new Date();
  var tomorrow = new Date(today.getFullYear(), today.getMonth(), today.getDate() + 1);
  if (moment.toDateString() === today.toDateString()) { return t("page.today"); }
  if (moment.toDateString() === tomorrow.toDateString()) { return t("page.tomorrow"); }
  return moment.toLocaleDateString(dateLocale(), { weekday: "short" });
}

function clockTime(epochSeconds) {
  return new Date(epochSeconds * 1000).toLocaleTimeString(dateLocale(),
    { hour: "numeric", minute: "2-digit" });
}

function shortDate(epochSeconds) {
  return new Date(epochSeconds * 1000).toLocaleDateString(dateLocale(),
    { day: "numeric", month: "short" });
}

// The time, large, for the eye. The sentence in the card says the same for a screen reader, so
// this block is hidden from one.
function timeBlock(job) {
  var block = element("div", "when");
  block.setAttribute("aria-hidden", "true");
  block.appendChild(element("span", null, dayWord(job.start_at)));
  block.appendChild(element("b", null, clockTime(job.start_at)));
  block.appendChild(element("span", null, shortDate(job.start_at)));
  return block;
}

function settledPill(job) {
  if (job.state === "started") { return element("span", "pill is-ok", t("state.started")); }
  if (job.detail_key === "detail.cancelled-by-you") {
    return element("span", "pill is-idle", t("state.cancelled"));
  }
  return element("span", "pill is-bad", t("page.pill-did-not-run"));
}

function renderJob(job) {
  var settled = isSettled(job);
  var card = element("div", isHeld(job) ? "job held" : "job");
  if (!settled) { card.appendChild(timeBlock(job)); }
  var body = element("div", "job-body");
  card.appendChild(body);
  if (settled) {
    var pillRow = element("div");
    pillRow.appendChild(settledPill(job));
    body.appendChild(pillRow);
  }
  var head = element("div", "job-head");
  head.appendChild(jobThumbnail(job));
  head.appendChild(element("span", "job-title", job.filename));
  body.appendChild(head);
  // A plain start time is what the block beside it already shows, so it is said only to a
  // screen reader. Everything else this line can say, the block cannot.
  var plainStart = job.state === "scheduled" && !job.hold_reason;
  body.appendChild(element("p", plainStart ? "quiet sr-only" : "quiet", jobHeadline(job)));

  if (job.state === "scheduled" && job.projected_finish) {
    body.appendChild(element("p", "quiet", describeFinish(job, job.setup)));
    var printing = howLong(job.estimated_seconds);
    var setup = describeSetup(job.setup);
    if (setup && printing) {
      body.appendChild(element("p", "facts",
        t("page.setup-then-printing", { setup: setup, printing: printing })));
    }
  }
  var tags = tagsOf(job);
  if (tags) { body.appendChild(tags); }
  // Only a job that is still scheduled can be waiting on you. A settled row carrying the flag
  // is either history from before it was cleared at cancellation, or a bug; either way saying
  // "waiting for your confirmation" about a job that already ran is worse than saying nothing.
  if (job.hold_reason === "long-silence" && job.state === "scheduled") {
    // Short on purpose. The banner above it has already said that nothing starts until you
    // confirm; this marker is for the row read on its own.
    body.appendChild(element("p", "warn", t("page.waiting-for-your-confirmation")));
  }
  if (job.hold_reason === "bed-not-confirmed" && job.state === "scheduled") {
    body.appendChild(heldForTheBed(job));
  }
  if ((job.hold_reason === "toolheads-changed" || job.hold_reason === "map-not-confirmed") &&
      job.state === "scheduled") {
    body.appendChild(heldForTheToolheads(job));
  }
  if (job.state === "scheduled" && job.filament_short && job.filament_short.length) {
    body.appendChild(filamentWarning(job.filament_short));
  }
  if (jobNozzleWarning(job)) { body.appendChild(element("p", "warn", jobNozzleWarning(job))); }
  if (job.overlaps_with) {
    body.appendChild(element("p", "warn", t("page.overlaps-with-an-earlier-job")));
  }
  if (job.printer_says) {
    // The printer's own words, passed through: translating a machine's message makes it
    // unsearchable and unreportable.
    body.appendChild(
      element("p", "facts", t("page.the-printer-says", { what: job.printer_says })));
  } else if (job.state === "started") {
    body.appendChild(element("p", "facts", t("page.no-record-of-how-it-went")));
  }

  var actions = element("div", "job-actions");
  if (job.state === "scheduled") {
    actions.appendChild(actionButton(t("page.edit"), function () { startEditing(job); }));
  }
  actions.appendChild(
    actionButton(t("page.schedule-another-like-this"), function () { copyInto(job); }));
  if (job.state === "scheduled") {
    actions.appendChild(actionButton(t("page.cancel"), function () { cancelJob(job); }, "danger"));
  }
  if (settled) {
    actions.appendChild(actionButton(t("page.remove"), function () { forgetJob(job); }));
  }
  body.appendChild(actions);
  if (state.editing === job.job_id) { card.style.borderColor = "var(--accent)"; }
  return card;
}

// Why the job did not start, said even once the reason has gone. A job that waits after the bed
// was dismissed on the printer's screen is doing what it was designed to do, since nothing
// starts on a screen dismissal, and with no reason on screen it would read as a bug.
function heldForTheBed(job) {
  // Until the printer has answered, the stronger question: asking somebody to clear a bed that
  // is already clear costs a glance, telling them it was dismissed when it was not costs a part.
  var stillShowing = !state.printer || showsAFinishedPrint(state.printer);
  var held = element("div", "warn");
  held.appendChild(element("p", null, stillShowing
    ? t("page.held-for-the-bed")
    : t("page.held-for-the-bed-since-dismissed", { when: whenLocal(job.held_at) })));
  // Two literal calls rather than one with a chosen key, so the catalogue check can see both.
  held.appendChild(actionButton(
    stillShowing ? t("page.cleared-start-now") : t("page.bed-clear-start-now"),
    function () { startNow(job); }));
  return held;
}

// What changed and what would work instead, on the row, with the one button that accepts it.
// The map offered is the scheduler's own against what is loaded now. Somebody who wants a
// different one has Edit, which asks for the whole map again.
function heldForTheToolheads(job) {
  var changed = job.hold_reason === "toolheads-changed";
  var held = element("div", "warn");
  held.appendChild(element("p", null, changed ? t("page.held-for-the-toolheads")
                                              : t("page.held-for-the-map")));
  if (changed && whatChanged(job)) { held.appendChild(element("p", "quiet", whatChanged(job))); }
  var offered = job.toolheads_proposal;
  if (offered && offered.acceptable) {
    held.appendChild(element("p", null,
      t("page.it-would-print", { mapping: describeOffer(offered) })));
    // Before the button, so a map onto a nearly empty spool is not accepted unseen.
    var short = filamentWarning(offered.filament_short, true);
    if (short) { held.appendChild(short); }
    var otherNozzle = jobNozzleWarning(offered);
    if (otherNozzle) { held.appendChild(element("p", null, otherNozzle)); }
    var late = job.start_at <= Date.now() / 1000;
    var label;
    if (changed) { label = late ? t("page.use-this-map-start-now") : t("page.use-this-map"); }
    else { label = late ? t("page.map-is-right-start-now") : t("page.map-is-right"); }
    held.appendChild(actionButton(label, function () { acceptTheMap(job, offered); }));
  } else if (offered) {
    held.appendChild(element("p", "stop", planProblem(offered)));
    held.appendChild(element("p", "quiet", t("page.edit-to-choose-the-toolheads")));
  }
  return held;
}

function whatChanged(job) {
  if (job.hold_detail_key === "detail.toolheads-changed") {
    return t("page.what-changed", {
      changes: joinedWith("list.separator-clauses", job.hold_detail_values.changes || [])
    });
  }
  return job.hold_detail_key ? t(job.hold_detail_key, job.hold_detail_values) : "";
}

function describeOffer(offered) {
  return joinedWith("list.separator-clauses", offered.assignments.map(function (one) {
    var values = { slot: one.slot, toolhead: one.toolhead, material: one.filament_type,
                   colour: one.loaded_colour };
    return one.loaded_colour ? t("page.proposal-slot", values)
                             : t("page.proposal-slot-without-colour", values);
  }));
}

function acceptTheMap(job, offered) {
  postJson("./jobs/accept-toolheads", { job_id: job.job_id, toolheads: offered.toolheads })
    .then(function () { return Promise.all([loadJobs(), loadPrinter()]); })
    .catch(function (problem) {
      showProblem(document.getElementById("form-problem"), problem.message);
      return loadJobs();
    });
}

function startNow(job) {
  postJson("./jobs/start-now", { job_id: job.job_id })
    .then(function () { return Promise.all([loadJobs(), loadPrinter()]); })
    .catch(function (problem) {
      showProblem(document.getElementById("form-problem"), problem.message);
    });
}

function actionButton(label, whenClicked, look) {
  var button = element("button", look ? "small " + look : "small", label);
  button.type = "button";
  button.addEventListener("click", whenClicked);
  return button;
}

// Both lists were in the order jobs happened to be created, which is not what either list is
// for. The scheduled one existed to say what happens next and put a job re-created after a
// failure at the bottom although it was due first. The settled one reversed that, which looks
// like newest first often enough to be trusted and then quietly is not.
function byJobId(a, b) {
  return a.job_id < b.job_id ? -1 : (a.job_id > b.job_id ? 1 : 0);
}

function bySoonestFirst(a, b) { return a.start_at - b.start_at || byJobId(a, b); }

// When a job settled: when it started, or for one that never did, when it was due. This is
// deliberately the same key the service trims on, so the row that disappears when the list is
// capped is always the one at the bottom of what you can see.
function whenItSettled(job) { return job.decided_at || job.start_at; }

function byNewestSettledFirst(a, b) {
  return whenItSettled(b) - whenItSettled(a) || byJobId(b, a);
}

function renderJobs() {
  var pending = state.jobs.filter(function (job) {
    return (job.state === "scheduled" || job.state === "starting") && !isHeld(job);
  }).sort(bySoonestFirst);
  // A held job is not on its way to starting: it waits for a person, so it is shown where a
  // person looks first rather than in the list of what happens next.
  var waiting = state.jobs.filter(isHeld).sort(bySoonestFirst);
  var settled = state.jobs.filter(isSettled).sort(byNewestSettledFirst);

  // Only the long silence belongs in the banner. A job waiting for the bed asks its own
  // question on its own row, and "the scheduler was not running" would be untrue about it.
  renderHeldNotice(waiting.filter(function (job) { return job.hold_reason === "long-silence"; }));
  document.getElementById("attention").hidden = !waiting.length;
  document.getElementById("attention-count").textContent =
    t("page.jobs-held", { count: waiting.length });
  replaceChildren(document.getElementById("waiting"), waiting.map(renderJob));
  replaceChildren(document.getElementById("pending"),
    pending.length ? pending.map(renderJob)
                   : [element("p", "quiet", t("page.nothing-scheduled"))]);
  replaceChildren(document.getElementById("settled"),
    settled.length ? settled.map(renderJob)
                   : [element("p", "quiet", t("page.nothing-settled-yet"))]);
  document.getElementById("pending-count").textContent = pending.length ? pending.length : "";
  document.getElementById("settled-count").textContent = settled.length ? settled.length : "";
  renderClearButton(settled.length);
  renderNextUp(pending);
  refreshThePreviews();
}

// What happens next, in the header, so a glance at the page answers the question it exists for.
function renderNextUp(pending) {
  var target = document.getElementById("next-up");
  var next = pending.filter(function (job) { return job.state === "scheduled"; })[0];
  target.hidden = !next;
  if (!next) { replaceChildren(target, []); return; }
  replaceChildren(target, [
    element("span", "quiet", t("page.next-up")),
    element("b", null, next.filename),
    element("span", "quiet", t("page.next-up-when", {
      day: dayWord(next.start_at), time: clockTime(next.start_at),
      count: { message: "page.scheduled-count", values: { count: pending.length } }
    }))
  ]);
}

// ---- the form ---------------------------------------------------------------------------------

function refreshSaveButton() {
  var chosen = state.chosen;
  var when = document.getElementById("start-at").value;
  var acknowledged = document.getElementById("bed-clear").checked;
  // The scheduler's own map failing makes a file unschedulable only while the scheduler is
  // choosing. The service refuses it too; this is so the button says so first.
  var unplannable = Boolean(state.summary && !state.chosenMap && planProblem(state.summary.plan));
  var toolheadsMissing = [];
  slotsWithoutAToolhead().forEach(function (tool) {
    toolheadsMissing.push(t("page.a-toolhead-for-slot", { slot: tool.slot }));
  });
  slotsOnADifferentMaterial().forEach(function (tool) {
    if (!state.acknowledged[tool.slot]) {
      toolheadsMissing.push(t("page.your-word-on-slot", { slot: tool.slot }));
    }
  });
  var missing = [];
  if (!chosen) { missing.push(t("page.a-file")); }
  if (!when) { missing.push(t("page.a-time")); }
  if (!acknowledged) { missing.push(t("page.your-promise-about-the-bed")); }
  missing = missing.concat(toolheadsMissing);
  document.getElementById("save").disabled = unplannable || missing.length > 0;
  sayWhyTheButtonIsOff(missing, unplannable);
  renderTheChecklist([
    [t("page.a-file"), Boolean(chosen)],
    aMapApplies(state.summary) ? [t("page.the-toolheads"), !toolheadsMissing.length && !unplannable]
                               : null,
    [t("page.a-time"), Boolean(when)],
    [t("page.your-promise-about-the-bed"), acknowledged]
  ]);
  markTheStepsDone(Boolean(chosen), !toolheadsMissing.length && !unplannable, Boolean(when),
                   acknowledged);
  refreshThePreviews();
}

// What the button still waits for, as ticks beside it. The sentence under it says the same for a
// screen reader, which is why this list is hidden from one.
function renderTheChecklist(items) {
  replaceChildren(document.getElementById("save-checklist"),
    items.filter(Boolean).map(function (item) {
      return element("li", item[1] ? "have" : null, item[0]);
    }));
}

function markTheStepsDone(fileChosen, toolheadsSettled, timeChosen, bedPromised) {
  document.getElementById("step-file").classList.toggle("done", fileChosen);
  document.getElementById("step-tools").classList.toggle("done", toolheadsSettled);
  document.getElementById("step-when").classList.toggle("done", timeChosen);
  document.getElementById("step-bed").classList.toggle("done", bedPromised);
}

// A button that is disabled and silent about it is a puzzle. This one had four separate
// reasons to be off and named none of them, so the answer was to go and read the source. The
// ticks say it to the eye; this says it in a sentence, and in full where the ticks cannot.
function sayWhyTheButtonIsOff(missing, unplannable) {
  var target = document.getElementById("save-blocked");
  if (unplannable) {
    // Already spelled out in full above, so this points rather than repeats, and it is shown,
    // because no tick says it.
    target.textContent = t("page.cannot-be-scheduled-see-above");
    target.classList.remove("sr-only");
    return;
  }
  target.classList.add("sr-only");
  target.textContent = missing.length ? t("page.still-needed", { things: inPlainList(missing) })
                                      : "";
}

// ---- what the form already knows about the job it is making ----------------------------------
//
// The same arithmetic the service does for a saved job (service.py, projected_finish and
// overlapping_job_ids), done here on the numbers the page already holds, so the answer is on
// screen before the save rather than after it. The service stays the one that decides: this only
// tells somebody sooner.

// SetupTimes.for_choice, in the page: the measurement for the levelling choice on the form, or
// the general one when there is none for it.
function setupForTheForm() {
  var setups = state.setup;
  if (!setups) { return null; }
  var levelling = preferenceValue("level-bed");
  if (levelling === true && setups.levelled) { return setups.levelled; }
  if (levelling === false && setups.unlevelled) { return setups.unlevelled; }
  return setups.overall;
}

function formStartsAt() {
  var typed = document.getElementById("start-at").value;
  if (!typed) { return null; }
  var epoch = new Date(typed).getTime() / 1000;
  return isNaN(epoch) ? null : epoch;
}

// The projection for the job on the form, shaped like a saved job's so describeFinish reads both.
function formProjection() {
  var startAt = formStartsAt();
  var estimate = state.summary && state.summary.estimated_seconds;
  if (startAt === null || !estimate) { return null; }
  var setup = setupForTheForm();
  var finishAfter = function (setupSeconds) { return startAt + (setupSeconds || 0) + estimate; };
  return {
    start_at: startAt,
    setup: setup,
    projected_finish: finishAfter(setup && setup.typical),
    projected_finish_from: finishAfter(setup && setup.shortest),
    projected_finish_to: finishAfter(setup && setup.longest)
  };
}

function refreshThePreviews() {
  var projection = formProjection();
  var finish = document.getElementById("finish-preview");
  finish.hidden = !projection;
  finish.textContent = projection ? describeFinish(projection, projection.setup) : "";
  replaceChildren(document.getElementById("overlap-preview"),
    projection ? overlapsOf(projection).map(function (sentence) {
      return element("p", "warn", sentence);
    }) : []);
}

// Both ways round. The job on the form may start before an earlier one is done, or still be
// printing when a later one is due; either way one of them would be cancelled as busy. Like the
// service, it takes the slowest setup for the earlier job, and leaves held jobs out, because
// nobody knows when those will run.
function overlapsOf(projection) {
  var others = state.jobs.filter(function (job) {
    return job.state === "scheduled" && !job.hold_reason && job.job_id !== state.editing;
  });
  var sentences = [];
  others.forEach(function (job) {
    var earlierEnds = job.projected_finish_to || job.projected_finish;
    if (job.start_at <= projection.start_at && earlierEnds && projection.start_at < earlierEnds) {
      sentences.push(t("page.would-start-during", { filename: job.filename }));
    }
    if (job.start_at > projection.start_at && job.start_at < projection.projected_finish_to) {
      sentences.push(t("page.would-run-into", {
        filename: job.filename, when: whenLocal(job.start_at)
      }));
    }
  });
  return sentences;
}

// ---- quick picks -------------------------------------------------------------------------------
//
// The times people schedule for, one click away. Each one only fills in the field, so the time
// is on screen to check before anything is saved. Tonight's is offered only while it is still
// ahead.
var QUICK_PICKS = [
  { days: 1, hour: 6, key: "page.quick-tomorrow-at" },
  { days: 1, hour: 8, key: "page.quick-tomorrow-at" },
  { days: 0, hour: 22, key: "page.quick-tonight-at" }
];

function quickPickMoment(pick) {
  var now = new Date();
  return new Date(now.getFullYear(), now.getMonth(), now.getDate() + pick.days, pick.hour, 0);
}

function renderQuickPicks() {
  var now = new Date();
  var offered = QUICK_PICKS.filter(function (pick) { return quickPickMoment(pick) > now; });
  replaceChildren(document.getElementById("quick-picks"), offered.map(function (pick) {
    var moment = quickPickMoment(pick);
    var label = pick.key === "page.quick-tonight-at"
      ? t("page.quick-tonight-at", { time: clockTime(moment.getTime() / 1000) })
      : t("page.quick-tomorrow-at", { time: clockTime(moment.getTime() / 1000) });
    var button = element("button", null, label);
    button.type = "button";
    button.addEventListener("click", function () {
      document.getElementById("start-at").value = localInputValue(moment.getTime() / 1000);
      refreshSaveButton();
    });
    return button;
  }));
}

// Both the separator and the word before the last item come from the catalogue: "a and b" is
// not how every language ends a list.
function inPlainList(items) {
  if (items.length === 1) { return items[0]; }

  return items.slice(0, -1).join(t("list.separator")) + t("list.last-separator") +
    items[items.length - 1];
}

function startEditing(job) {
  state.editing = job.job_id;
  document.getElementById("form-heading").textContent = t("page.edit-this-job");
  document.getElementById("save").textContent = t("page.save-changes");
  document.getElementById("stop-editing").hidden = false;
  fillForm(job, true);
  renderJobs();
}

function copyInto(job) {
  stopEditing();
  fillForm(job, false);
}

function stopEditing() {
  state.editing = null;
  document.getElementById("form-heading").textContent = t("page.schedule-a-print");
  document.getElementById("save").textContent = t("page.schedule-it");
  document.getElementById("stop-editing").hidden = true;
  showProblem(document.getElementById("form-problem"), null);
  renderJobs();
}

function fillForm(job, keepTime) {
  state.chosen = job.filename;
  renderFiles();
  // Changing the file or the time clears the promise about the bed, because the promise was about
  // a particular moment and a particular thing on the plate.
  document.getElementById("bed-clear").checked = false;
  document.getElementById("start-at").value = keepTime ? localInputValue(job.start_at) : "";
  // The bed promise is the only thing that does not carry over. Everything else has to, because
  // a form left at its last state is a job quietly changing its mind: edit the time on a
  // levelled job while these sit unchecked and it stops levelling with nothing on screen to
  // say so. "Schedule another like this" has the same duty, and a stronger claim to it.
  setPreference("level-bed", job.level_bed);
  setPreference("record-timelapse", job.record_timelapse);
  // The map carries over like the rest, and the agreement to a different material does not:
  // like the bed, it was given about a particular moment.
  state.chosenMap = mapFromPairs(job.toolheads_chosen);
  state.acknowledged = {};
  loadSummary(job.filename);
  refreshSaveButton();
  document.getElementById("form-heading").scrollIntoView({ block: "start" });
}

function setPreference(id, value) {
  var box = document.getElementById(id);
  // Absent on a printer that does not offer the choice, where there is nothing to carry.
  if (!box) { return; }
  // A job scheduled before the printer offered the choice carries null. A fresh form starts
  // both on, so that is what a job which never made a choice is shown.
  box.checked = value === null || value === undefined ? true : Boolean(value);
}

function localInputValue(epochSeconds) {
  var when = new Date(epochSeconds * 1000);
  var pad = function (value) { return String(value).padStart(2, "0"); };
  return when.getFullYear() + "-" + pad(when.getMonth() + 1) + "-" + pad(when.getDate()) +
    "T" + pad(when.getHours()) + ":" + pad(when.getMinutes());
}

function chosenInstant() {
  var typed = document.getElementById("start-at").value;
  return { typed: typed, epoch: new Date(typed).getTime() / 1000 };
}

function save() {
  var chosen = chosenInstant();
  var body = {
    filename: state.chosen,
    start_at: chosen.epoch,
    typed_time: chosen.typed,
    timezone_name: Intl.DateTimeFormat().resolvedOptions().timeZone,
    bed_acknowledged: document.getElementById("bed-clear").checked,
    level_bed: preferenceValue("level-bed"),
    record_timelapse: preferenceValue("record-timelapse"),
    toolheads_chosen: chosenPairs(),
    materials_acknowledged: Object.keys(state.acknowledged).map(Number)
  };
  if (state.editing) { body.job_id = state.editing; }
  var path = state.editing ? "./jobs/update" : "./jobs";

  document.getElementById("save").disabled = true;
  postJson(path, body).then(function () {
    stopEditing();
    emptyTheForm();
    return loadJobs();
  }).catch(function (problem) {
    showProblem(document.getElementById("form-problem"), problem.message);
    refreshSaveButton();
  });
}

// After a save, the form is a fresh one: no file, no time, no promise, no map. A file left chosen
// with its toolhead lists still on screen read as a job still being edited, which it was not.
// Levelling and timelapse are left as they are, as they always were. "Schedule another like
// this" on the row is the way back to the same file.
function emptyTheForm() {
  state.chosen = "";
  state.summary = null;
  state.chosenMap = null;
  state.acknowledged = {};
  document.getElementById("start-at").value = "";
  document.getElementById("bed-clear").checked = false;
  renderFiles();
  renderFileFacts();
  refreshSaveButton();
}

function forgetJob(job) {
  // Ours to forget, not the printer's: its own record of what it printed is untouched.
  postJson("./jobs/forget", { job_id: job.job_id })
    .then(loadJobs)
    .catch(function (problem) {
      showProblem(document.getElementById("form-problem"), problem.message);
    });
}

// Two clicks, with the button saying what the second one will do. A browser confirm() would
// block the browser harness this page is tested with, and a dialog for a list of finished jobs
// is heavier than the thing deserves.
var DISARM_AFTER_MILLISECONDS = 6000;
var disarmTimer = null;

function armTheClear() {
  state.armedToClear = true;
  renderJobs();
  if (disarmTimer) { clearTimeout(disarmTimer); }
  disarmTimer = setTimeout(function () {
    state.armedToClear = false;
    renderJobs();
  }, DISARM_AFTER_MILLISECONDS);
}

function clearTheSettledList() {
  state.armedToClear = false;
  if (disarmTimer) { clearTimeout(disarmTimer); disarmTimer = null; }
  postJson("./jobs/forget-settled", {})
    .then(loadJobs)
    .catch(function (problem) {
      showProblem(document.getElementById("form-problem"), problem.message);
    });
}

// The scheduler can stop running without anybody deciding that it should: the daemon
// deactivates a plugin that breaks Klipper or Moonraker, a printer sits switched off for a
// fortnight, somebody uninstalls and the schedule survives because the platform keeps a
// plugin's data on purpose. In all three it comes back holding promises nobody has looked at
// since, so it asks once rather than acting on them.
function renderHeldNotice(held) {
  var target = document.getElementById("held-notice");
  if (!held.length) { replaceChildren(target, []); return; }
  var notice = element("div", "warn");
  notice.appendChild(element("p", null, t("page.held", { count: held.length })));
  notice.appendChild(element("p", "quiet", t("page.held-note")));
  notice.appendChild(
    actionButton(t("page.held-still-stands", { count: held.length }), releaseTheHeldJobs));
  replaceChildren(target, [notice]);
}

function releaseTheHeldJobs() {
  postJson("./jobs/release", {})
    .then(loadJobs)
    .catch(function (problem) {
      showProblem(document.getElementById("form-problem"), problem.message);
    });
}

function renderClearButton(howMany) {
  var target = document.getElementById("clear-settled");
  if (!howMany) { replaceChildren(target, []); state.armedToClear = false; return; }
  var button = state.armedToClear
    ? actionButton(t("page.really-remove", { count: howMany }), clearTheSettledList)
    : actionButton(t("page.clear-the-list"), armTheClear);
  if (state.armedToClear) { button.className = "small armed"; }
  replaceChildren(target, [button]);
}

function cancelJob(job) {
  postJson("./jobs/cancel", { job_id: job.job_id })
    .then(loadJobs)
    .catch(function (problem) {
      showProblem(document.getElementById("form-problem"), problem.message);
    });
}

// ---- loading ----------------------------------------------------------------------------------

function loadJobs() {
  return api("./jobs").then(function (payload) {
    state.jobs = payload.jobs || [];
    // The printer's measured setup times, which the form's tiles and finish preview read.
    state.setup = payload.setup || null;
    renderJobs();
    renderFileStats(state.summary);
  }).catch(function (problem) {
    replaceChildren(document.getElementById("pending"), [element("p", "stop", problem.message)]);
  });
}

function loadPrinter() {
  return api("./printer").then(function (payload) {
    state.printer = payload;
    renderPrinter();
    renderPreferences();
    // A job held for the bed says different things depending on what the printer shows, and
    // the two requests land in whichever order they land in. Redrawn here so a row is never a
    // poll behind the printer it describes.
    renderJobs();
  }).catch(function (problem) {
    document.getElementById("printer-line").textContent = problem.message;
  });
}

function loadFiles() {
  return api("./files").then(function (payload) {
    var arrived = payload.files || [];
    // Redrawing a list somebody is scrolling loses their place and makes every lazy thumbnail
    // request itself again. On a poll that is nearly always a no-op, so the list is only
    // rebuilt when it has actually changed, and the common case disturbs nothing at all.
    if (state.files.length && signatureOf(arrived) === signatureOf(state.files)) {
      state.files = arrived;
      return;
    }
    state.files = arrived;
    renderFiles();
    // The job rows take their pictures from this list, and the two requests land in whichever
    // order they land in, so the jobs are redrawn once the files are known.
    renderJobs();
  }).catch(function (problem) {
    showProblem(document.getElementById("form-problem"), problem.message);
  });
}

// Everything the list draws from, and nothing else: a thumbnail appearing or a file being
// reprinted should redraw, the order of two unrelated fields should not.
function signatureOf(files) {
  return files.map(function (file) {
    return [file.filename, file.modified, file.last_printed, file.estimated_seconds,
            file.has_thumbnail].join("\u0001");
  }).join("\u0002");
}

function whenDay(epochSeconds) {
  if (!epochSeconds) { return null; }
  var moment = new Date(epochSeconds * 1000);
  var today = new Date();
  var sameDay = moment.toDateString() === today.toDateString();
  return sameDay ? moment.toLocaleTimeString(dateLocale())
                 : moment.toLocaleDateString(dateLocale());
}

function describeFile(file) {
  var parts = [];
  var sliced = whenDay(file.modified);
  if (sliced) { parts.push(t("page.sliced", { when: sliced })); }
  var printed = whenDay(file.last_printed);
  // Said out loud rather than left blank: on a page that starts prints unattended, a file
  // nobody has ever run is worth knowing about before six in the morning.
  parts.push(printed ? t("page.printed", { when: printed }) : t("page.never-printed"));
  var duration = howLong(file.estimated_seconds);
  if (duration) { parts.push(duration); }
  return joinedWith("list.separator-dot", parts);
}

function renderFileRow(file) {
  var row = element("button", "file");
  row.type = "button";
  row.setAttribute("aria-pressed", file.filename === state.chosen ? "true" : "false");
  row.dataset.filename = file.filename;
  if (file.has_thumbnail) {
    var picture = document.createElement("img");
    picture.loading = "lazy";
    picture.alt = "";
    picture.src = "./thumbnail?filename=" + encodeURIComponent(file.filename);
    row.appendChild(picture);
  } else {
    row.appendChild(element("span", "noshot"));
  }
  var lines = element("span");
  lines.appendChild(element("span", "file-name", file.filename));
  lines.appendChild(element("div", "quiet", describeFile(file)));
  row.appendChild(lines);
  row.addEventListener("click", function () { chooseFile(file.filename); });
  return row;
}

// Every order breaks its ties on the name, so the same list always comes out the same way and
// nothing shuffles under you between refreshes.
var HOW_TO_SORT = {
  newest: function (a, b) { return b.modified - a.modified || byName(a, b); },
  oldest: function (a, b) { return a.modified - b.modified || byName(a, b); },
  // Never printed is zero, which lands at the bottom of this one, where it belongs.
  printed: function (a, b) { return b.last_printed - a.last_printed || byName(a, b); },
  name: byName,
  "name-back": function (a, b) { return byName(b, a); }
};

function byName(a, b) {
  return a.filename.localeCompare(b.filename);
}

function matchingFiles() {
  var needle = document.getElementById("file-search").value.trim().toLowerCase();
  var chosen = HOW_TO_SORT[document.getElementById("file-sort").value] || HOW_TO_SORT.newest;
  var matching = needle
    ? state.files.filter(function (file) {
        return file.filename.toLowerCase().indexOf(needle) >= 0;
      })
    : state.files.slice();
  return matching.sort(chosen);
}

function renderFiles() {
  var matching = matchingFiles();
  var drawn = matching.slice(0, MOST_FILES_TO_DRAW);
  replaceChildren(document.getElementById("file-list"),
    drawn.length ? drawn.map(renderFileRow)
                 : [element("p", "quiet", t("page.no-file-matches"))]);
  var count = document.getElementById("file-count");
  count.textContent = matching.length > drawn.length
    ? t("page.showing-some-files", { drawn: drawn.length, total: matching.length })
    : "";
}

function chooseFile(filename) {
  state.chosen = filename;
  // A map is a map of one file's slots, so a different file starts from the scheduler's own.
  state.chosenMap = null;
  state.acknowledged = {};
  renderFiles();
  loadSummary(filename);
  refreshSaveButton();
}

function loadSummary(filename) {
  if (!filename) { state.summary = null; renderFileFacts(); refreshSaveButton(); return; }
  api("./file?filename=" + encodeURIComponent(filename)).then(function (payload) {
    // An answer for a file that is no longer the chosen one, because the form was emptied or
    // another file picked while it was on its way, is dropped rather than drawn.
    if (state.chosen !== filename) { return; }
    state.summary = payload;
    renderFileFacts();
    refreshSaveButton();
  }).catch(function () {
    if (state.chosen !== filename) { return; }
    state.summary = null;
    renderFileFacts();
  });
}

// Changing the nozzle is the way to answer the form's warning, so what is fitted is asked again
// while a file is chosen. Only that is taken from the answer, and only a change is drawn, so the
// map and everything else on the form stay as they are.
//
// No nozzles at all is either a printer that does not report them or one that could not answer
// just then. The second is over soon, so that is asked a few times and then left alone.
//
// Each request is numbered, because a slow answer can arrive after that of a later request. It
// says what was fitted before, and drawn then it would bring back a nozzle that is gone.
var ASKS_WITHOUT_AN_ANSWER = 6;

function refreshFittedNozzles() {
  var summary = state.summary;
  if (!summary) { return; }
  if (!summary.nozzles.length) {
    summary.asks_without_an_answer = (summary.asks_without_an_answer || 0) + 1;
    if (summary.asks_without_an_answer > ASKS_WITHOUT_AN_ANSWER) { return; }
  }
  var request = summary.nozzle_requests = (summary.nozzle_requests || 0) + 1;
  api("./file?filename=" + encodeURIComponent(state.chosen)).then(function (payload) {
    // An empty answer is a printer that could not say just now, not one without nozzles, so it
    // does not count as the newest either.
    if (!payload.nozzles.length || request < (summary.newest_nozzle_answer || 0)) { return; }
    summary.newest_nozzle_answer = request;
    var asBefore = JSON.stringify(payload.nozzles) === JSON.stringify(summary.nozzles);
    if (state.summary !== summary || asBefore) { return; }
    summary.nozzles = payload.nozzles;
    renderFileFacts();
  }).catch(function () {
    // The next poll asks again, and the warning on screen was true a moment ago.
  });
}

// showPicker throws when the browser decides the call was not user activated, and it is absent
// on anything older, so both are handled rather than left to become a console error.
document.getElementById("pick-time").addEventListener("click", function () {
  var when = document.getElementById("start-at");
  if (typeof when.showPicker !== "function") { when.focus(); return; }
  try { when.showPicker(); } catch (unavailable) { when.focus(); }
});

document.getElementById("file-search").addEventListener("input", renderFiles);
document.getElementById("file-sort").addEventListener("change", renderFiles);
document.getElementById("start-at").addEventListener("input", refreshSaveButton);
document.getElementById("bed-clear").addEventListener("change", refreshSaveButton);
document.getElementById("save").addEventListener("click", save);
document.getElementById("stop-editing").addEventListener("click", stopEditing);

function renderStartHelp() {
  document.getElementById("start-help").textContent =
    t("page.start-help", { zone: Intl.DateTimeFormat().resolvedOptions().timeZone });
}

// Only drawn when there is a choice to make. One language installed is not a choice, and a
// select with a single entry is furniture.
function renderLanguagePicker() {
  var target = document.getElementById("language-pick");
  var tags = Object.keys(CATALOGUES);
  if (tags.length < 2) { replaceChildren(target, []); return; }
  var label = element("label", "quiet", t("page.language"));
  label.htmlFor = "language";
  var select = document.createElement("select");
  select.id = "language";
  // First, and the way back: picking it forgets the choice, so the printer's own setting
  // reaches this reader again the next time somebody changes it.
  select.appendChild(anOption("", t("page.follow-the-printer", {
    language: languageCalledInItself(PRINTER_LANGUAGE)
  })));
  tags.forEach(function (tag) { select.appendChild(anOption(tag, languageCalledInItself(tag))); });
  select.value = rememberedLanguage();
  select.addEventListener("change", function () {
    rememberLanguage(select.value);
    language = languageNow();
    redrawEverything();
  });
  var wrapper = element("span", "picker");
  wrapper.appendChild(select);
  replaceChildren(target, [label, wrapper]);
}

function anOption(value, text) {
  var option = document.createElement("option");
  option.value = value;
  option.textContent = text;
  return option;
}

// Each language names itself, in itself, so the list reads the same whatever the page is in.
function languageCalledInItself(tag) {
  var named = (CATALOGUES[tag] || {})["language.name"];
  return typeof named === "string" ? named : tag;
}

// Everything that holds text, after a language changes. The checkboxes are rebuilt rather than
// relabelled, so their state is carried over by hand; losing a levelling choice to a change of
// language would be a quiet way to ruin a print.
function redrawEverything() {
  var levelling = preferenceValue("level-bed");
  var timelapse = preferenceValue("record-timelapse");
  applyStaticText();
  replaceChildren(document.getElementById("preferences"), []);
  renderPreferences();
  setPreference("level-bed", levelling);
  setPreference("record-timelapse", timelapse);
  if (state.editing) {
    document.getElementById("form-heading").textContent = t("page.edit-this-job");
    document.getElementById("save").textContent = t("page.save-changes");
  }
  renderStartHelp();
  renderQuickPicks();
  renderLanguagePicker();
  renderPrinter();
  renderFiles();
  renderFileFacts();
  renderJobs();
  refreshSaveButton();
}

applyStaticText();
renderStartHelp();
renderQuickPicks();
renderLanguagePicker();
numberTheSteps();
refreshSaveButton();
// Open beside the form on a wide screen, where there is room for it; folded on a phone, where
// the schedule matters more than its history. Only at load: after that it is the reader's.
if (window.matchMedia("(min-width: 860px)").matches) {
  document.getElementById("settled-fold").open = true;
}

loadPrinter();
loadFiles();
loadJobs();
// Only the lists and the printer line are redrawn, never the form, so a refresh cannot swallow
// what someone is halfway through typing. The one exception is the chosen file's toolheads, when
// a nozzle was changed: nothing is typed there.
setInterval(function () { loadPrinter(); loadJobs(); renderQuickPicks(); },
            REFRESH_MILLISECONDS);
setInterval(function () {
  if (document.visibilityState === "visible") { refreshFittedNozzles(); }
}, REFRESH_MILLISECONDS);
// Slower than the other two, because a directory read costs the printer more than a status
// query, and skipped entirely while the tab is hidden: a page left open all day should not ask
// a printer to walk its gcode directory four times a minute for nobody to look at.
setInterval(function () {
  if (document.visibilityState === "hidden") { return; }
  loadFiles();
}, FILES_REFRESH_MILLISECONDS);
// And caught up the moment somebody comes back to the tab, so returning to it never shows a
// list that is a poll behind.
document.addEventListener("visibilitychange", function () {
  if (document.visibilityState === "visible") { loadFiles(); }
});
</script>
</body>
</html>
"""


def render_schedule_page(service_version: str, language: str = ENGLISH) -> str:
    """Render the scheduler page, carrying every catalogue and starting in one of them.

    Every catalogue goes into the page rather than being fetched: they are a few kilobytes, it
    saves a round trip, and it is what lets a reader choose a language for themselves without
    the printer serving a different page to everybody else. They are read here rather than at
    import time, so editing one over SSH shows up on the next reload.
    """
    catalogues = {tag: catalogue(tag) for tag in known_tags()}
    chosen = language if language in catalogues else ENGLISH
    return (
        PAGE_TEMPLATE.replace("__VERSION__", service_version)
        .replace("__CATALOGUES__", _inside_a_script(catalogues))
        .replace("__LANGUAGE__", chosen)
    )


def _inside_a_script(value: Any) -> str:
    """JSON that cannot end the script element it sits in, whatever a translator wrote."""
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c")
