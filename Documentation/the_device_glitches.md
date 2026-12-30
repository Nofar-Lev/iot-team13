# Glitches on the device's screen: a problem and its investigation

**Status: open.** Nothing is solved yet, and no cause is proven. This document is written
as the investigation goes, and says at every point what is known, what is only suspected,
and what has not been checked.

## 1. The story in short

There are two problems that we set out to solve:

- **A. The backgrounds go missing.** The screens lose their background pictures and are a
  plain dark blue for a while.
- **B. The display glitches.** Suddenly, for a moment, the screen flickers like static.

While working on something else, the widgets' values, we read the text that the device
writes to the computer, and saw a third thing:

- **C. The device sometimes restarts by itself.**

**What was there before.** The missing backgrounds (A) were known before the widgets' values
were added to the device's program. Whether the glitches (B) and the restarts (C) were there
before is **not known.** In this investigation they were first seen on 30 December 2026, when
the device's text was read for another reason; whether they had been noticed earlier, we
cannot say.

**We suspect that the three are connected.** They may also be separate bugs. If they are, all
three are to be solved. So this document keeps them apart: what is seen of each, what is
known, and what the connection between them could be.

## 2. The three things

### A. The backgrounds go missing

Seen by watching the device for about half an hour on 30 December 2026:

- The backgrounds were at first seen **either all there or all gone.** Later the same day
  one screen had its picture (the first screen's, "calm sea") while the others were without.
- They **come back by themselves:** sometimes a few seconds after a glitch, sometimes much
  later, and sometimes with no glitch before it.
- After some glitches they **do not come back** for a while.
- Everything else on the screen is as it should be meanwhile: the clock, the widgets, the
  reminders.

### B. The display glitches

Once in a while, with nobody touching the device, the screen flickers for a moment and then
shows its content again.

One glitch was filmed, at 13:32:46 on the device's clock. The clip has 30 pictures a second;
these are eight of them:

![A glitch in eight frames: running, the clock stopped, the picture torn, fading, dark, being drawn again, back without values, the room sensor back](pictures/the_device_glitches/a_glitch_in_eight_frames.jpg)

| | What is on the screen | When |
|---|---|---|
| 1 | Everything runs | 13:32:44 |
| 2 | **The clock's seconds stand still at 46** | for about 3 seconds |
| 3 | **The picture tears:** a strip of it is shifted sideways | two pictures of the clip, 0.07 s |
| 4 | The screen fades | 0.4 s after the tear |
| 5 | Dark | for 0.4 s |
| 6 | The screen is drawn again, from the left | |
| 7 | The screen is back. The weather shows the cloud of "loading" and `--`, and the room shows `--` | 13:32:49 |
| 8 | The room sensor has its value again; the weather still waits | 13:32:51 |

What the eye sees as "static for half a second" is 3 to 5: the tear, the fade and the dark,
a little under a second together.

### C. The device restarts by itself

Found on 30 December at 13:04, in the device's text, while the widgets' values were being
checked. Nobody was looking for it, and it was not noted what the screen did at that moment.
The text, shortened:

```
[2] Sending: {"has":{"layout_revision":32, ...}}
  took 909 ms, clock set to 2026-12-30 13:04:29, layout revision 32 (have 32), next in 2.0 s
picture static/backgrounds/soft-hills.jpg -> -1
Picture static/backgrounds/soft-hills.jpg: could not be fetched
[voice] GET api/assistant -> 200 in 1146 ms

[3] Sending: {"has":{"layout_revision":32, ...}}
E (65183) task_wdt: Task watchdog got triggered. The following tasks/users did not reset the watchdog in time:
E (65183) task_wdt:  - IDLE0 (CPU 0)
E (65183) task_wdt: Tasks currently running:
E (65183) task_wdt: CPU 0: heartbeat
E (65183) task_wdt: CPU 1: IDLE1
E (65183) task_wdt: Aborting.

Rebooting...

===== Smart Screen: POC version =====
...
Drawing screen 1 of 4: background static/backgrounds/calm-sea.jpg, 4 widgets
  (the picture is not here yet: plain colour for now)
...
picture static/backgrounds/calm-sea.jpg -> -1
Picture static/backgrounds/calm-sea.jpg: could not be fetched
```

Line by line:

- **`task_wdt: Task watchdog got triggered`.** The chip has a safety timer, the watchdog. If
  one part of the program holds a processor core for more than five seconds without letting
  anything else run, the watchdog decides that the program is stuck and restarts the chip.
- **`CPU 0: heartbeat`.** The part that held the core was the task that sends the heartbeat
  to the server. The chip has two cores: the screen and the main loop run on core 1, and the
  requests to the server run in the background on core 0 (`voice_net.cpp`).
- **`picture ... -> -1`,** just before it, and again after the restart. A background picture
  could not be fetched. `-1` is the library's answer for "the connection could not be made".
- **65183** is the number of milliseconds since the start: this restart came 65 seconds
  after the start before it.

## 3. How the three may be connected

None of this is proven. For each connection: what speaks for it, and what would settle it.

| Connection | What speaks for it | What would settle it |
|---|---|---|
| **B is C: a glitch is what a restart looks like** | In the filmed glitch the program visibly starts again: the screen is drawn from the left, and the widgets are empty and then fill, as after any start (frames 6 to 8). The clock standing still for three seconds before it fits a watchdog, which waits five | The device's text of the moment of a glitch. It was not read yet for the filmed one. From the next version the program says after every start why it started (section 7) |
| **A follows C: a restart loses the backgrounds** | The pictures are kept in the device's working memory only (`device_program.md`), so a restart loses all of them at once, and they have to be fetched again. That would also be why they are "all gone" together | A restart in the text, and the screens without backgrounds right after it |
| **A without C: a picture that could not be fetched** | In the text, pictures fail to be fetched (`-1`). After a failure the program waits 30 seconds before it tries again; then the background appears with no glitch before it, which is what was seen | The text: a `-1`, and 30 seconds later the picture arriving |
| **A causes C: the way pictures are fetched leads to the restart** | In the text of 13:04 the restart comes right after a picture failed. See section 5 | Section 7: the change, and whether the restarts stop |
| **They are separate bugs** | Nothing so far. It cannot be excluded: one restart was read closely and one glitch was filmed, and they are not the same event | A glitch with no restart in the text; a restart with no picture being fetched near it; backgrounds that go with neither |

The program fetches the pictures one at a time, the first screen's first, and after a
failure it waits 30 seconds and tries the same one again. So there should be times with the
first screen's background and not the others. At first none was seen, which did not fit.
Later one was: only "calm sea" was there. In the device's text, too, "calm sea" is the only
picture that ever arrived.

## 4. What is known, and how

| What | How we know |
|---|---|
| The device restarted at 13:04. The watchdog did it, and the heartbeat's task was running on core 0 | The text in section 2 |
| A picture failed to be fetched shortly before that restart, and again right after it | The same text |
| The glitch of 13:32 looks, on the screen, like the program starting again | The clip, section 2 |
| Before that glitch the screen stood still for about three seconds | The clip: the clock's seconds stop |
| The picture tears for a moment, 0.4 seconds before the screen goes dark | The clip, frame 3. Why is not known. The watchdog writes several lines before the chip restarts, which takes about that long, so the tear may be the moment at which the watchdog stops the program; this was not checked |
| The backgrounds can be missing on all four screens at once | A second clip, eleven seconds long, swiping through the four screens. It says nothing about how often |
| The chip has memory for one secure (https) connection at a time. A second one at the same moment fails at once, with `-1` | Found when the Voice page was added, and written in `voice_net.h`. Since then every request waits for its turn before it goes out |
| **One request does not wait for its turn: the one that fetches a background picture** | We read every request in the program. The heartbeat, the Voice page's question, a recording, the layout, the reminders and the reports all take the turn first. `fetchPicture()` does not |
| The missing backgrounds (A) do not come from the widgets' values | They were known before those existed, and they fail the same with and without the widgets (section 8, step 2) |
| The widgets' own code on the device is not where the program gets stuck | It runs in the main loop on core 1; the task that is stuck is the heartbeat's, on core 0. The free memory is the same at every heartbeat (about 79 KB), so nothing is leaking |
| Whether the widgets' values have a part in the restarts (C) | **Not ruled out.** The server's answer to a heartbeat is longer since it carries them, and it is read in the task that gets stuck. Section 8, step 2 |

**Not known:** whether every glitch is a restart; whether every loss of the backgrounds
follows one; how often each of the three happens; why the heartbeat's task got stuck.

## 5. What is suspected

**A background picture is fetched at the same moment as another request.**

A picture is fetched from the main loop, right after a heartbeat was answered. At that
moment the Voice page's question may be on its way: it is asked every half second, whether
the Voice page is open or not, and each takes about a second. The picture does not wait, so
two secure connections are open at once. That is the one thing the chip is known not to have
memory for.

What this would explain:

- **A:** the picture fails with `-1`, exactly what a second connection at the same moment
  gives; the background is missing until a later try succeeds.
- **C,** perhaps: in the text of 13:04, the restart follows a failed picture. And after a
  restart every picture has to be fetched again, so one restart could bring the next.
- **B,** if a glitch is a restart.

**What it does not explain:** why the heartbeat's task then holds its core for five seconds.
A connection that fails for lack of memory should fail at once, and the picture's did. That
the heartbeat that follows gets stuck is in the text, and why is not known. It is possible
that the failed connection leaves the chip's network part in a state the next one cannot get
out of, and it is possible that the two are not connected at all. So the change of section 7
may solve A and leave C and B as they are.

## 6. Other causes that are not ruled out

| Possible cause | Of which | What would show it |
|---|---|---|
| **The power dips.** The board is fed through the USB cable; a weak cable or port can let the voltage drop for a moment, and the chip restarts | C, B | The chip remembers why it restarted. The program did not print that; from the next version it does |
| **Core 0 has almost no rest.** The heartbeat (about 0.9 s, every 2 s) and the Voice page's question (about 1.1 s, every 0.5 s) each open a new secure connection, one after the other, on the same core | C | Restarts with no picture being fetched anywhere near them |
| **Too little memory in one piece.** About 79 KB are free, and the largest piece is 35 to 39 KB; a secure connection needs a large piece | C, A | The largest piece getting smaller before a restart or a failed picture |
| **A crash somewhere else in the program** | C | A different text before "Rebooting": not a watchdog |
| **Something in how the screen is driven,** with the program running on | B | A glitch with no restart in the text, and the clock going on through it |

## 7. What was done, and what comes next

| When | What | Result |
|---|---|---|
| 30 December | The device's text was read, for the widgets' values | A restart was found in it (C) |
| 30 December | Every request in the program was checked for waiting its turn | All do, except `fetchPicture()` |
| 30 December | The widgets' own code on the device was checked as the place where the program gets stuck | It is not (section 4). The length of the answer was not thought of yet |
| 30 December | A glitch and the missing backgrounds were filmed, and the clips looked at frame by frame | Section 2, B; and all four screens without a background in the second clip |
| 30 December | A change was prepared (below). It is not on the device yet | - |

Nothing was changed on the device yet.

**Next:**

1. **The text of the device as it is now,** from the same run in which the glitch was
   filmed. Every restart in it is counted, with what came before it; the filmed glitch of
   13:32:46 is looked for in it.
2. **A change in the program, in two parts:**
   - `fetchPicture()` waits for its turn, like every other request.
   - The program prints, as its first line after every start, why the chip started: the power
     was switched on, a new program, the watchdog, a crash, or the power dipping
     (`start_reason.h/.cpp`). From then on a restart in the text is named, and a glitch can
     be set against the text.
3. **The device is watched again with the change,** for long enough to have shown each of
   the three several times before, and filmed when something happens.

**How we will know, for each of the three:**

| | Solved when |
|---|---|
| A. The backgrounds | No picture fails with `-1` in the text (43 of 45 did before), and the backgrounds are there on every screen, also after a start |
| B. The glitches | None is seen in a run that showed several before |
| C. The restarts | The text shows no start other than the first, in a run as long as the one that showed 16 |

If one of them remains while the others are gone, it is a bug of its own, and it gets its own
section here.

## 8. What was found

### Step 1: the device's text of the run in which the glitch was filmed

The text covers 34 minutes, from 13:04:24 to 13:38:44 on 30 December, with the program as it
was: nothing changed yet. It breaks off twice, for five and for nine minutes, and begins
again with a start of the program and no restart written before it; why is not known (the
cable, or the window that shows the text).

| What was counted | |
|---|---|
| Starts of the program | 19 |
| Restarts by the watchdog | **16.** In every one of them the task that was running on core 0 was the heartbeat's |
| Crashes, or a restart for lack of power | none in the text |
| How long the program ran before the watchdog restarted it | between 18 and 149 seconds |
| Heartbeats that were answered | 534, and none that failed. A usual one takes 0.9 s; eight took more than 2 s, the slowest 3.9 s |
| Background pictures that arrived | **2** |
| Background pictures that could not be fetched (`-1`) | **43** |
| Free memory | about 79 KB at most heartbeats, once as low as 43 KB |

**The filmed glitch is in the text, and it is a watchdog restart.** The last heartbeat before
it was answered at 13:32:40. The next one was sent, and no answer to it is written: the
watchdog's lines follow, and the program starts again; its first heartbeat is answered at
13:32:52. On the film the clock stops at 13:32:46 and the screen is back at 13:32:49.

So for this one glitch, **B is C.** That is one glitch; the others were not filmed.

**One of the two pictures that arrived came right after that restart,** which is what was
seen on the device: the background appeared a few seconds after the glitch.

**A restart does not come right after a failed picture.** Between the last picture that
failed and the watchdog there are from 2 to 32 seconds. The one case of section 2, where the
two are next to each other, is not the rule.

**And a picture cannot be what the stuck heartbeat collides with.** A picture is fetched from
the main loop, when a heartbeat's answer has been handled, and the next heartbeat is sent by
the same loop only after that. So no heartbeat is on its way while a picture is being
fetched. What a picture can meet is the Voice page's question, which goes out by itself
every half second.

### What this changes

| | Before step 1 | After it |
|---|---|---|
| **A. The backgrounds** | Suspected: a picture is fetched at the same moment as another request | Stands, and is stronger: 43 of 45 failed, with the answer that a second connection gives. The other request is the Voice page's question |
| **C. The restarts** | Suspected: they follow from the same thing | **Not supported.** A stuck heartbeat is not at the same moment as a picture. Why the heartbeat's task holds its core is open, and is now the main question |
| **B. The glitches** | Suspected: a glitch is a restart | Shown for the one that was filmed |

**One more thing that has to be said.** The widgets' own code is not in the task that gets
stuck. But the answer to a heartbeat is longer since the server sends the widgets' values
with it, about 1,800 bytes, and that answer is read inside the task that gets stuck. Whether
the longer answer is what brings the restarts is not known. It can be found out
with no change to the program: a layout with no weather and no exchange rate widget makes
the answer short again, and the restarts can be counted with it.

### Step 2, a first and short run: the layout without the weather and the exchange rate

The same program, later the same day. The text begins with the widgets still on the display;
then they were taken off in the editor, and the device fetched the new layout.

| | With the widgets | Without them |
|---|---|---|
| The answer to a heartbeat | 1,807 bytes | **332 bytes** |
| How long this was watched | 2.5 minutes (and the 34 of step 1) | 3 minutes 10 seconds, 92 heartbeats, until the text ends |
| Restarts by the watchdog | 4 (and the 16 of step 1) | **none** |
| How long the program ran each time | 23 to 73 seconds here; 18 to 149 in step 1 | 190 seconds, and still running when the text ends |
| Background pictures | none arrived, 6 failed | 1 arrived ("calm sea"), 6 failed (all "soft hills") |

**What this shows, and what it does not.** With the short answer the program ran longer than
it did in any of the twenty runs with the long one. That points to the length of the answer.
It is one run of three minutes: if the restarts came at random, about one run in fifteen
would last this long by chance.

**So it is not counted as known yet. The device is being watched for longer with the widgets
off,** and its text will be read in the same way. Only then is it written here as a result.

**If it holds,** the restarts come with our own change: the server sends the widgets'
values with every heartbeat, and the answer went from one network packet to two. It would
not mean that the widgets' values are wrong. It would mean that the way the device reads a
longer answer has a fault that a short answer hides. Whether there were restarts before
that change, more rarely, is not known (section 1).

**The backgrounds failed with and without the widgets,** which fits their being a separate
matter (A).

### What comes next, changed

1. **Find where the heartbeat's task is when it gets stuck.** The task will write a mark on
   the Serial Monitor at each part of a request: connecting, sending, waiting for the answer,
   reading it. The last mark before the watchdog's lines names the part.
2. **Count the restarts with a layout that has no weather and no exchange rate widget,**
   against the 16 in 34 minutes of this run.
3. The change for the pictures (section 7) goes on the device with the marks, and A is judged
   by itself: how many pictures arrive, how many fail.
