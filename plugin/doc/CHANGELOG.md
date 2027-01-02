<!--
SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
SPDX-License-Identifier: AGPL-3.0-or-later
-->

# Changelog

## 0.8.1

- **It installs without Bespok3d too**, on a Klipper printer that runs on a Raspberry Pi or similar,
  and on a Snapmaker U1. On a Klipper printer it is a `git clone` and one command, and updates come
  through Fluidd's or Mainsail's update page. The steps are in the repository's
  `standalone/README.md`. If you use Bespok3d, nothing changes: keep installing from the app.
- **It runs on Python 3.9**, which Raspberry Pi OS Bullseye and some printers still have. It needed
  3.10 before, and did not start on an older one.
- **The nozzle warning is there in more of the places it should be.** A new toolhead map offered to a
  waiting job says so before you accept it, a job scheduled while the printer could not say what was
  loaded is checked too, and the form notices when you change the nozzle while a file is chosen, and
  keeps to the newest answer when the printer is slow to give one.
- **The nozzle warning no longer names a size the file does not give.** A file can ask for high flow
  without saying a size, and the page then named the fitted nozzle's. The mark beside the toolhead,
  which was missing for such a file, is there now.
- **Fluidd and other clients of Moonraker are told of a change more reliably.** An announcement that
  does not get through is tried again, and so is one that was held back because saving the schedule
  failed. Before, such a client showed the old schedule until the next change.
- **A cut off answer about the nozzles no longer keeps the schedule from loading.**

## 0.8.0

- **The schedule is available through Moonraker.** Fluidd, Mainsail and anything else connected to
  Moonraker can now read the schedule, add a job, change it and cancel it, over the connection and
  the login they already have, and are told when it changes. Nothing new appears on screen from
  this alone: it is what a scheduler card inside Fluidd needs, and that card comes separately.
- **Every rule still applies.** Moonraker only passes the request on. The scheduler decides, so a
  job added this way is refused for the same reasons, bed promise included, as one added on the
  page. Starting a held job and accepting its toolheads stay on the page.
- **The nozzle a file was sliced for is shown**, on the form and on every job, and compared with the
  ones fitted where the printer says what they are, as a Snapmaker U1 does. A file for another size,
  or one that needs high flow on a toolhead that does not have it, says so while you are scheduling
  it. Until now the first you heard of it was the printer refusing the print when it was due. It is
  a warning and not a refusal, because you may change the nozzle first, and it goes away once you
  have. A job scheduled before this version does not know its nozzle until you edit it.
- **Installing now restarts Moonraker** as well as the web server, so install it between prints.
  An update to this version asks you to agree to two new permissions for the same reason.

## 0.7.2

- **A scheduled print on a Snapmaker U1 loads its filament first, as a print started from the
  screen does.** A job on a toolhead whose filament was waiting at the side feeder, not yet in
  the toolhead, started without loading it, and then stopped with a runout error or printed in
  the air. The U1 prepares only the toolheads it knows a print uses, and it learns that from the
  slicer's parameters, which the screen and SNorca send with the start and the scheduler did not.
  It now sends the same ones, copied from the file exactly as Snapmaker's own Moonraker writes
  them, so the autoload, the toolhead check, the preheat, the pre-extrude, the flow calibration
  and the unload at the end all happen as they do for a print started at the printer.
- **The printer checks a scheduled file against its nozzles again.** With the same parameters, a
  file sliced for another nozzle diameter or type, or a material not allowed on the nozzle
  fitted, is refused at the start and the job is cancelled with the printer's own message,
  rather than started.
- **A start whose file cannot be read is cancelled, not sent.** The file's details are read again
  at the moment of the start; if the printer cannot give them then, the job is cancelled and says
  why, because starting without them is the defect above.
- **A start that cannot tell which printer it is talking to is cancelled, not sent the plain way.**
  If the printer cannot be asked whether it takes the U1's own start command at the moment of
  the start, the job is cancelled with the reason. Before, it fell back to the plain start, which
  on a U1 would have run with the last print's toolhead map and none of the preparation above.
- **A refusal reads as the printer's own words.** When the printer refuses a start or a dismiss,
  the job's row now shows its message, such as a nozzle diameter mismatch, and no longer
  Moonraker's whole error answer with its traceback, which filled the page.
  The same goes for a refusal of the reads the start makes first, such as the file's details. A
  refusal with no readable words, empty or cut short, is cancelled with the HTTP status instead.
- **The store's description says what the scheduler does**: levelling and timelapse per job,
  toolheads matched or chosen, the finish time before you save, and the page's two languages.

## 0.7.1

- **A finish that lands within one minute is said as one time.** 0.7.0 started saying finish times
  to the minute, and on a printer whose setup varies by less than a minute both ends of the range
  read the same: "Should finish between 18:16 and 18:16". It now says "Should finish around 18:16".

## 0.7.0

A new page: the same scheduler, laid out so the answer to "what happens next, and does anything
need me?" is the first thing on screen.

- **Out of the experiment channel, into testing.** The scheduler is a public beta from this
  version: proven on hardware and ready for anyone to try, with features and the page still free
  to change as reports come in.
- **A header that answers at a glance.** The printer's state as a coloured badge (ready,
  printing, paused, bed to clear, not answering), and the next job with its day and time, so a
  quick look tells you whether six in the morning is going to happen.
- **Jobs that need you come first.** A job held for the bed, for its toolhead map, or after the
  scheduler was away now waits in a **Waiting for you** card at the top, with the button that
  answers it, rather than somewhere down the list. The card is only there while something is
  waiting.
- **The form as numbered steps**: the file, its toolheads, when, the printer's own settings, and
  your word on the bed. Each step fills in as it is done, and the ticks beside the button show
  what it is still waiting for. Steps a printer has nothing for, such as toolheads on a single
  extruder machine, are not shown.
- **The finish time before you save.** As soon as there is a file and a time, the form says when
  it should finish, from the same measured setup times the job's row uses once it is saved.
- **An overlap said before you save, both ways round.** If the time you picked falls while an
  earlier job is still printing, or this print would still be running when a later one is due,
  the form says which job, so you can move it before anything is cancelled as busy. It is a
  warning only: the scheduler still decides at start time, as before.
- **Quick picks under the time field**: tomorrow at 06:00 or 08:00, and tonight at 22:00 while that
  is still ahead. Each one only fills in the field, so the time is there to check before you save.
- **Jobs as cards.** The start time large on each card, levelling, timelapse and toolheads chosen by
  you as tags, and the finish as clock times rather than a full date with seconds. Settled jobs say
  what became of them with a coloured label, and fold away on a phone.
- **The look of the other Bespok3d pages**, light and dark, with the file's thumbnail, print time,
  measured setup, bed temperature and layer count as tiles under the file list.
- **Dates in the page's language.** A page read in Portuguese on a browser set to English used to
  name the days and months in English. Dates and times now follow the language the page is read
  in, and a browser already set to that language keeps its own conventions, such as a 24 hour clock.

Nothing about when a job starts, or when it is refused, changed.

## 0.6.2

- **Print Scheduler is in the Bespok3d catalog again.** It left the catalog while the app could
  trust only the project's own key, and it comes back the way a plugin from an outside publisher
  now joins: as a catalog entry signed with its publisher's key, which is published where the app
  looks it up. Nothing in the plugin itself changed.

## 0.6.1

- **A map offered on a held row now says when its spool is short**, before you accept it. A job
  waiting for its map to be confirmed, or held because a spool changed, offered the scheduler's
  map without checking how much was left on it, so it could put a long print onto a nearly empty
  spool with nothing on screen to say so.
- **Confirming a map records the grams each slot needs**, so a job scheduled before 0.6.0 warns
  about its spools from then on, like one scheduled today.

## 0.6.0

A warning when a spool has less left on it than a job needs.

- **On the form and on the waiting row.** Where the printer can say how much is left, a slot whose
  toolhead has less than the file needs says so: *T2 has about 32 g left, and this print needs
  about 40 g from it.* Two slots on one toolhead are added together. It follows the toolhead you
  pick, and the row follows the map the job will start on.
- **A warning only.** Nothing is refused or held because of it. If the printer refills or pauses
  for a new spool, that is what happens.
- **No new dependency.** It reads Spoolman through Moonraker, and which spool is in which toolhead
  from the tool macros' `spool_id`, the setup Mainsail and Fluidd describe, or from AFC's lanes. A
  printer without them sees no warning and nothing else changes, and is never asked for what it
  does not have.
- Jobs scheduled before 0.6.0 did not record the grams each slot needs, so their rows never show
  the warning.

## 0.5.1

- **Saving empties the form.** After scheduling or editing a job, the file stayed chosen with its
  details on screen, and once those details included a toolhead to pick for each slot it looked
  as if the job were still being edited. The form now starts fresh after every save. "Schedule
  another like this" on the job's row is the way back to the same file.

## 0.5.0

Choose the toolheads yourself, and a job now starts only on a map somebody saw.

- **A toolhead to choose beside every slot.** The form offers every toolhead with what it holds,
  with the scheduler's choice already picked. Change any one and the whole map is yours; **Back to
  automatic** undoes it. Edit and "Schedule another like this" carry it, and the row says
  "toolheads chosen by you".
- **A different material, if you say so.** Putting a slot on a toolhead that holds another material
  asks first, per slot, naming both, and says the file's own temperatures will be used. For when
  the printer's record of what is loaded is wrong.
- **Several slots on one toolhead**, for two of the file's colours from the same spool. The form
  says they will come out the same.
- **A file the scheduler cannot map can now be scheduled**, by choosing its toolheads yourself.
- **A job whose toolheads changed since it was scheduled is held, not started.** What each
  toolhead held is recorded when you schedule, and compared when the job comes due. If a spool was
  swapped, emptied or recoloured, the row says exactly what changed and offers the map that works
  now, with **Start it now with this map**. **This replaces two behaviours**: a job whose material
  had left the machine used to be cancelled, and a job whose spools had moved used to be mapped
  again without asking. Neither happens now without you.
- **Jobs scheduled before 0.5.0 are held as soon as it runs**, on a printer that reports what is
  loaded, because nobody ever saw the map they would start on. Each row offers it, with **This map
  is right**. On a printer that does not report what is loaded, nothing changes for them.
- **Downgrading keeps the schedule.** A job held for one of the new reasons is stored so that 0.4.1
  reads it as held for the nearest reason it knows, rather than setting the whole schedule aside as
  unreadable, which is what 0.4.1 does with a reason it has never seen.

## 0.4.1

- **A held job no longer claims a start and a finish it will not make.** Its row said "Starts" at
  its scheduled time and projected a finish from it, both untrue once the job is waiting for you:
  it starts when you answer. It now says when it was due and that it is held, and shows no finish
  until it has started.
- **A held job no longer takes part in the warning about jobs running into each other**, on either
  side. Its finish was being worked out from a start that was not going to happen.

## 0.4.0

A job no longer starts while the printer still shows a finished print. It waits for you.

- **Held, not started, whenever that print ended.** Until now a print that was already showing when
  you scheduled was taken to be covered by your promise that the bed would be clear, and the job
  started anyway. Now the job is held on its own row until you say the bed is clear. **Some prints
  that used to start will now wait for you, on purpose**: it is better not to start a print than to
  start one onto a part.
- **"I've cleared the bed, start it now", on the job itself.** It starts the job there and then,
  however late. If something would pass by itself, another print running or the printer not
  answering, nothing starts and the job keeps waiting, with the reason on screen. If something
  never will, the file gone or the material not loaded, the job is cancelled with that reason.
- **Dismissing on the printer's screen does not start a held job**, so nothing begins while you are
  standing at the printer doing something else. The row keeps saying why the job did not start.
- **The button to clear a finished print moved into the form**, beside the promise about the bed,
  where the question is being asked. It is no longer at the top of the page.

## 0.3.0

Clear a finished print without walking over to the printer.

- **"I've cleared the bed", beside the line that says the bed is presumed occupied.** When a print
  has finished or been cancelled and not been dismissed, the page now offers the way out as well as
  naming the problem. It clears the print on the printer, as Mainsail's own Clear button does.
- **It asks the printer again before it does anything.** The command behind it would stop a print
  that is running, so the page's copy of the state is never trusted: the printer is asked when you
  press the button, and if a print has started since, nothing is sent and the page tells you why.
  A print that ended in an error is never offered.
- **Two actions refused anything but JSON only by accident, and now refuse it by design.**
  Clearing the settled list and releasing the jobs held after a long silence both accepted a plain
  text request, which is the kind another website can send through your browser without it asking
  first. Every action is now checked in one place, and every one is tested, so one added later
  cannot forget.

## 0.2.1

Two things the first people to read it in Portuguese asked for.

- **The printer's line says what it is.** "Idle and ready. A job may start up to 2 minutes late."
  now begins with "Printer status:", because a sentence at the top of a page with nothing
  introducing it leaves you working out what it is about.
- **The language picker moved to the foot of the page**, beside the version. It is a control
  somebody uses once, and beside the title it was competing with the thing they came to do.

## 0.2.0

The page speaks Portuguese, and says which language it is written in.

- **Brazilian Portuguese**, alongside English. Set the language in the plugin's settings, and
  anyone reading the page can choose a different one for their own browser without changing what
  the printer serves everybody else.
- **The reason a job did not run is no longer stored as a sentence.** It is kept as what happened
  plus the details, and made into words when you read it, so a job that settled last week reads in
  the language you are reading today and a reason reworded in a later version reaches the rows that
  settled before it.
- **The page declares its language to a screen reader**, which it never did: it always claimed to
  be English. That one attribute decides how every word on it is pronounced.
- **The title finally says what the page is for.** A line under it, in your language, where there
  was nothing before.
- The printer's own words, your filenames, and the log stay exactly as they were. Bespok3d's own
  tile, install dialog and setting labels stay English, because the platform has no way to
  translate them.

## 0.1.21

First public release.

Everything before this was built and tested privately, so there is no earlier version anybody
could have upgraded from. What the plugin does is in the README rather than repeated here.
