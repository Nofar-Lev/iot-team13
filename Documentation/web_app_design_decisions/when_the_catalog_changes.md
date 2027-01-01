# When something is taken out of the catalog

The catalog (`web_app/iot-team-13/data/widget_catalog.json`) says what a display can be made
of: the kinds of widgets, the settings each kind has, and the background pictures. A
person's layout is saved on the server and outlives a change of the catalog. So every time
something is taken out of the catalog, or replaced, there are saved layouts that still name
it.

This page says what then happens to such a layout, what we decided, and why. Part of it is
code, and part of it is a rule for ourselves with no code behind it; each section says which.

**The one rule above all the others: a change of the catalog never costs a person their
layout, and never their data.**

## In short

| What changes in the catalog | What happens to a saved layout that still has it | Code or rule |
|---|---|---|
| A setting of a widget is taken out | The setting is dropped from the widgets; the widgets stay | Code |
| A setting is added | Every widget of that kind gets the setting's default value | Code |
| A background is taken out | A screen that used it gets another background, and keeps its widgets. The device deletes the picture | Code on the server; the device's part is decided, and not built yet |
| A background's picture is changed | It gets a new file name, and keeps its short name. Nothing happens to the layouts | Rule |
| **A kind of widget is taken out, or replaced by another** | **Decided case by case, with a migration written for that case** | **Rule. No code, on purpose** |
| (A kind of widget is gone and nobody migrated) | That widget alone is dropped; the rest of the layout stays | Code, as a safety net |
| Any change that touches what people entered | Backups at regular times, one more right before the change, and the change tried on copies first | Rule for a service with customers; today the tests exist and the backups do not |

What every case has in common: a layout that the server had to change is a new layout. It
gets the next revision number, so the device fetches it at its next heartbeat, and the editor
shows the same thing the device does.

## A background: the screen gets another one

**Decided on 1 January 2027.** When a background is taken out of the catalog, it is deleted
from the device too, always, and a screen that still used it is given another background:
one that no other screen of the layout uses, when there is one, as a new screen gets in the
editor; otherwise the catalog's first.

**Why it is simply switched.**

- **A picture is taken out for a reason:** there is a better one of it, or something is wrong
  with it. Nobody takes away a picture that people use for no reason. So there is nothing to
  be gained by keeping it alive for the screens that have it.
- **A background is decoration, not data.** Nothing a person entered is in it. The screen and
  all its widgets stay; the person sees another picture behind them, and can choose a
  different one in the app.
- **Keeping it "for as long as a screen uses it" was weighed, and not chosen.** The picture
  would then exist on the device and on the server and not in the catalog: the editor would
  have to go on showing a background that cannot be chosen, and the device would have to
  decide for itself which pictures to keep. With the switch there is one truth: the layout
  names only pictures of the catalog, and the device keeps exactly those.

**What it replaced.** Before this, a saved layout that named a background the catalog no
longer had was refused whole when the server started, and the layout the app starts with
took its place. Taking one picture out would have cost a person every screen. That was found
while this decision was being built.

**A picture that is changed** (a better version of the same background) is another case, and
has a rule of its own: the new picture gets a new file name, and the background keeps its
short name. The device fetches a picture once and keeps it; under the same file name it would
never learn that the picture is new.

## A kind of widget: case by case, and no data is lost

**Decided on 1 January 2027. There is no code for this, and that is the decision.**

If we ever take a kind of widget out of the catalog while at least one person has it on a
display, or replace it with a better one, we do not let a general rule deal with it. We
decide for that case what becomes of the widgets that exist, and we move them over
ourselves, so that nobody notices anything but the improvement.

**Why there is no general rule, as there is for backgrounds.** One background can stand in
for another: any of them does the job. One kind of widget cannot stand in for another. What
has to happen depends on the two kinds: which setting of the old one becomes which setting
of the new one, whether the new one fits in the same place and size, and what to do with a
setting that has no counterpart. That can only be written when both kinds are known. Code
written today for "any widget replaced by any other" would be a guess.

**What we hold ourselves to, when the time comes:**

1. **Nothing a person has is lost.** Every widget of the old kind, on every screen of every
   saved layout, ends up as a widget of the new kind, in its place, with its settings carried
   over as far as they have a meaning in the new kind.
2. **We do it, not the person.** A migration is a script of ours, written for this one
   change, tried first on copies of the saved layouts, and run once on the server before the
   old kind leaves the catalog.
3. **It is seamless.** The migrated layout gets a new revision, so the device fetches it and
   draws the new widget; the editor shows the same. Nobody has to put a widget back by hand.

**An example.** If the reminders widget were replaced by an upgraded one: the reminders
themselves are not in the widget. They are kept in the database
([reminders](reminders.md)), and the widget only shows them, so no reminder is touched by
the change at all. What the migration carries over is what the widget itself holds: on which
screen it is, where, how large, and its settings.

## Changing software that holds people's data

The rule for a kind of widget is one case of something wider. Whoever runs a service is
responsible for what people have put into it, and a change to the software must not put
that at risk. With people's data on it, a change of this kind would be made like this:

- **Backups at regular times,** of everything people have entered: the database and the
  saved layouts.
- **A backup right before the change,** so that the state just before it can be brought back
  whatever happens.
- **Thorough tests first:** the migration is run on copies of the real data, and its result
  is checked, before it is run on the real thing.

So even a mistake in a migration would not be the end of anybody's data: it would be put
right from the backup. The care is scaled to what is at stake. A background needs none of
this, because there is nothing in it to lose. A widget's place and settings, and above all
the reminders, are real data, and no risk is taken with them.

**What a change of the catalog can reach, and what it cannot.** The reminders are in the
database, and nothing about the catalog touches them: taking out or replacing a widget
changes the saved layout only. The same holds when a person takes the reminders widget off a
display in the editor, by mistake or on purpose: the reminders are kept apart from the
layout, so they are all still there, on the home page, and on the display again as soon as
the widget is put back. (A reminder itself is erased only when a person removes that
reminder.)

**What is there today, and what is not.** This is a course project with one display and no
customers. The tests are there: every case on this page has its own, and the whole suite is
run before a change is called done. A layout is written to a second file and swapped in, so
that a crash in the middle of a save never leaves half a layout. Backups at regular times
are not set up; with real customers that is the first thing that would be added, before any
migration was run.

## The safety net: a widget whose kind is gone

This is code, and it is **not** how a kind of widget is meant to leave the catalog.

If a saved layout still names a kind that the catalog no longer has, because a migration
missed it, or because an editor page had been open since before the change, the server drops
that one widget and keeps everything else: the screen, its background, and the widgets
around it. Without this the rules would refuse the whole layout.

So the order of defence is: the migration moves every widget over, and loses nothing; and if
something escapes it, the cost is that one widget, and never the person's layout.

## Where it is in the code

| What | Where |
|---|---|
| A saved layout is brought up to today's catalog when the server reads it: settings, backgrounds, and the safety net | `server/layout_updating.py` |
| The mended layout gets the next revision and is written back | `server/layout_store.py` |
| The same for a draft that an editor left | `server/draft_store.py` |
| The rules that every layout an editor sends is checked by | `server/layout_validation.py` |
| The tests: each case, and that the layout would be lost without the mending | `tests/test_layout_updating.py` |

A layout that an editor **sends** is not mended, with the one exception of the safety net:
there the rules answer, so that a page with a mistake hears of it.
