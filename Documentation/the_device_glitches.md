# Glitches on the device's screen: a problem and its investigation

**Status: the restarts and the missing backgrounds are repaired, and the repair was seen on the device (section 8, "The repair, on the device"). A fourth fault was found the same night, its cause was shown, and its cure was seen on the device on 31 December: the graphics library has a memory pool of its own, outside the chip, and nine new layouts in a row brought no fault where two, five and six had (section 8, "A fourth thing"). The rest of what was decided, the rebuilding of how the device asks the server, is under way.** This document is written as the
investigation goes, and says at every point what is known, what is only suspected, and what
has not been checked. Sections 1 to 7 are kept as they were written on the way, with what was
suspected then; **section 8 holds what was found.**

## Where it stands now

| | What was found | How sure | The cure | The cure's state |
|---|---|---|---|---|
| **C. The device restarts** | The server's answer to a heartbeat became long (about 1,800 bytes) when the widgets' values were added to it. A long answer arrives in two pieces, and the library that reads it waits for the second piece in a loop that never pauses. When that piece is five seconds late, the chip's watchdog restarts the device | Counted: 20 restarts in 37 minutes with the long answer, none in 57 with the short one. The loop was read in the library's code. **And the repair was seen on the device:** with the program reading the answer by sleeping, the same display that restarted 33 times in 8 minutes ran for close to ten minutes with no restart | The heartbeat's answer carries only the version of the widgets' values, and the device fetches the values from an address of their own when its version is another one, so the answer is short again; and the program reads an answer itself, with a wait that pauses and a limit of time | **The reading is repaired, and on the device.** The version is built on the server; the device does not ask by version yet |
| **B. The display glitches** | The one glitch that was filmed is a restart (C): it is in the device's text at the same second. No glitch without a restart was seen | One glitch | The same as C | Repaired with C, as far as is known: no glitch was seen since |
| **A. The backgrounds go missing** | A picture is the one request that does not wait for its turn at the server. It meets the Voice page's question, and of two secure connections at once the second fails: 80 of 87 tries. A restart loses every picture that had arrived | Counted, and it explains the few that arrived. **Seen repaired:** with the picture waiting for its turn, four of four arrived at the first try | Every request of the device goes through one worker, one at a time, so a picture cannot meet another request; and the device keeps all the pictures in its storage, so that each is fetched once | **On the device, and seen to work.** A picture waits for its turn (30 December). The device keeps every picture of the catalog in its storage and follows the server's list of them (1 January): each was fetched once; after a restart all came from the storage in a quarter of a second, before there was Wi-Fi, and with no internet too |
| **D. Every request fails after new layouts**, found on the way | The graphics library took every piece of its memory from the chip's inner memory. Drawing screens again and again left that memory in pieces too small for a secure connection, which needs two of about 17 KB: every request failed, with 77 KB free, until the device was switched off and on | The device said it in its own words, 98 times in three runs: "SSL - Memory allocation failed" | The graphics library gets a memory pool of its own, outside the chip | **Built, and seen on the device:** nine new layouts in ten minutes, no request failed for lack of memory. Before: after two, five and six. And the library is out of the chip's memory: its free memory stays at 97.4 KB with one widget on the screen or with six, where every widget took about 1 KB |

Where to read more: the restarts in section 8, "Step 2, the long run" and "Why a long answer
restarts the device"; the backgrounds in section 8, "The backgrounds in the long run".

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
| 30 December | The device's text of 34 minutes was read (section 8, step 1) | 16 watchdog restarts; the filmed glitch is one of them; 43 of 45 pictures failed |
| 30 December | The weather and exchange rate widgets were taken off the display, and the device watched for 3 minutes and then for 57 (section 8, step 2) | No restart with the short answer |
| 30 December | The library's code that reads an answer was read | The loop that never pauses (section 8) |

Nothing was changed on the device in all of this: every run was the same program.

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

*Added on 31 December, after the repair.* The one of us who had seen the glitches recognises
them in this: the device stuck, just before it gives up and restarts, with the brief tear
that made her call it "static". She does not remember a glitch of another kind, and has seen
none since the repair. As far as is known, B is repaired with C.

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

So it was not counted as known, and the device was watched for longer with the widgets off.

### Step 2, the long run: 57 minutes without the weather and the exchange rate

The same program and the same layout without those widgets, from 14:57:52 to 15:55:22.

| | With the widgets (steps 1 and 2, 37 minutes together) | Without them (this run, 57.5 minutes) |
|---|---|---|
| The answer to a heartbeat | 1,800 to 1,830 bytes | 332 bytes |
| Heartbeats answered | 597 | 1,706 |
| **Restarts by the watchdog** | **20** | **none** |
| The longest the program ran | 149 seconds | 3,450 seconds, and still running when the text ends |

**This counts.** With the long answer the program was restarted every 18 to 149 seconds,
twenty times. With the short one it ran for close to an hour. Chance does not do that.

**So: the restarts (C) come with the long answer to the heartbeat.** The answer is long
because the server sends the widgets' values in it, every two seconds. That is our own
change of December. The widgets' values themselves are right, and the widgets show them; it
is the length of the answer that the device's program does not cope with.

It is not the slowness of the network. In this run one heartbeat took 5.2 seconds and
another 4.8, longer than the watchdog's five seconds, and one failed after 4; none of them
brought a restart. A slow answer is waited for properly. A long one is not.

### Why a long answer restarts the device: found in the library's own code

The program reads the server's answer with the library's `HTTPClient::getString()`. We read
that code (the board package, version 3.3.3: `HTTPClient.cpp`, `NetworkClient.cpp`,
`NetworkClientSecure.cpp`). For an answer whose length the server states, which ours always
does, it does this:

1. It asks the connection for all the bytes that are still missing.
2. The connection hands over what has arrived. **If nothing has arrived yet, it does not
   wait: it comes back at once with nothing.**
3. The loop goes round again, with `delay(0)` in between, until every byte is there or the
   connection is closed. **There is no limit of time on it.**

`delay(0)` lets another task run only if it is as important as this one or more. The chip's
idle task is the least important of all, so it never gets its turn. That idle task is the
one the watchdog looks at, on core 0, where the heartbeat's task runs: five seconds without
it, and the chip is restarted. (The other core's idle task is not looked at, in this board
package's settings.)

So:

- **A short answer** arrives whole, in one piece. Step 1 gets everything, and the loop is
  never gone round a second time. No restart, however slow the server was to begin.
- **A long answer** arrives in two pieces. If the second piece is there, fine. If it is late,
  the task goes round and round without a pause until it comes. **Late by five seconds: a
  restart.** Late by less: only a slow heartbeat, which is also in the texts (eight of more
  than two seconds with the long answer).

This fits everything that was counted: restarts only with the long answer; none from a
heartbeat that was slow to start; and the heartbeat's task as the one running, every time.

**What is still not known:** why the second piece is late by five seconds as often as once
in thirty answers, and whether the laptop that built the program has the same version of
the board package as the one that was read. The marks of "what comes next" will show
whether the task is in this loop when the watchdog comes.

**What it means for the cure.** Two things, and both are wanted:

- **The answer is made short again** (versions for the widgets' values: the server sends
  them only when they have changed). Then the loop is hardly ever entered.
- **The program reads an answer with a wait that pauses, and with a limit of time,** in
  place of `getString()`. Then a late second piece is waited for like any slow answer, and
  no answer of any length can restart the device.

**The glitches (B):** none was seen in this run. With the one that was filmed being a
restart, B and C look like one thing; a glitch with no restart has not been seen.

### The backgrounds in the long run: 13 minutes for four pictures

With no restart to lose them, the run shows how the backgrounds come in:

| Picture | Tries that failed | Arrived at |
|---|---|---|
| calm sea | 0 | 14:57:52, in the first seconds after the start |
| soft hills | 9 | 15:02:38 |
| lavender | 7 | 15:06:22 |
| night sky | 9 | 15:11:09 |

One at a time, the first screen's first, each tried again every 30 seconds until it arrives:
**25 failures, and 13 minutes until all four screens had their background.** After that
nothing was fetched any more, and the backgrounds stayed for the 44 minutes that were left.

This is what was seen on the device, in full: the backgrounds come back by themselves, one
screen after another, sometimes much later; and while the program was being restarted every
minute or two, they never got further than the first.

It also shows that **the backgrounds (A) are a problem of their own.** They fail with the
short answer as with the long one, and they do not bring a restart.

**If it holds,** the restarts come with our own change: the server sends the widgets'
values with every heartbeat, and the answer went from one network packet to two. It would
not mean that the widgets' values are wrong. It would mean that the way the device reads a
longer answer has a fault that a short answer hides. Whether there were restarts before
that change, more rarely, is not known (section 1).

**The backgrounds failed with and without the widgets,** which fits their being a separate
matter (A).

### The repair, on the device

On the evening of 30 December the program with the two repairs was put on the device: every
request reads its answer by sleeping while it waits (`server_connection.h/.cpp`,
`answer_reading.h/.cpp`), and a background picture waits for its turn like every other
request.

The display was made harder for it than before: thirteen weather widgets and six exchange
rates on four screens, so that the server's answer to a heartbeat was 3,435 bytes, nearly
twice the one the restarts had been counted on. The old program was still on the device
while the new one was being built, on that same display, and the device's text has both.

| | The old program | The program with the repairs |
|---|---|---|
| The display, and the answer to a heartbeat | the same: 3,435 bytes | the same: 3,435 bytes |
| How long it was watched | 8 minutes | 9 minutes 40 seconds, until the text ends |
| **Restarts by the watchdog** | **33** | **none** |
| How long it ran each time | 17 to 37 seconds, 26 on average | 579 seconds, and still running |
| Heartbeats answered | 0 to 8 before each restart | 278 in a row |
| **Background pictures** | **1 arrived, 25 failed** | **4 arrived, at the first try each; none failed** |

![Before and after, on the same display. Above, the old program: running, dark, back with empty widgets, dark again, back again, within 14 seconds on its clock. Below, the repaired program: four of its screens with their backgrounds and widgets, and the first screen again two and a half minutes later](pictures/the_device_glitches/before_and_after.jpg)

Above: the old program, filmed for 17 seconds on the evening of 30 December. The clock in the
pictures shows it: running at 22:44:39, dark two seconds later, back with its widgets empty,
dark again, and back again at 22:44:53. Below: the repaired program on the same display,
filmed the next morning for three minutes, from 10:59:35 to 11:02:45, while it was swiped
through its five screens again and again. Every screen has its background and its widgets'
values, and the display does not go dark once in the film. (The layout had been changed
between the two films: the screens below hold other widgets than the evening before.)

**The new first line** of the program's text said why it had started: "the computer asked
for a restart through the USB cable", which is what putting a new program on looks like.
There is no other start in the text.

**What the run corrected in our explanation.** We had written that a long answer arrives in
two pieces and that the second piece is sometimes late by five seconds. The repaired program
notes every answer it had to wait for by more than 0.3 seconds. In 278 long answers it noted
none. **So the piece was not late.** With a sleep in the loop the whole answer is there
within a fraction of a second, every time; with the library's loop, which asks again and
again with no pause, the same answer kept the task going round for five seconds and more.
The loop that never sleeps does not only wait badly: it seems to be what keeps the answer
from arriving. How it does that is not established. What is established is the cure.

**What is still to be watched:** ten minutes are not a day. The free memory was lower with
so large an answer (36 KB at its lowest, where it is usually about 76), one heartbeat failed
and one took six seconds, and the Voice page's question failed six times; none of these
restarted the device or showed on the screen. The device kept the values of twelve cities,
which was its limit, and the thirteenth weather widget showed "loading"; the limit was
raised to 24 afterwards.

### A fourth thing, found the same night: every request fails, until the device is switched off and on

**What was seen.** With the repaired program, after a new layout was saved in the web app,
the device showed a red "No connection". Usually it went away within seconds. Twice it
stayed: once for 35 seconds, and once for more than a quarter of an hour, until the device
was unplugged. The web app was reachable from a browser all the while, and said "Device
offline".

**What the device's text showed.** From the first request after the new layout had been
fetched, every heartbeat and every question of the Voice page failed, about 35 thousandths
of a second after it was started: 260 heartbeats in a row. The Wi-Fi's signal was strong,
nothing restarted, and the free memory did not change. After the device was switched off and
on, everything worked at once. So the device was stuck, not the server and not the network.

**What was suspected.** The chip's inner memory was in pieces. A secure connection takes its
memory from inside the chip only (this board package is built that way), and it needs two
pieces of about 17 KB each. The largest free piece was 31.7 KB all through the fault: less
than the two together. At other times the program worked with the same largest piece, which
means that a second piece of the needed size existed then. A new layout brings many small
pieces of memory that are kept for long; one of them in the wrong place, and the second
piece is gone.

**How it was shown.** A line was added to the program: whenever a request fails, it writes
what the secure connection reports and how the memory stands. The fault was then brought
about on purpose, by saving the layout twice. The device said, 33 times:

```
[heartbeat] failed (-1). The secure connection says: "SSL - Memory allocation failed" (-32512), errno 119.
Memory inside the chip: 77520 free, the largest piece 31732. Memory outside it (PSRAM): 5973472 free, the largest piece 5898228
```

77 KB are free inside the chip and nearly 6 MB outside it, and the connection cannot get its
memory: it is free, and not in pieces of the right size. That is fragmentation of memory.

**The fault once more, with the same program, filmed (31 December).** Before anything was
changed, the fault was brought about twice more while the device's text was kept, and the
second time it was filmed. Widgets were added on the web page one at a time, and saved after
each:

Six frames of that film are the upper row of the picture under "The cure, on the device",
below: no widget, one, two, three, and with the fourth a red "No connection" that stays.

The text of the same minute, by the device's clock:

| On the clock | In the text |
|---|---|
| 12:14:50 | The board has started. It fetches the layout and draws it; the five background pictures arrive, each at the first try |
| 12:15:11, 12:15:22, 12:15:31 | A new layout is fetched and drawn, three times. Every request goes through |
| 12:15:42 | The fifth layout since the start is fetched and drawn. **The next request fails, and every one after it**: "SSL - Memory allocation failed", with 77 KB free inside the chip and a largest piece of 31.7 KB |
| 12:15:46, in the film | The red "No connection" |

The time before, three minutes earlier in the same text, it took six layouts, and the
failing requests said: 79 KB free, the largest piece 23.5 KB. In both, every request failed
from then on, 32 and 33 of them, until the board was unplugged.

Three more things that this text shows:

- **The largest free piece does not tell a working device from a stuck one.** It was 23.5 KB
  through all of the first run while every request went through, and 23.5 KB when they
  failed; in the second run 31.7 KB, before and after. The first of the two pieces is always
  found. It is the second that is lost, and the largest piece says nothing of it. So the
  program now asks for exactly what a connection needs, two pieces of 16.8 KB, before every
  request, gives them straight back, and writes a line when the answer changes; and with
  every heartbeat it writes in how many pieces the free inner memory is.
- **The number of layouts is not fixed:** six, then five, and on the evening before
  two. It is not a count that is reached. It depends on where the pieces happen to fall.
- **The inner memory is near its edge from the start.** Right after the first start of this
  text, before any layout was changed, one request failed with the same words (65 KB free,
  the largest piece 29.7 KB), and the next went through. And twice, while background
  pictures were being fetched, the text shows 35 KB free with a largest piece of 7.7 KB and
  of 14.3 KB.

**What was built first, and put off.** One secure connection for all requests, opened once
and kept, so that its two pieces of memory are taken when the device starts and are not
asked for again. It was built, and it was not put on the device:

- **It does not cure the fault.** It makes the two pieces be needed rarely where they were
  needed forty times a minute. But a kept connection breaks now and then, with the Wi-Fi or
  the network, and to open it again the two pieces have to be found again, in the same
  memory. The fault would come back, later and more rarely, which is worse to find.
- **With it on the device, nobody could see whether the fault is cured.** The fault shows
  only when a connection is opened. So the memory is repaired first, with the program opening
  a connection for every request as it does today: then the fault either comes or does not.

**It is wanted afterwards, for another reason:** a request over a kept connection does not
begin with the setting up of a secure connection, which is most of the second it takes. It
does not go against the choice of the heartbeat
(`web_app_design_decisions/talking_to_the_device.md`): the device still asks every two
seconds, nothing waits for news on the connection, and one that broke costs a single request
before it is opened again.

**The cure that is wanted: the device's memory is not to come into pieces.** A device runs
for weeks. Whatever asks for many small pieces of the chip's inner memory and gives them
back in another order, again and again, is to be found, and given memory of its own, away
from the memory that a connection needs.

**What was looked for, and where it was found.** The first build of the program on the
laptop had reported 86 KB of fixed memory, and the same program built in our development
container 150 KB: 64 KB apart, which is the size of the memory pool that the graphics
library, LVGL, can be given. So the two computers built with different settings of LVGL, and
the laptop's were the device's. Its settings file, `lv_conf.h`, was read, and it has:

```
#define LV_USE_STDLIB_MALLOC    LV_STDLIB_CLIB
```

With this, LVGL has no memory of its own: every piece it needs is taken from the chip's
common memory. Every widget on a screen is several pieces: its card, each of its texts, its
picture. When a screen is drawn again, all of them are given back and new ones are asked for,
of other sizes and in another order; and a new layout draws everything again. That is the
many small pieces, in the memory that a secure connection needs, and it is why the fault came
right after a layout was changed. It also fits something seen the first night: once the
fault went away by itself, just after a swipe had drawn another screen.

**The cure: LVGL gets a pool of its own, outside the chip.** The board has 8 MB of memory
outside the chip (PSRAM), of which about 6 are free. LVGL is given 256 KB of it, once, when
it starts, and takes everything from there (`ESP32/lv_conf.h`). Drawing a screen can then
not touch the chip's inner memory at all.

**The question that had to be answered first: will LVGL not bring its own pool into pieces
in the same way?** In principle it can. Three things decide whether that matters:

- **What it needs is small.** Fragmentation hurts the one who needs a large piece. A secure
  connection needs two of 17 KB; LVGL asks for pieces of some dozens to some hundreds of
  bytes, and those fit into what is left between others.
- **The pool is mostly empty.** A full screen of widgets uses less than a tenth of it.
- **It is emptied at every drawing.** The program throws away everything of the screen that
  was shown before it builds the next. So the pool goes back to nearly empty every time, and
  its free memory is whole again. What went wrong in the common memory was the mixing:
  LVGL's short-lived pieces lay between things that live long, the layout, texts, the
  network's own memory, and when LVGL's pieces were given back, the long-lived ones stayed
  where they were, with gaps between them. In a pool of its own nothing of anyone else's
  lies in between.

**It was measured, not only reasoned.** The same library with a pool of its own, 62 KB
there, which is a quarter of what the device gets, drew and threw away 20,000 screens on a
computer: screens of three, four, ten and twelve widgets, in no fixed order
(`docs/device-on-this-machine/measure_graphics_memory.cpp` in our own notes). After each
one the library was asked how its pool stands:

| | |
|---|---|
| The most in use at once | 22 KB, with a screen of twelve widgets |
| The largest free piece | never below 38 KB, and always nearly all of what was free |
| Of the free memory, in pieces | 0%, after every one of the 20,000 |
| With the last screen thrown away | 9 KB in use, and the 53 KB that are free in one piece |

The same 20,000 screens with a pool of the device's size, 256 KB: 8% of it in use at the
most, the largest free piece never below 234 KB, and 0% of the free memory in pieces.

(On a computer the library's pieces are larger than on the chip, whose addresses are half
as long, so the device uses less.)

**On the device the pool reports itself.** With every heartbeat the program now writes how
much of the pool is in use, its largest free piece, and how much of its free memory is in
pieces, next to the chip's inner memory: how much is free, in how many pieces, and the
largest. And before every request it tries whether the two pieces of a secure connection
are there, and writes a line when that changes. So a run on the device shows both: that the
chip's inner memory keeps room for a connection, and that the pool stays whole.

**The cure, on the device (31 December).** The program was built with the new settings file
and put on the device, and the test that had brought the fault about was done again, and
filmed: widgets added on the web page one at a time, and saved after each.

![Two rows of six pictures of the display, with the time on its clock. Above, before: no widget, one, two, three, and with the fourth a red "No connection" that stays. Below, after: no widget, one, two, three, four, six, and no "No connection"](pictures/the_device_glitches/no_connection_before_and_after.jpg)

| | Before (two runs, the same day) | After |
|---|---|---|
| New layouts fetched and drawn | 6, and 5 | 9: six within a minute, in the film, and three more |
| Requests that failed with "Memory allocation failed" | 32, and 33: every one from then on | **0** |
| The red "No connection" | Stayed until the board was unplugged | Not shown once |
| Heartbeats answered | Until the fault | 278, in the nine and a half minutes of the text |
| Free inside the chip, between two requests | 77 to 79 KB | 106 KB |
| The graphics library's memory | Inside the chip, between everything else | Its own pool of 256 KB: 17 to 22 KB in use, the largest free piece never below 236 KB, at most 1% of the free memory in pieces |

**How we know that it is the graphics library's memory that came free.** Three things, of
which the second is the strong one:

1. The library reports it: 17 to 22 KB of its pool are in use. That much is certainly no
   longer inside the chip.
2. **The price of a widget moved.** In both texts, widgets were added to the first screen
   one at a time, and the program writes the chip's free memory with every heartbeat.
   Before, every widget took about 1 KB of the chip's memory. After, the chip's memory does
   not move at all, and the pool grows by 0.7 KB with every widget:

   | Widgets on the screen | Before: free inside the chip | After: free inside the chip | After: in use in the pool |
   |---|---|---|---|
   | 1 | 73.0 KB | 97.4 KB | 17.6 KB |
   | 2 | 71.9 KB | 97.4 KB | 18.3 KB |
   | 3 | 70.9 KB | 97.3 KB | 19.0 KB |
   | 4 | 69.8 KB | 97.4 KB | 19.7 KB |
   | 5 | (the fault) | 97.4 KB | 20.4 KB |
   | 6 | | 97.3 KB | 21.1 KB |
   | 7 | | 96.8 KB | 21.9 KB |

   (The middle value of the heartbeats with that screen; taken right after a heartbeat's
   answer, where a little less is free than between two requests.)
3. Nothing else was changed between the two programs but the settings file and lines for
   the Serial Monitor.

With one widget, 24.4 KB more are free inside the chip, and the pool holds 17.6 KB. The
6.8 KB between the two are not accounted for one by one; many small pieces in the chip's
memory each cost some bytes of bookkeeping, which would be it, and was not measured. A test
that would leave no room for doubt is the same program and the same layout, built once with
each settings file; it costs two long compiles and was not done.

**The largest free piece inside the chip, before and after.** It is written with every
heartbeat too:

| | Heartbeats | The largest free piece |
|---|---|---|
| Before, the two runs with the fault | 96 | 23.5 KB in 72 of them, 31.7 KB in 23, 34.8 KB in one |
| Before, the same program an hour later | 79 | 31.7 KB in all |
| After | 277 | 36.9 KB in 149, 34.8 KB in 92, 31.7 KB in 36 |

It is somewhat larger, and that is not what the repair shows: the largest piece was never
the number that told a working device from a stuck one (above). A connection needs two
pieces, and whether the second is there is what the new line tries, before every request.
In this run that line was disturbed by the order in which a request let go of its
connection; that is put right, and the next run will say it directly. What this run shows
of the second piece is indirect: each of its several hundred requests got both. The free
memory inside the chip is still in 17 to 39 pieces. The same three sizes come back again
and again, which looks like one separate region of the chip's memory that stays nearly
empty while everything lives in another; that is a reading of the numbers and was not
looked into.

**What this shows, and what it does not.** In one run of ten minutes the fault did not come
with nine layouts, where it had come with two, with five and with six. The numbers say why:
the graphics library's pieces are no longer inside the chip, 27 to 29 KB more are free there, and
drawing a screen does not touch that memory any more. The pool itself stayed whole, as it
had on the computer. The chip's inner memory is still in pieces, 17 to 39 of them with a
largest of 32 to 37 KB, for other things live there too; they no longer come between a
connection and its two pieces. One run is not a week: the device will be watched, and the
program writes these numbers with every heartbeat.

**The new line that was to tell it did not.** The line that tries, before every request,
whether a connection's two pieces are there said "only one is there: the request will fail"
177 times, and not one of those requests failed. The line was wrong, and the reason is a
small fault in our program that it brought to light. When a request has been answered, the
program gives the turn to the next request first, and lets go of its secure connection a
moment later. (The library's "end" of a request does not close the connection; it is closed
when the function is left.) The next request's try then falls into that moment, when the
memory of the request before is still held: in 141 of the 177, the free memory was some
50 KB lower than between two requests, which is one connection's worth. No request failed
of it, because a connection asks for its memory only some hundredths of a second later, when
it is made. It is put right all the same: every request now lets go of its connection first
and gives the turn after, in one place of the program (`closeToServer`), and the line says
"may fail" where it said "will fail". Seen on the device on 1 January: in the next run the
line was written once after each start, "both are there", and did not change in the 59
heartbeats and the requests between them.

**Four moments in which a request did not get through, for another reason.** At 13:33:14,
13:34:03, 13:38:20 and 13:39:17 a request, or two at once, ended with "Generic error", with
106 KB free: not for lack of memory. Each ended at the limit of time it has for making its
connection: the Voice page's question after 1.0 second, the heartbeat after 3.0. So the
connection was not made in time, with a strong Wi-Fi signal. The next try went through
each time, and "No connection" was not shown. Why it was not made in time is not known yet, and is to be looked into. The text of the same
morning, before the repair, has one such among its failures, so they are not new with the
repair.

**State:** the fourth fault is repaired, and the repair was seen on the device once. Whoever
builds the program has to build it with the project's settings file
(`ESP32/lv_conf.h`, and `arduino_setup.md`, section 3): without it the program compiles,
runs, and has the fault.

### A fifth thing: now and then a connection to the server is not made in time

**What was seen.** In the run after the repair of the memory, four moments in which a
request ended with status -1 and the words "Generic error", with 106 KB free inside the
chip and a strong Wi-Fi signal. The next try went through each time, and the display showed
nothing of it. The earlier texts have the same: in the 57 minutes of 30 December, one
heartbeat and 19 questions of the Voice page.

**What it is, by the library's code.** A request begins by opening a connection: the chip
sends a first packet, and the server answers it. The library waits for that answer up to a
limit of time, and when the limit passes, it gives up with exactly these marks (status -1,
the chip's error number 119, "operation in progress"). So this is not the secure
connection and not the memory: **the connection itself was not opened in time.** And every
one of these requests ended at its limit: the Voice page's question after 1.0 second, the
heartbeat after 3.0.

**Why a limit of 1 or 3 seconds is too short for it.** When the first packet, or the
server's answer to it, is lost on the way, the chip sends it again. This board's software is
set to do that after 3 seconds (`CONFIG_LWIP_TCP_RTO_TIME=3000`), which in practice is
between 2.5 and 3 seconds later. Later packets of a connection are sent again much sooner,
because the chip has by then measured how fast the line is; for the first one it has no
measure. So **one lost packet at the opening of a connection costs about 3 seconds**: more
than the Voice page's question waits, and just what the heartbeat waits, so that a
heartbeat sometimes gets through at the last moment and sometimes fails.

**What in the texts fits this.** Requests that did get through after such a wait:

- Of the 4,136 answered heartbeats in the texts, 15 took between 2.75 and 3.0 seconds longer
  than usual. That stands out: 7 took between 2.5 and 2.75 longer, and 4 between 3.0 and
  3.25.
- A question of the Voice page that was answered after 3.3 seconds, where 0.7 is usual.
- A background picture that arrived after 3.9 seconds, where 1.3 is usual.

**What is not shown.** That a packet was lost. The texts show a wait of the length that a
lost first packet would cause; to see the packet itself, the network would have to be
listened to, which was not done. A server or a router that is slow to answer the first
packet for another reason would look the same from the device, and would be cured by the
same means.

**Why it matters more than it shows.** The program opens a new connection for every
request, about one a second, so every request has a first packet to lose. On the home
network where this was measured, 2 of the 280 heartbeats of the last run failed this way.
On a worse network it will be more.

**Decided (31 December): this is not part of the work on the glitches.** It is a matter of
the connection, it causes no glitch that anybody notices, and it is dealt with together with
the kept connection and "Connecting...", as a piece of work of its own. What it can cause
until then: a spoken sentence that has to be said again ("The server did not answer. Please
try again."), and a red "No connection" when two heartbeats in a row meet it.

**What can be done,** for then:

| | What it does | Against it |
|---|---|---|
| The kept connection (decided, for later) | One connection is opened once, so there is hardly ever a first packet to lose | It is a piece of work of its own, planned after this one |
| The heartbeat waits 5 seconds for its connection, where it waits 3 | A lost first packet makes a heartbeat that takes 3.5 seconds, and not one that fails after 3 and is tried again 2 seconds later. One number in the program. It also tests the explanation: the failures at 3.0 seconds should become heartbeats of about 3.5 | When the server cannot be reached at all, every try takes 5 seconds and not 3 |
| Give up after 1 second, and try again at once | The new try sends a new first packet: back in under 2 seconds | On a network where opening a connection takes more than a second, every first try fails; it needs a rule for that, and makes more requests, not fewer |
| The same, with a second try that waits long: 1 second, and if the connection did not open, one more try at once, which waits up to 5 (the idea of 31 December, and the one we lean to) | A lost first packet costs about 1 second. A slow network loses 1 second at the most. It is safe for a recording too: a connection that never opened has sent nothing, so the sentence cannot be handled twice | About ten lines, in the one place where these requests are made |
| Change the chip's 3 seconds | The cause itself | It is built into the board's software package, which we would have to build ourselves |
| Nothing | The requests are tried again, and nothing shows | It stays as it is, and gets worse with the network |

### What was decided, and why

The three faults are three faces of one thing: the device's program has four different ways
of asking the server, added one after the other, each with its own rules. Nobody else is
working on the device's program at the moment, so it is rebuilt as one thing, not repaired
place by place. The decisions, each with its reason:

| Decision | Reason |
|---|---|
| **The heartbeat says only "I am here" and what is newest.** Its answer carries short marks: the layout's revision, the reminders' mark, the version of the widgets' values, the version of the list of pictures. No data | The answer is then short whatever is on the display, and always arrives in one piece. And the device is not interrupted by data: it fetches when it is free |
| **The widgets' values have a version, made from the data itself** (the picture's name, the words, the numbers), not from the time they were fetched. The device says which version it has; when the server's is another one, the device fetches the values from an address of their own | There is no reason to send the same numbers thirty times a minute. The layout and the reminders already travel this way. It replaces the first design, in which the values were in every answer: that was chosen for simplicity, before the device had shown what a long answer does |
| **The earlier way is answered only until the device's program asks by version; then it is taken out of the server.** Until then a device that names no version gets the values with the heartbeat | It was kept so that nothing broke on the day the server changed. There is one device, and no other program that asks the earlier way: once ours asks by version, a second way would be code, tests and pages of documents for nobody. Decided on 31 December; not built |
| **One worker on the device asks the server, in the background, one request at a time.** It waits by sleeping, with a limit of time, and hands the answer to the main loop | A request cannot meet another one, so the lock that one request forgot is no longer needed; nothing waits by spinning; and the screen never stands still for the network |
| **The next heartbeat is due 2 seconds after the last request has finished,** not 2 seconds after the last one started | The chip rests between requests, and two never overlap |
| **A heartbeat that is due goes before data and pictures.** Only what a person is waiting for goes before it | The server must go on hearing from the device, whatever there is to fetch |
| **The server takes every request of the device as a sign of life,** not only a heartbeat | A device that is fetching its layout or sending a recording is there |
| **The server says that the device is gone after 8 seconds of silence,** where it waited 5 | With the new pace, 5 seconds would have shown a working device as offline five times in the 57 minutes that were measured, 7 seconds once, and 8 never. Ten was weighed and is too long: when the device is unplugged, the web app should say so soon |
| **The device keeps all of the catalog's background pictures in its storage,** not only the ones its layout uses. The server gives the list of them, with a version | They are there at once after a start, and with no internet; a background that is chosen in the editor shows immediately; and a picture is fetched once, ever |
| **The first pictures are fetched too, when the device is set up;** they are not built into its program | A device is connected to the internet in any case when it is set up. And the fetching is then something every device has done on its first day, not code that waits unused for the day a picture is added |
| **A fetched picture is written under another name first, and renamed when it is whole** | A power cut in the middle of the writing then never leaves half a picture that looks like a whole one, and that would never be fetched again |
| **A picture that is taken out of the catalog is deleted from the device, always. A screen that used it gets another background,** given by the server | A picture is taken out for a reason: a better one of it, or something wrong with it. A background is decoration, not data: the screen and its widgets stay, and its owner can choose another in the app. Keeping it for as long as a screen uses it would have meant a picture that exists on the device and cannot be chosen in the editor |
| **Missing pictures are fetched one at a time, each after a heartbeat was answered, the layout's own first** | The screen never stands still and the heartbeats go on; many requests in a row is what this chip does badly. For six pictures it is about a quarter of a minute, once |
| **While pictures are fetched, the screens are held, and the display says so:** "Getting the backgrounds", with how far it is | Seen in the first run with the kept pictures: a swipe in the seconds in which a picture was fetched was ignored, with nothing to say why. The holding is wanted: nobody should move through screens that do not have their backgrounds yet. What was missing is the message |
| **An old value is shown by its age, whatever the reason it is old.** The device counts from the last time it was in sync with the server: after 3 hours the picture with "Uncertain" and no numbers, after a day "Unknown" | Until now only the server applied this rule, when it answered. A device that lost its connection went on showing the last weather as if it were fresh. A restart is the same case, not a special one |
| **New data is taken whole or not at all, and kept together with its version** | If the device is switched off or cut off in the middle, it still has what it had, complete, says so at the next heartbeat, and fetches again. The mark of what is newest is in every heartbeat's answer, not a message that is sent once |
| **The device's Voice page follows only a conversation that was started on the device itself.** Until now it also opened by itself when somebody spoke or typed in the web app, and to notice that, the device asked the server every half second, all day | A screen may be shared: a person who is looking at it is not to be disturbed because another person adds a reminder from a phone. The reminder still reaches the device, in its reminders widget. And two of every three requests of the device were this question. Agreed by the team on 30 December; not built yet |
| **Nothing is fetched whose version has not changed, in every part.** The device says what it has; it asks for data only when the server's mark is another one | The device is small and easily overloaded, and it is not to be given work that changes nothing. And the network where it will be shown is slow and unreliable: every request that is not made is one that cannot fail. State: so for the layout and the reminders; for the widgets' values and the pictures the server is ready and the device's program is not yet |
| **A kept connection is wanted, for speed, and comes after the memory is repaired.** One secure connection for all requests | A request then does not begin with the setting up of a secure connection. It was first built to get around the fault of the memory, and put off: with it, nobody could have seen whether that fault was cured |
| **The program goes onto the device in one sitting,** with a line on the Serial Monitor for everything it does | Putting a program on the board takes long. One run then gives a whole account, also of what did not work |

### What is built

| When | What | State |
|---|---|---|
| 30 December | The server: the widgets' values have a version and an address, `GET api/device/widget-values`; the heartbeat's answer carries only the version for a device that names one. For the display on which the restarts were counted, the answer goes from over 1,400 bytes to under 500 | Built and tested |
| 30 December | The server: the list of all background pictures, `GET api/device/backgrounds`, with its version in the heartbeat for a device that keeps the pictures | Built and tested |
| 30 December | The device: reading an answer by sleeping, with a limit of time (`answer_reading.h/.cpp`). Tried on a computer against a stand-in for the connection that delivers an answer in two pieces, the second one six seconds late, or never: the reader sleeps through the wait in short sleeps, gives up at its limit, and never spins. The same test stops a reader from which the sleep was taken out | Built and tested on a computer. Not yet used by the program, and not yet on the device |
| 30 December | The server: every request that says it is the device's is a sign of life (a header, `X-Smart-Screen-Device`), also while it is still being answered; and the server says "gone" after 8 seconds of silence, where it waited 5 | Built and tested |
| 30 December | The document for the device's programmers (`server_api_for_the_device.md`): the versions in the heartbeat, the two new addresses with their examples, how to keep the pictures, what to do when the device is cut off in the middle, and a warning about reading a long answer with the library's `getString()` | Written; every example in it is compared with the real server by a test |
| 30 December | The device: every request reads its answer by sleeping (`server_connection.h/.cpp`): the heartbeat, the Voice page's question, a recording's answer, the layout, the reminders, the reports and a picture. None uses the library's `getString()` any more. Every request also carries the header that says it is the device's | On the device, and seen to work (above) |
| 31 December | The device: which request goes next (`server_jobs.h/.cpp`), as plain logic with no network in it: one at a time, what a person waits for, then the heartbeat, then data. Tried on a computer in 74 checks; each rule was taken out in turn, and the test noticed every time | Built and tested on a computer. Not yet used by the program |
| 31 December | The device: the graphics library's memory is a pool of its own, outside the chip (`ESP32/lv_conf.h`); the program writes how the chip's memory and the pool stand | On the device, and seen to work (above) |
| 31 December | The device: a request lets go of its secure connection before the next one gets its turn (`closeToServer`) | On the device, and seen to work (1 January) |
| 1 January | The server: a screen whose background is no longer in the catalog gets another one when the saved layout is read, and keeps its widgets; the layout gets a new revision, so the device fetches it. Until now such a layout was refused whole, and the layout the app starts with took its place | Built and tested |
| 1 January | The device: a fetched picture is kept in the storage (`kept_pictures.h/.cpp`), written under another name first and renamed when it is whole; the program looks in the storage before it asks the server, and at the start loads the layout's pictures from it, before there is Wi-Fi. Tried on a computer in 89 checks, with the power cut at several points of a writing; the same test stops a keeper that writes straight under the picture's name | On the device, and seen to work (below) |
| 1 January | The device: the server's list of all pictures is followed (`picture_list.h/.cpp`). The heartbeat says which list the storage holds; when the server names another, the list is fetched, what it does not name is removed, and what is missing is fetched, one picture after each heartbeat; the device says the new version only when every picture is kept. While nothing changes, no request is made for pictures at all. Tried on a computer in 94 checks | On the device, and seen to work (below) |
| 1 January | The device: while pictures are fetched, a message in the middle of the display, "Getting the backgrounds" with how far it is, and the screens held under it (`busy_message.h/.cpp`) | On the device, and seen to work (below) |
| 1 January | The device: the weather and the exchange rates are fetched only when the server names another version of them than the device has. The heartbeat says the device's version, and its answer carries no values. The values and their version are taken together or not at all. Tried on a computer with the device's own file, and against the server's code: the heartbeat's answer is 337 bytes | On the device, and seen to work (2 January): the heartbeat's answer is 365 bytes, where it was about 3,300 with the same display |
| 1 January | The server: the values come with the three lengths of time after which a device that is out of step shows them as uncertain, as unknown, or not at all (`when_out_of_step`). They are the server's own rule, and part of what the version is made from | Built and tested |
| 1 January | The device: the weather and the rates are kept in the storage, as the server's answer came, with the time the device was last in step; after a start they are there before the first screen is drawn. A value is shown by its age, by the lengths that came with it: uncertain after three hours without the server, unknown after a day, a rate not at all after four days; and as it came again at the first heartbeat in step. Tried on a computer in 338 checks | On the device (2 January): after a restart the values came from the storage with no request, "last in step with the server 64 s ago", before there was Wi-Fi. That a value turns uncertain and unknown with its age was tried on a computer only: it takes hours without the server |
| 2 January | The device: the program looks after the Wi-Fi itself. Without Wi-Fi for half a minute, it starts the connection again from the beginning, and again every half minute; and it writes why a joining failed, in words. Tried on a computer in 43 checks | On the device, and seen to work (2 January): twice without a network, twice back by itself |
| | The device: one worker that makes every request; the new pace; the Voice page. The server: the earlier way of the values taken out | Not built |

### The pictures kept on the device, on the device (1 January)

The program with the two steps above was put on the device, and five things were done with
it, one after the other. The device's text has each of them:

| What was done | What the device's text shows |
|---|---|
| The program was put on while there was no internet | "Pictures kept in the storage: 0". None of the five screens' pictures is there, and none can be fetched. The heartbeat says `"backgrounds_version":null`: it holds no list |
| The internet came back | The five screens' pictures are fetched, one after each heartbeat, and each is kept in the storage. Then the list: "6 picture(s): 1 to fetch, 0 removed". The sixth picture, which no screen used, is fetched and kept. "Every picture of the list is in the storage", 18 seconds after the first picture arrived. From the next heartbeat on the device says `"backgrounds_version":"081960075114"` |
| In the editor, a screen was given the background that no screen had had | The new layout arrives, and the picture comes "from the storage: no request", ready in 55 thousandths of a second. The pictures that had to be fetched had taken 1.6 to 4.6 seconds |
| The device was unplugged and plugged in again | "Pictures kept in the storage: 6", "the storage holds the whole list". All five screens' pictures come from the storage, in 262 thousandths of a second together, before the Wi-Fi is connected |
| The internet was switched off, and the device unplugged and plugged in again | The same: five of five from the storage in 262 thousandths of a second. Then "no Wi-Fi", and the red "No connection", with every background on the display |

On the display, as the one who did it saw it: the backgrounds were there every time.

**No request for a picture that the device has.** From the moment the list was complete to
the end of the text, the device asked for no picture and for no list: nothing in 52
answered heartbeats, a new layout and two restarts. The eleven pictures it needed in that time all
came from its storage.

**What was noticed, and what was decided about it.** While the six pictures were fetched,
the one who tried it swiped to another screen, and the device did not answer until it was
done: it does not look at its touch screen while it fetches a picture or writes it. Decided
the same day: the screens are to be held in that time, on purpose, and the display is to say
so. A message, "Getting the backgrounds", with how far it is, is built for it
(`busy_message.h/.cpp`), and was seen on the device the same day (below).

**What it costs.** The six pictures are 54 KB, and take 74 KB of the storage's 10 MB, which
is kept in blocks of 4 KB. Writing one takes
0.4 to 0.75 seconds, in which the display stands still; that happens once for each picture,
ever.

**What this run did not try,** and what was tried on a computer only: a picture that is
taken out of the catalog, and is then removed from the device; the power cut in the middle
of a writing; a storage that is full.

### A device with an empty storage, and nineteen minutes left alone (1 January)

The program with the message was put on the device with the Arduino program's "Erase All
Flash Before Sketch Upload", which empties the device's storage: no layout, no reminders, no
pictures. That is a device on its first day. The device's text:

| On the clock | What the device wrote |
|---|---|
| at the start | "Pictures kept in the storage: 0", "the storage: 0 of 10235904 bytes in use", "No saved reminders yet", "No saved layout yet". Its first heartbeat says only `{"has":{"backgrounds_version":null}}` |
| 17:27:54 | The layout is fetched, and the reminders. The list of pictures: "6 picture(s): 6 to fetch". "The display says "Getting the backgrounds", and the screens are held" |
| 17:27:58 to 17:28:12 | The six pictures, one after each heartbeat, each fetched and kept. Writing one took 0.5 to 1.0 seconds |
| 17:28:12 | "Every picture of the list is in the storage". "The message is taken away, and the screens are free" |
| 17:28:15 | The first swipe, to the second screen |

From nothing to a device with its layout, its reminders and all its backgrounds: 18 seconds
after its first answered heartbeat, with the message on the display for all of them. The one
who tried it: "It worked really well". The text has no swipe in those 18 seconds, so that a
swipe is ignored under the message was not tried.

**Then the device was left alone,** plugged in, for 18.7 minutes, with nobody touching it:

| | |
|---|---|
| Heartbeats answered | 544 |
| Restarts | none |
| Requests that failed for lack of memory | none |
| Requests for a picture or for the list of pictures | none |
| Free inside the chip, at the heartbeat's line | 97.5 KB in the first quarter of the run, and 97.5 KB in the last; in 15 pieces at both ends |
| The graphics library's pool | 20.2 KB in use, the same at every heartbeat |
| The line that tries for a connection's two pieces | "both are there", once, at the start |

Nothing grows and nothing drifts in these 19 minutes: the memory at the end is the memory at
the beginning.

**What did happen in them, twice: the connection was gone for about a quarter of a minute.**
At 17:32 and at 17:41, three heartbeats in a row and the Voice page's questions between them
all failed in the way of "A fifth thing": the connection could not be opened within its
limit of time. The display showed the red "No connection" for about ten seconds each time,
and took it away by itself; the silence towards the server was 14 and 15 seconds, more than
the 8 after which the web app says "Device offline". This is not one lost packet: for a
quarter of a minute no connection could be opened at all. Where it was lost, the home
network or further on, the device cannot tell. It belongs to the work on the connection,
which is separate; it is written here because it is the first time that it was seen to show
on the display.

### The values by version and kept over a restart, on the device (2 January)

| What the device's text shows | |
|---|---|
| The first heartbeat of the new program | `"widget_values_version":null`: it has no values yet |
| The answer to a heartbeat | 365 bytes. With the same display and the values inside it, it was about 3,300 |
| The values | Fetched once, 2,157 bytes, and written to the storage; fetched a second time 14 seconds later, when the server named another version; and not again in the rest of the run |
| Writing to the storage | 0.4 and 0.7 seconds for the values, 0.4 and 0.6 for the time in step. So a change of the weather holds the display still for about a second, twice in this run |
| The device unplugged and plugged in again | "From the storage, no request: version ec40ecdbfd8f, last in step with the server 64 s ago", with the layout and all five backgrounds from the storage too, before there was Wi-Fi |

**That start got no Wi-Fi,** and the device showed its screens with their backgrounds and
values, and the red "No connection". That is the device doing what it was built for in
these two days: everything it needs to show is on it. Why there was no Wi-Fi is not in the
text: the device says "no Wi-Fi after 15 seconds" and no more. What the text does show is
that the Wi-Fi's signal had been weak in the minute before, −60 to −82 dBm, where it had
been −25 to −40 on the days before.

**What was found afterwards, and done about it.** The network in that run was a phone's,
and the phone had been far from the device. It was brought next to the device while the red
"No connection" showed, and the device did not join: the text has 81 heartbeats, close to
three minutes, that failed at once for lack of Wi-Fi, until the device was switched off and
on. This was seen once. The day before, a device that had started with no network at all
joined by itself half a minute after the network came (the run with the kept pictures). What
differed: then the network was absent and appeared; this time it was there, and very faint,
when the device started. A joining that fails in a weak signal can look to the Wi-Fi library
like a wrong password, which it does not try again; that would fit both days, and it is a
guess, because the program wrote nothing about the Wi-Fi after its start.

Two things were built for it (`wifi_on_the_board.h/.cpp`, `wifi_watch.h/.cpp`): the program
writes the Wi-Fi's own reason whenever a joining fails, so that a next time can be
understood; and when the device has been without Wi-Fi for half a minute, it starts the
connection again from the beginning by itself, whatever the library is doing.

**On the device, the same day.** The program with the two things was put on, and the
network was taken away and brought back twice:

| What was done | What the device wrote |
|---|---|
| The program was put on, with the phone that is the network put in another room on purpose, to make the signal weak | "Not connected: the network refused the password (the Wi-Fi's reason 202)", once, and right after it "connected, signal −51 dBm" |
| The network was taken away while the device ran | "No network of this name was found", again and again. The red "No connection". "None for 30 s: the connection is started again", and the same at 60, 90 and 120 seconds. Then, with the network back: "connected, signal −31 dBm", and the red went away. Nothing was switched off |
| The device was unplugged, and plugged in with no network | "No Wi-Fi after 15 seconds", the red, "none for 30 s: the connection is started again", and then "connected, signal −33 dBm": the red went away, and nothing was switched off |

So a device that starts with no Wi-Fi, or loses it, came back by itself both times that it
was tried.

**What the first line tells.** The password was right, as every connection before and after
shows. The phone was in another room, to make the signal weak as it had been in the morning;
once the device had joined, it measured −51 dBm. So this network does refuse a joining with
the reason "the password was refused" when nothing is wrong with the password, and it did so
here with the phone far away. The library tries
once more after a first failure, which is why the device joined a moment later; after a
second such refusal it takes the password for wrong, and stops. That is the guess of above,
now with one half of it seen: the reason does occur. Whether it is what happened in the
morning cannot be known any more, and with the connection started again every half minute
it no longer has to be.

**One thing that was put right in the lines themselves.** While the network was away the
device wrote two lines every two and a half seconds, 163 in this run: two reasons take
turns, "the network was not found" and the device's own leaving before it looks again, and
a line was held back only when the same reason came twice in a row. Each reason is now
counted by itself: the first time, and then every tenth.

### What comes next

In this piece of work:

1. The widgets' values are fetched only when their version has changed, kept in the
   device's storage, and shown by their age: built, to be tried on the device. Then the
   earlier way is taken out of the server.

Separately, afterwards: the connection, as one piece of work: "Connecting..." on the display
before the red "No connection", the kept connection, and the connection that is not opened
in time ("A fifth thing"); and a larger font for the clock, which the web app draws more than
twice as large as the device does.

*The results of the runs with the further steps are to be written here.*
