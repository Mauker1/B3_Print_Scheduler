<!--
SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
SPDX-License-Identifier: AGPL-3.0-or-later
-->

# Print Scheduler

Pick a sliced file that is already on the printer, pick when it should start, and the printer starts
it for you at that time.

Most slicers can upload a file without printing it. This plugin is the other half: it decides when
that file runs. Upload in the evening, print at six, without getting up to press start.

## How it works

Open **Print scheduler** in the Bespok3d app, or `/print-scheduler/` on the printer's own web
address. Pick a file the printer already has, pick when it should start, promise the bed will be
clear, and it is scheduled. A job that has not fired yet can be edited or cancelled, and any job
can be used as the starting point for another.

The top of the page says what the printer is doing and which job is next. Below it, a **Waiting
for you** card appears only when a job is held and needs an answer from you; everything about
holds is further down this page. The form is a set of numbered steps (the file, its toolheads,
when, the printer's own settings, the bed), each marked as it is done, and the ticks beside the
button say what it is still waiting for. Under the time field, quick picks fill in tomorrow at
06:00 or 08:00, or tonight at 22:00 while that is still ahead; they only fill in the field, and
nothing is saved until you press the button.

The file list is newest first, because the file you want is almost always the one you just
sliced. Each row carries the slicer's own thumbnail, when the file was sliced, when it last
printed, and how long it takes, and a file nobody has ever printed says so rather than leaving a
blank. There is a search box and a sort control, and a long list draws its first forty rows and asks
you to narrow it. Newest first is the default; oldest first, last printed, and name either way
round are there when you want them, and each breaks its ties on the name so the order never
shuffles under you.

Picking a file shows what it will use: which toolheads, which material and colour in each, how
long the slicer thinks the printing takes, and what it will heat the bed to. A scheduled job then
shows the whole thing, setup time included, because the two are not the same and only one of them
is in the file. The form shows the projected finish as soon as there is a file and a time, before
you save. If an earlier job is projected to still be printing when this one is due, or this one
would still be printing when a later job is due, the form says so, naming the other job, while you
are still looking at it, rather than letting it become a cancellation at six in the morning. The
job's row says it again once it is saved. Either way it is a warning: what decides is the rule at
start time, below.

The page needs JavaScript. It is a printer's web interface, and so is everything else on the
machine.

## Use at your own risk

Scheduling a print means deciding, each time, that it may start while nobody is watching. The
scheduler checks what it can: that the printer is idle, that the job's time has not passed, and
that the toolheads still hold what you saw. It cannot see the bed, the nozzle or the room around
the printer. It takes your word about those, and the printer's word about everything else. Keep
the printer's own safety features on, and only schedule a print you would be comfortable leaving
to run unattended.

To the extent the law allows, it is provided as is, without warranty; see sections 15 and 16 of
the [licence](https://github.com/Mauker1/B3_Print_Scheduler/blob/main/LICENSE).

## Which toolhead it uses

A gcode file numbers its filaments by slicer slot. Your printer numbers its hardware by
toolhead. They are not the same thing, and there is no sensible default: left alone, a
printer sends slot 0 to toolhead 0, which on a four toolhead machine is right only by luck.

So the scheduler chooses, unless you do. Each slot goes to a toolhead loaded with the material
that slot needs, and the page shows the choice before you commit to it, as a toolhead picked
beside each slot. A file using several slots gets several toolheads, one each. If nothing loaded
has the right material for a slot, or two slots want a material only one toolhead holds, the
scheduler has no map to offer and says what is loaded instead; you can still choose one
yourself.

Colour decides between toolheads of the same material, and it does so by nearness rather than
by exact match, the same way the slicer does when you press *Upload and print*. A colour one
digit out is a typo, not a different filament, and it should still find its spool. When the
nearest is not the same, the page says so and prints anyway, showing both values, because
knowing that #5343B7 went to a toolhead holding #5E43B7 is a different fact from knowing that
purple went to navy.

The scheduler never trades material away for colour. If nothing loaded has the right material for
a slot, it offers no map at all.

On a printer that does not report what each toolhead holds, there is no choice to make: the page
lists the file's slots without naming toolheads, and the file's own tool numbering runs as it was
sliced.

The mapping is chosen as a whole rather than a slot at a time. Taking each slot's own best
toolhead in turn is the obvious approach and it is wrong: slot 0 can take the toolhead slot 1
needed far more, when slot 0 had an almost as good second choice. What is minimised is the
total across every slot.

### Choosing the toolheads yourself

Each slot's toolhead is a list on the form, offering every toolhead with what it holds. Change any
one of them and the whole map becomes yours, starting from what the scheduler had chosen: the
scheduler never fills in the rest around your choice, because it would quietly rearrange the other
slots to suit it. **Back to automatic** undoes it. The row then says *toolheads chosen by you*, and
**Edit** and **Schedule another like this** carry your map as they carry levelling and timelapse.

Two things the scheduler would never choose, you may:

- **A toolhead holding a different material.** The printer's record of what is loaded can be
  wrong, and that is exactly when somebody needs to overrule it. The form asks first, per slot,
  naming both materials, and says the file's own temperatures will be used: it was sliced for the
  material it names, not for what is in the toolhead. The agreement is not carried into Edit or a
  copy; you give it again, like the promise about the bed.
- **Several slots on one toolhead.** They print from the same spool, so those colours come out the
  same, and the form says so.

A toolhead the printer reports as empty is shown and cannot be chosen.

### When the toolheads change before it starts

When you schedule a job, the map on screen is recorded with what each of its toolheads held at
that moment, whether you chose it or the scheduler did. When the job comes due, that record is
compared with what is loaded, and **the job starts only on the map you saw.** If any of its
toolheads now holds a different material or colour, is empty, or is gone, or the file now uses
different slots, the job is **held for you**, not started and not mapped again behind your back.
You can set a job at ten at night and change a spool at midnight; the job will ask in the morning
rather than guess.

Its row says exactly what changed, *T2 held PLA #E2DEDB for slot 0 and now holds PLA #FF8040*,
and offers the map the scheduler would choose with what is loaded now, with **Start it now with
this map**. The map you accept is checked again when you press it, and if a spool moved in the
seconds since the page drew it, nothing happens and the page says so. When nothing loaded will do,
it says that instead, and **Edit** lets you choose the toolheads yourself. Accepting a map answers
the question about the toolheads and not the one about the bed: if the printer still shows a
finished print, the job then asks about that, on the same row.

### Jobs scheduled before 0.5.0

Those chose their map again at the moment of starting and never showed it to anybody, so there is
no record to compare against. **On a printer that reports what is loaded, every waiting job from
before 0.5.0 is held as soon as 0.5.0 runs**, not when it comes due, so the question is on the
page tonight rather than at six in the morning. Its row offers the map it would start on, with
**This map is right**, which lets it stand at its own time, or **This map is right, start it now**
if its time has already gone. On a printer that does not report what is loaded there is no map to
confirm, and those jobs start exactly as they always did.

### Filament left on the spool

Where the printer can say how much filament is left on each spool, the page warns when a job needs
more from a toolhead than its spool has: beside the slot on the form, and on the job's row while it
waits. *T2 has about 32 g left, and this print needs about 40 g from it.* Two slots on one toolhead
are added together, because they take from the same spool.

It is a warning and nothing more. Nothing is refused or held because of it, and there is nothing
to tick. Running out is something a printer can recover from, by refilling from another spool or
by pausing for a new one, and if yours does either, that is what will happen; the scheduler does
not step in. A spool is only flagged when more is needed than is left, never when it is merely
close, because both numbers are estimates: the slicer's grams, and Spoolman's count of what was
used.

It needs two things from the printer, both read through Moonraker, so no other plugin is required:

- **Spoolman**, connected through Moonraker's own Spoolman integration, for how much is left;
- **which spool is in which toolhead**, from each tool macro's `spool_id` (`gcode_macro T0`,
  `T1` and so on, the setup Mainsail and Fluidd describe for printers with several tools), or
  failing that from AFC's lanes.

Without both, there is no warning and nothing else changes. A printer with a single toolhead and
only Spoolman is not covered yet. The reading is reused for 30 seconds, so a spool you have just
swapped can take that long to show.

### The nozzle it was sliced for

Since 0.8.0 the form and every job say which nozzle the file was sliced for, `0.4 mm`, and whether it
needs a high flow one. Where the printer reports what is fitted, each toolhead in the list says that
too, and gets a mark for whether it suits the file.

A Snapmaker U1 refuses a file sliced for another nozzle, but only when the print starts. So the
scheduler compares them with the U1's own rule and warns you while you can still do something:

- the size has to be the same on every toolhead the print uses;
- a filament sliced for high flow needs a high flow nozzle, and a high flow nozzle prints both kinds.

It never stops you from scheduling, because you may change the nozzle before the job is due. The
printer only knows what you tell it, so set the new nozzle on its screen: the warning goes away when
the printer reports it. The printer still has the last word when the print starts. A printer that
does not report its nozzles, as mainline Klipper does not, shows the file's size and compares
nothing.

## How long it will take

A slicer's estimate is how long the printing takes. It is not how long the job takes, because
before the first line of plastic your printer heats a bed, heats a nozzle, probes a mesh, picks up
a toolhead and purges. On the machine this was written against that is eight to ten minutes,
which made the old projection for a short print wrong by a factor of twenty three.

So the page adds it, and the number is your printer's, not anybody else's. It is read out of the
printer's own job history and re-read every time the page refreshes. A job says what it is made
of:

> Should finish between 6:03 and 6:10
> about 3m to 10m of setup, then 26s of printing

**Each job is measured against prints like itself.** Levelling costs about six and a half
minutes on the printer this was written against, so a job that asks for it and a job that does
not have nothing to learn from each other's timings. Where there are at least three prints of
the relevant kind, that job is projected from those; otherwise from everything. Which is why two
jobs scheduled on the same page can honestly carry very different numbers, and why each row says
what it asked the printer for.

Only prints this scheduler started carry that label, because the printer's history records what
ran and never what it was asked for. Prints you started by hand still count towards the general
figure. They simply cannot be sorted into one pile or the other.

**Why a range and not a time.** On the printer this was written against, setup time does not
have a middle. It arrives in two clusters, one around two or three minutes and one around ten,
and what decides which is not yet understood. A median between them is a value almost no print
is near: one such projection was six minutes out on a job that lasted five and a half. The range
around it contained the truth. So the page publishes what it actually knows, which is both ends.

When the prints it measured from agree, both ends read the same and it collapses back to one
time. A printer with a consistent start routine sees a single figure and a single clock time.

A printer that has not finished a print yet has nothing to measure at all. It gets the slicer
estimate alone, labelled *not counting the printer's setup*, rather than a number from somebody
else's machine.

The overlap warning is the one place that deliberately assumes the worst, using the slowest
setup the printer has managed. A warning about a collision that might not happen costs you a
glance; a collision nobody warned about costs a print.

That matters more than it sounds at six in the morning: two jobs an hour apart can still collide
once the setup time is counted, and a warning that only appears afterwards is not a warning.

## The rules it applies before starting anything

A scheduled job reaches exactly one outcome, and every outcome is recorded with a reason. Nothing
fails silently. The one thing that waits for as long as it takes is a job held for you to answer,
and the page says so on that job's own row. The rules are checked in the order below, and the order
is part of the design: lateness is checked before the printer is, so a job whose moment has passed
does not start however healthy the printer looks.

| What is true when the job comes due | What happens |
| --- | --- |
| Its time passed by more than the tolerance | **Cancelled**: missed. This is also what a job that came due while the printer was off meets on the way back up |
| The filename cannot be passed to the printer | **Cancelled**, naming the character and why |
| Moonraker did not answer | **Retried**, every attempt recorded, until the tolerance runs out |
| Klipper is still starting up | **Retried**, same budget |
| Klipper is shut down or in error | **Cancelled**, with Klipper's own message. It will not fix itself, and waiting would only replace the real reason with "missed" |
| A print is running or paused | **Cancelled**, naming the file it was busy with. It does not wait |
| The printer shows a print that finished or was cancelled and has not been dismissed | **Held for you**, whenever that print ended. It waits on its own row until you say the bed is clear; see [The bed](#the-bed) |
| The print reports an error | **Cancelled**, with the printer's message |
| Something other than a print is running | **Retried**: a calibration started by hand is a matter of minutes |
| The file is no longer on the printer | **Cancelled** |
| The job was scheduled before maps were recorded, on a printer with a map to make | **Held for you**, offering the map it would start on; see [Jobs scheduled before 0.5.0](#jobs-scheduled-before-050) |
| Its toolheads no longer hold what they held when its map was seen | **Held for you**, saying what changed and offering a map that works now; see [When the toolheads change before it starts](#when-the-toolheads-change-before-it-starts) |
| Another scheduled job started in the same tick | **Cancelled** as busy. At most one job starts per tick |
| The file's metadata cannot be read at the moment of the start, on a Snapmaker U1 | **Cancelled**: without it the printer would prepare no toolhead; see [What the start tells a Snapmaker U1](#what-the-start-tells-a-snapmaker-u1) |
| The printer cannot be asked which start command it takes, at the moment of the start | **Cancelled**: guessing the plain start would, on a U1, run with the last print's toolhead map |
| The printer refused the start | **Cancelled**, carrying the printer's own refusal verbatim (Moonraker's traceback is left out) |
| The printer accepted the start and then did not run it | **Cancelled**: the start did not take |
| None of the above | **Started**, once the printer is seen to act on it |
| You cancelled it | **Cancelled**, recorded as your decision rather than as a refusal |

Until 0.5.0 a job whose material nothing held was cancelled, as *no toolhead for the material*.
It is held instead now, so that reason is no longer given, and a row settled with it before then
still reads as it did.

Four of those deserve saying out loud.

**A job never starts over a print the printer still shows.** It is held and asks you, because the
scheduler cannot see the bed, and not starting a print is always better than starting one onto a
part.

**A busy printer is never waited for.** If a print is running when your job comes due, the job is
cancelled there and then. Starting a print hours late, unattended, is a surprise that moves a hot
nozzle.

**A job whose time has passed does not start.** Powering the printer on should never begin a print
from last Tuesday.

**Waiting is only for things that fix themselves.** An unreachable Moonraker and a Klipper still
booting get the retry budget. A Klipper that has shut down does not, because the tolerance would
expire and the recorded reason would be "missed" when the truth was an MCU error.

## What the start tells a Snapmaker U1

A U1 starts a scheduled job with its own start command, the one its screen ends in, and with the
same parameters the screen sends: the toolhead map, the job's levelling and timelapse choices,
and the slicer's parameters read from the file (the filament each slot uses, the nozzle it was
sliced for, the materials, the flow ratios, the slicer's name and version). The slicer's
parameters are copied from the file's metadata exactly as Snapmaker's own Moonraker writes them
for the screen and for SNorca, never made up or adjusted.

They matter because the U1 works out which toolheads a print uses from the filament each slot
uses, and prepares only those: it loads filament waiting at the side feeder into the toolhead,
checks the toolhead, preheats it, pre-extrudes, runs the flow calibration, and unloads at the end
if you asked for that. Until 0.7.2 the scheduler did not send them, so a toolhead whose filament
waited at the feeder was not loaded, and the print either stopped with a runout error or
printed in the air.

The U1 also uses them to check the file against the machine: a file sliced for another nozzle
diameter or nozzle type, or a material the printer does not allow on the nozzle fitted, is
refused at the start, and the job is cancelled with the printer's own message, as the screen
would refuse it.

The metadata is read again at the moment of the start. If it cannot be read then, the job is
cancelled rather than started without it. A printer without the U1's start command, such as a
mainline Klipper machine, is started with Moonraker's plain start and is sent none of this.

## Started means the printer was seen to act on it

Telling the printer to start and being told "ok" is not the same as the print running. A job
sits in **starting** until the printer is actually seen to have taken it, either as an entry in
its own job history or as the file it is running right now. Only then does it become
**started**. If a minute passes with no sign of it, the job is cancelled and says so, rather
than sitting there claiming a success nobody would question until morning.

## Did the print work?

That question belongs to the printer, and the page answers it by asking the printer rather than
by keeping its own opinion. A started job records the printer's own id for the print, and the
outcome shown beside it, completed or cancelled or whatever the printer calls it, is read from
the printer's job history when you look. So the row tells you two things with two owners: what
the scheduler did, and what the printer says became of it.

The scheduler never watches a print to its end. That is fifteen hours of polling to duplicate a
record the printer already keeps, and it would mean reporting on a power cut the scheduler had
nothing to do with. If the printer no longer remembers the print, the row says so.

## Filenames the printer cannot take

Two characters are refused, when you schedule the job rather than when it runs:

- **`#`**, because the printer's gcode parser treats it as the start of a comment and the name
  would be truncated.
- **`"`**, because the name is passed as a quoted parameter and a double quote would end it early.

Spaces are fine, and so are Chinese filenames; both were checked against the printer rather than
assumed.

## The bed

The scheduler cannot see the bed. Whoever schedules a job promises it will be clear, and the page
asks you to say so. What the scheduler adds on top is one rule, and it errs on the side of not
printing.

A printer that shows a finished or cancelled print may well have something on it, because clearing
the bed and dismissing the print are the same habit. So **a job never starts while the printer
shows one.** When it comes due and the printer still shows a finished or cancelled print, the job is
held, not started and not cancelled, however long ago that print ended and whether or not it was
showing when you scheduled. The promise you gave on the form was about a moment that had not come
yet, and a printer still showing a print at that moment is evidence against it.

This is a change from before 0.4.0, when a print already showing as you scheduled was taken to be
covered by your promise. That rule existed only because a finished print never clears itself, and
refusing on it could stop the scheduler until somebody walked over to the printer. There is now a
way out from the page, so the scheduler asks instead of taking the promise on trust. **Some prints
that used to start will now wait for you, on purpose.** The habit that avoids it is dismissing the
print, on the printer or on the page, when you take the part off.

Nothing here detects a part, a skirt, a purge blob or a tool left on the plate.

### When you schedule

If the printer shows a finished print when you schedule, the form says so, beside the promise
about the bed, with a button: **I've cleared the bed**. Pressing it dismisses the print on the
printer the way Mainsail's Clear button does, so the job will not be held when it comes due.

The command behind that button also stops a print that is running, so it is guarded more carefully
than anything else the page does. It is only offered for a finished or cancelled print on a printer
that is ready. When you press it, the plugin asks the printer again, right then, rather than trusting
what the page showed, because the page can be a few seconds out of date and a print somebody has
just started from the touchscreen must not be the thing it stops. If the answer has changed,
nothing is sent and the page says why. Checking and sending happen under the same lock the
scheduler holds while it starts prints, so it cannot start one in between either. A print that
ended in an error is never offered: that one deserves somebody walking over to the printer.

### When a job is held

Its row says why: **Waiting for you: the printer still shows a finished print**, with **I've
cleared the bed, start it now**. Pressing that starts the job there and then, however late it is,
because you asked. Every other check still applies, afresh:

- if something would pass by itself, such as another print running, the printer not answering or
  Klipper not ready, **nothing starts, the job stays held**, and the page says why so you can try
  again;
- if something never will, such as the file having gone, the job is cancelled with that reason,
  exactly as it would be at a normal start;
- if its toolheads no longer hold what they did when its map was seen, the job is held again, for
  that, with the question on the row: one question at a time.

**Dismissing the print on the printer's own screen does not start a held job.** Somebody dismissing
a print in the evening is not asking for the morning's job to begin while they load something else.
The row keeps saying why the job did not start, and when, and offers **The bed is clear, start it
now** instead. Cancelling works as it always has.

A job held for the bed is not the same as the jobs held after a long silence, and the two are
answered separately: confirming the schedule after a silence never starts a job that is waiting
for the bed.

## Time

Times are stored as an absolute instant, never as a wall clock plus a guess about which zone it
belongs to. Your browser resolves the time you pick using its own timezone, so a printer set to UTC
and a person set to something else still agree. The page shows the printer's own clock beside your
own, so a skew is visible rather than silent.

This matters more than it sounds. The printer this was written against runs on UTC.

## The list of settled jobs

A job that has run or been cancelled stays in the list so you can see what happened. Each one
can be removed, and the whole settled list can be cleared in two clicks, the second of which
says how many will go.

Clearing means clearing what has **settled**. Nothing you have scheduled is ever removed by it,
whatever else is going on, because a list of promises about the future is the one thing this
page must not quietly forget.

The list also trims itself to the newest few, so it does not grow forever without anyone
clicking anything. How many it keeps is a setting.

What goes is our record of what the scheduler decided. The printer's own history of what it
printed is untouched, and was always the authority on that.

## Settings

**Minutes a job may start late** (default 5). This is a retry budget, not permission to start late.
A tick is not instantaneous, Moonraker can be briefly unreachable while the printer comes up, and
Klipper can sit in startup for a few seconds. All three are worth another try or two. A printer that
is busy is never waited for, whatever this is set to.

A value this plugin cannot use, such as a negative number or a word where a number belongs,
falls back to the default rather than stopping anything. It does not do so silently: the page
says which setting was ignored, what it was set to, and what is being used instead, and the
same is recorded once in the log. Fix the setting and the warning goes away on its own, without
restarting anything.

Zero is allowed and means exactly what it says: no lateness at all is tolerated. Because the
scheduler looks at the schedule every twenty seconds rather than continuously, a job is almost
never seen at the precise second it is due, so zero cancels nearly every job as missed. It is a
real setting rather than a mistake, and it is the quickest way to see what a missed job looks
like, but it is not a way to make prints start punctually. A negative number is not an answer to
anything and reads as the default.

**Finished jobs to keep** (default 25). The settled list is trimmed to this many, newest first,
whenever the schedule changes. Jobs that have not run yet are never trimmed. Zero keeps nothing
once a job has settled. It only changes how many rows you see: the scheduler keeps enough
history of its own to tell a levelled print's setup time from an unlevelled one whatever this is
set to.

**Language** (default `en`). Which language this plugin's page starts in: `en` for English,
`pt-BR` for Brazilian Portuguese. It is the starting point for everybody who opens the page, and
anybody reading it can choose differently for their own browser without changing this. A tag
nothing on the printer can serve falls back to English and says so, the same way an unusable
number does.

## What is in your language, and what is not

**The page is.** Everything this plugin writes, including the reason a job did not run, is stored
as a key rather than as a sentence and made into words when somebody reads it. So a job that was
cancelled last week reads in whichever language you are reading today, and a reason we reword in a
later version reaches the rows that settled before it.

**The printer's own words are not.** Klipper's state, Moonraker's refusal, your filenames: those
pass through exactly as the machine said them. Translating a machine's message makes it
impossible to search for and useless in a bug report, which is the opposite of what a message like
that is for.

**The log is not.** It is always English. A log is read by whoever is debugging, who is often not
the person who owns the printer, and a Portuguese traceback in a bug report helps nobody.

**Bespok3d's own surfaces are not.** The plugin's tile, its install dialog, the labels and hints
on these settings: the platform has no way to offer a translation of any of them, so they are
English whatever this is set to. That is a limit of the platform rather than a decision here, and
it is the one place where the product is only partly in your language.

**Choosing for yourself.** When the plugin ships more than one language, the page carries a small
picker beside its title. It remembers your choice in that browser alone, on that one printer, and
nothing about it is ever sent to the printer or to anybody else. Its first entry, *Follow the
printer*, gives up your choice again and goes back to the setting above, so a choice you made once
is never a thing you cannot undo. Clearing your browser's site data has the same effect.

**Another language** is a JSON file of the same keys next to the two that are there, under
`files/lib/print_scheduler/locale/`, and a pull request. Nothing else changes: the page finds
whatever is installed. A key nobody translated shows in English rather than as a gap, and a
translation with a typo in a placeholder falls back to English rather than stopping anything,
which is deliberate: a mistake in a sentence must never be able to stop a print from being
scheduled.

## Coming back after a long time away

The scheduler can stop running without you deciding that it should. The Bespok3d daemon
deactivates a plugin that breaks Klipper or Moonraker, so that your printer keeps working. A
printer gets switched off for a fortnight. The plugin gets uninstalled and the schedule outlives
it, for the reason in the next section.

In all of those it comes back holding prints nobody has looked at since, and starting one of
those unattended is the thing this plugin is most careful about. So if it was away for more than
a day, everything still waiting is held: the page says the scheduler was not running for a
while, and one button confirms that the schedule still says what you want. Nothing starts until
you press it.

A held job is not cancelled either, because letting it quietly expire would answer the question
for you. Once released it meets the ordinary rules again, so one whose moment has already gone
is then cancelled and tells you so.

An upgrade takes seconds, so it never triggers this, and neither does a fresh install.

## Uninstalling keeps your schedule, and starts nothing

While the plugin is uninstalled, nothing it scheduled can start. The scheduler goes with the
plugin, and nothing else on the printer knows about the schedule.

What uninstalling does not do is delete the schedule. It lives in a data directory, which the
Bespok3d daemon keeps across an uninstall on purpose, so that a plugin cannot throw away your
data. Reinstall, and the schedule is back:

- if the plugin was gone for more than a day, everything still waiting is held until you confirm
  it, as described above, and nothing starts until you do;
- if it was gone for less than that, a job whose time passed while it was gone, by more than the
  tolerance in the settings, is cancelled as missed and says so, and a job whose time is still
  ahead starts at that time.

If you want a scheduled print gone for good, cancel it in the plugin before uninstalling.

## Reaching the page from Mainsail's sidebar

The plugin's own tile in the Bespok3d app links to the page, and `/print-scheduler/` works in any
browser on the printer's address. If you use **Mainsail**, you can also give it an entry in
Mainsail's own sidebar, next to Status and History.

**Mainsail only.** Fluidd has no equivalent: adding a side tab is its issue #472, open, with no
implementation yet. A Fluidd user reaches the page by its address or from the Bespok3d app.

**This plugin will not create that entry for you, deliberately.** Mainsail keeps its custom
navigation in one file, `navi.json`, in a `.theme` folder inside your printer's config directory.
That file is yours. A plugin writing to it would overwrite entries you added, fight any other
plugin that wanted one, and leave its own line behind after being uninstalled. So it is a snippet
to paste rather than something that happens to you.

Create or edit `.theme/navi.json` in your config directory:

```json
[
  {
    "title": "Print Scheduler",
    "href": "/print-scheduler/",
    "target": "_self",
    "position": 45,
    "icon": "M12,20A8,8 0 0,0 20,12A8,8 0 0,0 12,4A8,8 0 0,0 4,12A8,8 0 0,0 12,20M12,2A10,10 0 0,1 22,12A10,10 0 0,1 12,22C6.47,22 2,17.5 2,12A10,10 0 0,1 12,2M12.5,7V12.25L17,14.92L16.25,16.15L11,13V7H12.5Z"
  }
]
```

**If you already have a `navi.json`, add this object to the array you have.** Replacing the file
loses whatever was in it.

`position` decides where the entry sits. Mainsail's own items occupy 10 to 90, so 45 puts this
one in the middle of them; move it up or down to taste. The `icon` is SVG path data, and this one
is a clock.

**One thing to expect.** With `"target": "_self"` the link leaves Mainsail, so Mainsail's sidebar
goes with it and the browser's back button brings it back. That is not a fault in the entry: the
scheduler is a separate page rather than a view inside Mainsail, which is the same reason it needs
no Mainsail version to work. If you would rather keep Mainsail where it is, use
`"target": "_blank"` and the page opens in a new tab instead.

## Using the schedule from other interfaces

Since 0.8.0 the plugin adds a small component to Moonraker, `scheduled_prints`, so an interface that
is already connected can work with the schedule through Moonraker, without opening this page. It carries no
rules of its own: every request goes to the scheduler, which accepts or refuses it exactly as it does
for the page.

| Request | What it does |
| --- | --- |
| `GET /server/scheduled_prints/status` | Whether the scheduler is running, and its version |
| `GET /server/scheduled_prints/list` | The schedule, and how long this printer takes to get ready |
| `GET /server/scheduled_prints/printer` | The printer's state, and whether it offers levelling and timelapse per job |
| `GET /server/scheduled_prints/file?filename=` | What a file needs, and the toolheads the scheduler would pick |
| `GET /server/scheduled_prints/wording?language=` | Every sentence about the schedule, in the language asked for or the closest one there is |
| `POST /server/scheduled_prints/add` | Add a job |
| `POST /server/scheduled_prints/update` | Replace a waiting job, named by `job_id` |
| `POST /server/scheduled_prints/cancel` | Cancel a job, named by `job_id` |

The same requests work over Moonraker's websocket, as `server.scheduled_prints.list` and so on. A
client there is sent `notify_scheduled_prints_changed` when the schedule changes, with nothing in it:
read the list again.

`add`, `update` and `cancel` answer with `job` and `refused`, one of them empty. A refusal has a
`message` in English, and a `key` with its `values` for saying it in another language. `start_at` is
in seconds since the epoch, and `bed_acknowledged` is the promise that the bed will be clear, so set
it only when a person has made that promise.

While the scheduler is not running, every request but `status` answers with the error 502.

Two things are left to the page on purpose: starting a held job, and accepting its toolheads. Either
can start a print at once, and the page is where everything about the job is on screen.

## What has been tested, and where

Everything here is exercised against a Snapmaker U1, which is the machine it was written on, and
every printer specific thing it does is asked for rather than assumed: whether the printer offers
the parameterised start command, what each toolhead has loaded, and which filenames its gcode
parser can take. A printer that answers no to all three gets Moonraker's own print start, no
toolhead map, no preference toggles, and no filename refusals it does not need.

The slicer's parameters a U1 start carries since 0.7.2 were checked against Snapmaker's own code
for firmware 2.2.0: for the same sliced file, the scheduler's start command and the one
Snapmaker's Moonraker builds for the screen carry the same parameters, written the same way. See
[What the start tells a Snapmaker U1](#what-the-start-tells-a-snapmaker-u1).

That path has now run on a second machine, an Ender 2 Pro Max on mainline Klipper and Moonraker,
end to end: a job was scheduled, it started on time through Moonraker's own print start, the
scheduler saw the printer take it, and the outcome came back from that printer's history. No
toolhead was chosen and no preferences were offered, both correctly, because that machine reports
neither.

One thing there is still only tested on a Snapmaker U1: **installing the package**. The service
was run directly against that printer rather than installed on it, since Bespok3d does not run
there. The install classes are mapped to real paths by each printer's own adapter, so a second
adapter remains a thing this plugin has never met.

Since 0.8.1 the plugin also installs without Bespok3d, from its repository
(https://github.com/Mauker1/B3_Print_Scheduler, `standalone/README.md`). That was tested against a
real Moonraker on a computer, not yet on a printer. The tests run on Python 3.9 and 3.11.

The Moonraker component of 0.8.0 was run inside Snapmaker's own Moonraker from firmware 2.2.0, on a
computer rather than a printer: jobs were added, changed, refused and cancelled over its websocket,
and every change was announced.

## What it does not do yet

- **Recurring schedules.** One-shot jobs only.
