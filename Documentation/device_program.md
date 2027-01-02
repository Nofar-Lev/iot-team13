# The device's program

How `ESP32/smart_screen/smart_screen.ino` works. The server's side of every request is in
[server_api_for_the_device.md](server_api_for_the_device.md); this document does not repeat
it. Building and uploading: [arduino_setup.md](arduino_setup.md). Wiring:
[connection diagram](connection%20diagram/README.md).

## What it does

The board is a 480 × 320 touch screen lying on its side. It shows the screens designed in the
web app's editor (a clock, the date, today's reminders, a room sensor and more, on a
background picture), rings when a reminder's time comes, and tells the server what happened.
It keeps working without internet, from what it saved.

```text
            every 2 s                       when something is new
 board ── POST heartbeat ──► server     board ── GET layout / pictures / reminders ──► server
       ◄── time + what is newest ──          ◄── JSON / JPEG ──

            when a reminder rings / is snoozed / done / missed
 board ── POST reports ──► server  ──► web app shows "Ringing", "Snoozed until", "Done", "Missed"
```

The board always starts the conversation. The server never calls it.

## The main loop

`loop()` never waits with `delay()` (only a 5 ms pause), so the screen and the touch keep
working:

1. `lv_timer_handler()`: LVGL draws and reads the touch.
2. A touch on Done or Snooze, or a swipe, is handled here (the touch callback only sets a flag).
3. Reports that were just added are sent.
4. Every `ask_again_in_seconds` (2 s): one heartbeat.
5. The room sensor is read every 5 s.
6. 16 ms of sound is written when a reminder rings.

A one-second LVGL timer updates the clocks, the dates and the reminders list, and checks
whether a reminder should ring.

## The heartbeat

Every heartbeat sends what the board has, and reads the answer. What it has:
`has.layout_revision`, `has.reminders_up_to`, `has.widget_values_version` (the version of the
weather and the exchange rates it has, or `null`) and `has.backgrounds_version` (the list of
pictures that its storage holds completely, or `null`). **The answer carries marks of what
is newest, and no data:** the board fetches a thing only when its mark is not the one it
has. While nothing changes, a heartbeat is the only request the board makes.

- **The time:** `device_date` and `device_time` set the board's clock (`settimeofday`, no time
  zone applied) and are written to the DS3231.
- **The layout:** if `layout.revision` is not the one the board has, it fetches the layout.
- **The reminders:** if `complete_up_to` is not the same text the board has, it fetches them.
  It is kept as a string and compared only for "the same", never as a time.
- Then it sends any reports still waiting, and gets at most one background picture that a
  screen needs and that is not in working memory yet: from its own storage when the picture
  is kept there, and only otherwise from the server.
- **The weather and the exchange rates:** if `widget_values.version` is not the version the
  board has, it fetches them from their own address (`GET api/device/widget-values`), and
  takes the values and their version together, or neither: an answer that did not arrive
  whole changes nothing, and the next heartbeat says again that there is something newer
  (`widget_values.h/.cpp`). The answer is also written
  to the storage, as it came, so that the values are there after a restart. Until this, all the values
  came inside every heartbeat's answer, which made it more than 3,000 bytes long for a
  display with many widgets; it is under 500 now, whatever is on the display.
- **The list of pictures:** if `backgrounds.version` is not the list the storage holds, it
  fetches the list; at a later heartbeat, one picture of it that is missing ("Background
  pictures", below). Never more than one request for pictures after one heartbeat.

A failed request changes nothing: the board keeps what it has and tries again at the next
heartbeat. Every request prints its status to the Serial Monitor, and the answer when the
status is not 200.

**How an answer is read.** Every request reads its answer through one place
(`server_connection.h/.cpp`): it asks the connection for what has arrived, and when nothing
has, it sleeps for a few milliseconds and asks again, until the answer is whole or a limit
of time has passed (`answer_reading.h/.cpp`). An answer that did not arrive whole counts as
a request that failed. The library's own `getString()` is not used: it waits for the rest of
an answer in a loop that never sleeps, and with an answer that came in two pieces the chip's
watchdog restarted the board ([the investigation](the_device_glitches.md)). The reader knows
nothing of the network, so it is also tried on a computer, against an answer that comes late
or never (`ESP32/smart_screen_tests/`).

Every request also carries the header `X-Smart-Screen-Device`, by which the server knows that
it is the device's and takes it as a sign that the device is there.

## Time without internet

On start, before Wi-Fi, the board reads the **DS3231** clock (on its own I2C bus, `Wire1`,
IO17/IO18) and sets its clock from it. So it knows the time, and can ring, with no internet.
Every heartbeat then corrects both clocks. NTP is not used: it is blocked on the networks the
team tested.

If the clock unit has no time and there is no internet, the board shows `--:--` and rings
nothing until the first heartbeat.

## The Wi-Fi

The board joins the network at its start and waits up to 15 seconds for it; with or without
Wi-Fi it then goes on, with what it has in its storage. It is without a connection when the
network is away, and it shows so (the red "No connection"); when the network is there again,
the heartbeats are answered again and the red goes away.

**The program looks after the Wi-Fi itself, and says what happens to it**
(`wifi_on_the_board.h/.cpp`, with the rules in `wifi_watch.h/.cpp`):

- **When the board has been without Wi-Fi for half a minute, it starts the connection again
  from the beginning,** and again every half minute for as long as there is none. That is
  what switching the board off and on does for the Wi-Fi; nothing else of the board is
  restarted. The Wi-Fi library tries again by itself after most failures, and gives up after
  some, so the program does not leave it to the library alone.
- **Why a joining failed is written to the Serial Monitor, in words,** with the Wi-Fi's own
  number for the reason: the network was not found, the password was refused, the exchange
  of the password was not finished in time. A reason that repeats is written the first time
  and then every tenth time, so that a night without the network does not bury everything
  else.

Why this was added: on 2 January 2027 the board was started with its network very faint, and
stayed without Wi-Fi for minutes with the network right next to it, until it was switched off
and on. It was seen once; on the days before, a board that started with no network had joined
by itself when the network came. Nothing on the Serial Monitor said what the Wi-Fi was doing
in those minutes, so the cause is not known. With the two things above, such a case mends
itself, and says what it was.

On the board, the same day: the network was taken away while the board ran, and the board
was started once with no network. Both times it wrote that no network of this name was
found, started its connection again every half minute, joined when the network was back,
and took the red away, with nothing switched off. The first start also showed what such a
case can be: with the phone that is the network in another room, the network refused one
joining with "the password was refused", although the password was right, and accepted the
next.

The network's name and password are written into the program today (`secrets.h`).

## What is saved, and where

| What | Where | Survives a restart |
|---|---|---|
| The reminders (the server's JSON, as it came) | FFat file `/reminders.json` | Yes |
| The layout | FFat file `/layout.json` | Yes |
| Background pictures (the JPEG files, as they came) | FFat folder `/pictures`, each under its own file name | Yes. A picture is fetched from the server once |
| Background pictures (decoded, up to five) | PSRAM, by address | No: decoded again from the kept files at the start, with no request |
| Which list of pictures the storage holds completely | FFat file `/pictures.version` | Yes |
| The weather and the exchange rates, with their version and the lengths of time for an old value (the server's answer, as it came) | FFat file `/values.json` | Yes |
| When the device was last in step with the server about those values | FFat file `/values.in_step`, written when values were fetched and otherwise every quarter of an hour | Yes |
| Reports not yet received by the server | Memory (up to 50) | No |
| Brightness and volume | Memory, set on the device only | No |

## Today's reminders

The server sends rules ("every day at 08:00"); the board decides which are due today with
`isDueOn`, the rule of section 7 of the server's document:

1. The day is one of its days (`once` / `daily` / `weekly`).
2. It already existed at its time that day (the first 16 characters of `set_at`).
3. Not if it is in `cleared_today` for today.

On every start the program runs the **13 example cases** from the server's document and
prints `13 of 13 correct`. At midnight it works out the new day from the saved list, with
no request.

## Ringing and reports

When the clock reaches a due reminder's minute, a full-screen ringing view shows its time
and text with **Done** and **Snooze**, and the speaker plays a chime.

| Rule | Value (constant at the top of the file) |
|---|---|
| How long it rings | `RING_SECONDS` = 60 |
| How long a snooze is | `SNOOZE_SECONDS` = 300 |
| Most snoozes | `MOST_SNOOZES` = 3; on the 4th ring there is no Snooze button |

| Event | Report sent (`what`) |
|---|---|
| It starts ringing | `rang` |
| Snooze touched, or the minute ends with no touch | `snoozed`, with `until` = `HH:MM` |
| Done touched | `done`; it does not ring again today |
| The 4th ring ends with no touch | `missed`; it does not ring again today |

Each report has its own `id` (the device's time and a counter), the reminder's `id`, the day
it was due and the moment it happened. Reports are kept until the server lists their id in
`received` or `refused`. For a demonstration the three constants can be made small (ring
10 s, snooze 20 s).

## Drawing the layout

The layout is a grid of 6 × 4 cells of 80 px. A widget of size `WxH` at `col`, `row` is
drawn at x = col × 80, y = row × 80, 5 px inside its cells.

| Widget | On the board |
|---|---|
| `clock` | Floating text, as big as fits (font 48, or 24 when too wide); 12h/24h and seconds from its settings |
| `date` | Floating; short (`Wed 16 Dec`) or long (`WEDNESDAY` over `16 December`); smaller font when too wide |
| `reminders` | A card: `Today`, how many are to come, and up to 5 rows in order of time; passed ones in grey |
| `room_climate` | A card: `Room` and the DHT11's values, like `19.8°C  53%`; °F when its `units` say so |
| `exchange_rate` | A card with its two currencies and the rate, with two digits after the point, or `--` when the server has none. The rate is the one that was last fetched from the server (`widget_values.h/.cpp`, `exchange_rate_widget.h/.cpp`) |
| `weather` | A card with the picture of the sky, the temperature and the city; the `2x2` size also has the sky in words and the day's highest and lowest. All of it is what was last fetched from the server: the server names the picture and the words, and the program only draws them (`weather_widget.h/.cpp`). The eleven pictures are inside the program (`sky_pictures.h/.cpp`), so one is there at once. A temperature the server did not send shows `--`; until the first answer, the picture is the one of "loading" |
| An unknown type | An empty card |

**Background pictures.** Each JPEG (480 × 320, about 8.5 KB) is downloaded once, decoded
with JPEGDEC into 16-bit pixels in PSRAM (300 KB), and shown behind the widgets with an
`lv_image`. On the board a picture was ready in about 600 ms. Until it arrives, the
background is the plain colour `0x26324A`.

**A fetched picture is kept in the board's storage** (`kept_pictures.h/.cpp`). The program looks there before it asks the server, so a picture is
fetched once, and after a restart the pictures of the layout's screens are there before the
first screen is drawn, with or without internet. The rules:

- A picture is kept under its own file name, in the folder `/pictures`.
- It is written under another name first (`calm-sea.jpg.part`) and renamed when all of it is
  written, so that a power cut in the middle never leaves half a picture that looks like a
  whole one. What is left under such a name is removed at the next start.
- Only a picture that could be decoded is kept. A kept picture that cannot be decoded is
  removed, and fetched again.
- A picture that is kept is not written again: a picture never changes under its name.

These rules are tried on a computer, against a stand-in for the storage whose power is cut
at several points of a writing (`ESP32/smart_screen_tests/kept_pictures_test.cpp`). The
board's own storage is behind them in `picture_storage_on_the_board.h/.cpp`.

**The storage holds exactly the pictures that can be chosen in the web app**
(`picture_list.h/.cpp`). So a background that is
chosen in the editor shows at once, with nothing to fetch, and a picture that was taken out
is not kept for ever. The server has a list of all pictures, with a version:

1. With every heartbeat the board says which version of the list its storage holds
   completely, or that it holds none. The answer names the newest.
2. When the two differ, the board fetches the list.
3. It removes from its storage every picture that the list does not name. No screen can
   still need one: the server gives such a screen another background
   ([when the catalog changes](web_app_design_decisions/when_the_catalog_changes.md)).
4. It fetches the pictures it does not have, one after each heartbeat, and the pictures of
   its own screens before the others. For the six pictures of a board that was just set up
   that is about a quarter of a minute, once.
5. Only when every picture of the list is in the storage does it write the version down and
   say it in its heartbeats. A board that is switched off in the middle goes on saying the
   version it had, is told again, and fetches only what is still missing.
6. A list that the storage cannot take (it is full, or failing) is given up until the next
   start, so that the server is not asked for the same picture again and again. The pictures
   of the screens are then held in working memory only.

**While pictures are fetched, the display says so, and the screens are held**
(`busy_message.h/.cpp`). From the first picture that
has to come from the server until the last one is in the storage, a message is in the
middle of the display, "Getting the backgrounds", with how far it is, and a touch or a
swipe does nothing:

![The display dimmed, with a card in its middle: "Getting the backgrounds", and under it "3 of 6"](pictures/device_program/getting_the_backgrounds.png)

(Drawn on a computer by the board's own graphics library, from the program's file.)

This is decided, and is not a limit that was left in. Nobody should move through screens
that do not have their backgrounds yet. And the board cannot look at its touch screen anyway
while it fetches a picture or writes it to its storage, about two seconds for each: without
the message, a swipe in that time was simply lost, and the display looked stuck. The message
is drawn before the fetching begins. A reminder that rings is shown above it and works as
always. When a picture cannot be fetched, or the connection is lost, the message is taken
away and the device is used as it is; it tries again half a minute later. This happens when
a device is set up, and when a picture is added to the catalog, and at no other time.

On the board (1 January), with its storage emptied first: the message came up when the list
showed six pictures to fetch, stayed for the 18 seconds in which they were fetched and kept,
and went away by itself when the last one was in the storage.

While nothing changes, none of this makes a request: the heartbeat's answer names the
version the board already holds. These rules too are tried on a computer
(`ESP32/smart_screen_tests/picture_list_test.cpp`): a new board, one switched off in the
middle, a picture added, taken out and changed, and a storage that is full.

On the board (1 January): each of the six pictures was fetched once and kept; after a
restart the five screens' pictures came from the storage in about a quarter of a second
together, before the Wi-Fi was connected, and with no internet too; a background that was
newly chosen in the editor was on the display in 55 thousandths of a second, with no
request ([the investigation](the_device_glitches.md), "The pictures kept on the device").

**The weather and the exchange rates are kept over a restart, and an old value is shown by
its age** (`kept_values.h/.cpp`, `value_age.h/.cpp`).
While the board is in step with the server, nothing on it is old: it is in step at every
heartbeat whose answer names the version it has, and right after it fetched the values. A
board that has lost its connection, or was only just switched on and shows what it kept,
hears nothing. It then counts by itself from the last time it was in step:

| Out of step for | The weather widget shows | An exchange rate shows |
|---|---|---|
| less than 3 hours | what came | what came |
| 3 hours to a day | its picture, the words "Uncertain", and no numbers | what came |
| a day to four days | the picture of "unknown" and the words "Unknown" | what came |
| four days or more | the same | `--` |

- **The same value at the same age shows the same thing,** whether the board was switched
  off in between, lost its connection, or just went on running. A restart is not a case of
  its own.
- **The three lengths of time come from the server,** with the values, so that the rule is
  written in one place. They are the lengths the server uses itself
  ([the server's API](server_api_for_the_device.md), "when_out_of_step").
- **Two clocks, each for what it is good at.** While the board runs, the time out of step is
  counted by how long it has been running, which no setting of the clock disturbs. Over a
  restart, the moment it was last in step is kept in the storage as the clock's time; the
  board's clock unit keeps the time with no internet. When the clock is not known at a
  start, the age of what was kept is not known either, and it is shown as the oldest: a
  number that cannot be vouched for is not shown.
- **The moment in step is not written at every heartbeat:** that would be 43,200 writings a
  day, each of some tenths of a second. It is written when values were fetched, and otherwise
  every quarter of an hour, 96 times a day. So after a restart a value may count as up to a
  quarter of an hour older than it is, which is on the careful side.
- As soon as a heartbeat is answered with the version the board has, everything is shown as
  it came again.

The rules are tried on a computer (`ESP32/smart_screen_tests/value_age_test.cpp`,
`kept_values_test.cpp`), and what the widgets are then given by a program that runs the
board's own file. On the board (2 January): the values were fetched once and kept, and after
a restart they came from the storage, "last in step with the server 64 s ago", with no
request. That a value turns uncertain and unknown with its age was not tried on the board:
it takes hours without the server.

**Several screens.** A swipe left shows the next screen, a swipe right the one before, at
once. Dots at the bottom show which screen is on. Swipes are ignored while a reminder rings
or the settings panel is open. After a new layout, the board stays on the same screen.

## The room sensor

The DHT11's data pin is on P1 RX (GPIO44). It is read every 5 s; a failed reading keeps the
last good value. The values are shown on the device only: the server has no address for
them yet.

## The settings panel

The gear button (top right) slides down a panel with a brightness slider (backlight PWM on
GPIO 1, never fully dark), a volume slider for the chime, and a Test sound button. These
stay on the device; the server knows nothing about them.

## Known limits

- **The program has to be built with the project's `lv_conf.h`** (`ESP32/lv_conf.h`). Built
  with LVGL's usual settings it compiles and runs, and after some layouts were changed every
  request to the server fails, with "No connection" until the board is switched off and on:
  the graphics library then takes its memory from inside the chip, and leaves it in pieces
  too small for a secure connection, which needs two of about 17 KB each. With the project's
  file the library has a memory pool of its own, outside the chip, and the fault was not seen
  again ([the investigation](the_device_glitches.md), "A fourth thing"). That the library
  no longer takes the chip's memory was checked on the device: the chip's free memory stays
  at 97.4 KB whether one widget is on the screen or six, where every widget used to take
  about 1 KB of it. When a request
  fails, the board writes to the Serial Monitor what its secure connection reports and how
  its memory stands; with every heartbeat, how the chip's memory and the library's pool
  stand.

- The large
  weather widget writes the temperature in the big font only when it fits: three digits, or a
  temperature below zero, are written in the middle one.
- Hebrew reminder text shows as squares: LVGL's built-in fonts have no Hebrew letters. The
  server therefore refuses a reminder's text that is not in English letters, digits and signs.
- Waiting reports are kept in memory only, not across a restart.
- Each request opens a new `https` connection and briefly pauses the screen (about 0.5–1 s
  every 2 s); it was acceptable in testing.
- The board runs on USB-C only: the LiPo battery was removed for safety.

## How it was built

The program was built and tested on the board in steps, each adding one part and keeping
everything before it: the first heartbeat, the heartbeat loop, the clock in landscape with
the DS3231, the reminders, ringing and reports, and the layout in four pieces (positions,
widget settings, background pictures, swiping), then the room sensor. The hardware tests of
each part are in the hardware unit tests report.
