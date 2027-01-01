# The server's API for the device

**For whoever programs the device (the ESP32).** This is everything the device needs from the
server: which address to call, what to send, what comes back, what every field means, and
what to do with it.

**Status: the server's side is built and tested.** Every example below is what the server
really sends: a test compares each of them with the server, so this document cannot drift
away from it. The device's program, which uses all of it, is `ESP32/smart_screen/`; how it
works is in [device_program.md](device_program.md).

Contents:

1. [In short: the loop](#1-in-short-the-loop)
2. [Before you start](#2-before-you-start)
3. [The heartbeat](#3-the-heartbeat)
4. [The layout](#4-the-layout)
5. [A background picture](#5-a-background-picture)
6. [The reminders](#6-the-reminders)
7. [Which reminders are due today](#7-which-reminders-are-due-today)
8. [Reports: what became of a reminder](#8-reports-what-became-of-a-reminder)
9. [Three requests to try first](#9-three-requests-to-try-first)
10. [What the server does not provide yet](#10-what-the-server-does-not-provide-yet)
11. [What stays the same, and what may change](#11-what-stays-the-same-and-what-may-change)

## 1. In short: the loop

The device always starts. It asks, and the server answers. The server never calls the device:
it has no way to reach it.

```text
every 2 seconds:
    POST api/device/heartbeat          "I am here, and this is what I have"
        the answer says the time, and what is newest

    if the answer's layout revision is not the one I have:
        GET api/device/layout
        GET each background picture I do not have yet

    if the answer's "complete_up_to" is not the one I have:
        GET api/device/reminders

    if the answer's version of the widgets' values is not the one I have:
        GET api/device/widget-values

    if the answer's version of the list of backgrounds is not the one I have:
        GET api/device/backgrounds
        GET each background picture I do not have yet

when something becomes of a reminder (it rang, Done was pressed, it was snoozed):
    POST api/device/reports
```

That is all of it. The heartbeat is the device's only way to hear of a change, and it is also
how the web app knows that the device is there.

| The device wants to | It calls | Section |
|---|---|---|
| Say that it is there and what it has; hear the time and whether anything is new | `POST api/device/heartbeat` | 3 |
| Get the layout of its display | `GET api/device/layout` | 4 |
| Get what its weather and exchange rate widgets show | `GET api/device/widget-values` | 3 |
| Get a background picture | `GET` the address the layout or the list gives | 5 |
| Get the list of all the background pictures | `GET api/device/backgrounds` | 5 |
| Get the reminders | `GET api/device/reminders` | 6 |
| Say what became of a reminder | `POST api/device/reports` | 8 |

## 2. Before you start

### The address

Every address in this document comes after the address of the app:

```text
https://<the server>/iot-team-13/
```

So the heartbeat is at `https://<the server>/iot-team-13/api/device/heartbeat`. The server's
real address is not written in this repository; the team has it.

While you are trying things out, the server can also run on a laptop that is on the same
Wi-Fi or phone hotspot as the board. Then the address is
`http://<the laptop's address>:<port>/iot-team-13/`: plain `http`, with nothing to set up.
The server prints its address when it starts.

### https

Online, the server answers only over `https`. For now the device does not check the server's
certificate. In the Arduino core for the ESP32 that is one line, `setInsecure()` on the
secure client. Everything still travels encrypted; the device would also believe a fake
server, which for this project is accepted for now.

### Every request and every answer

- **An ordinary web request.** No cookies, no login, nothing to follow. One request, one
  answer.
- **What the device sends is JSON,** with the header `Content-Type: application/json`.
- **Every answer is JSON,** with its length given at the start (`Content-Length`). The
  pictures are the one exception: they are JPEG files.
- **The fields of an answer may come in any order.** Read them by name.
- **Ignore a field you do not know.** A later version of the server may add fields. It will
  not remove or rename the ones described here (section 11).
- **A reminder's text and a widget's text (the weather's city) hold
  English letters, digits and the signs of a keyboard only** (the characters from the space
  to `~`). The server refuses any other, because the device's font has no picture for them.
- **Other texts may hold any characters,** Hebrew included. In the JSON they can look like
  `ש`; a JSON library turns them back into letters.

### How big the answers are

| Answer | Size |
|---|---|
| Heartbeat, for a device that follows the widgets' values by their version (section 3) | about 400 bytes, whatever is on the display |
| Heartbeat, for a device that names no version | about 400 bytes, and about 200 more for each city and 80 for each pair of currencies of the layout. **With several cities it is longer than one network packet, about 1,400 bytes: see "Read a long answer with care" in section 3** |
| The widgets' values | about 100 bytes, and about 150 more for each city and 45 for each pair of currencies |
| The list of backgrounds | about 430 bytes for six pictures |
| Layout | usually 1 to 2 KB; about 10 KB if all five screens are full |
| Reminders | about 100 bytes, and up to 200 bytes for each reminder |
| A background picture | 8 to 11 KB |

### Two kinds of time

- **The device's time** is the time of day where the device is: `"08:00"`,
  `"2026-12-03T17:00:05"`. It has no time zone written on it. Every reminder is in this time,
  and so is everything the device reports.
- **The server's time** ends in `Z`: `"2026-12-03T13:40:02.000000Z"`. The device never reads
  it as a time and never compares it with its own clock. It only keeps it and sends it back,
  exactly as it came.

The device does not need any other source for the time: every heartbeat's answer says what
time it is.

### When something goes wrong

| Status | Meaning | What the device does |
|---|---|---|
| `200` | It worked | Reads the answer |
| `400` | The request was wrong. The answer says what, in a sentence written for you | Nothing: this is a bug to fix in the device's program |
| `404` | There is no such address | The same |
| `5xx`, or no answer at all | The server failed, or there is no connection | Keeps everything it has, goes on showing it, and tries again at the next heartbeat |

What a `400` looks like. The sentences are in `errors`, a list with one sentence or more:

<!-- example: error -->
```json
{
  "errors": [
    "\"reminders_up_to\" must be the \"complete_up_to\" that came with the reminders, as it is."
  ]
}
```

## 3. The heartbeat

```text
POST api/device/heartbeat
```

A heartbeat is sent because of the clock, and not because something happened: every 2
seconds, always. It does two jobs at once. The device says "I am here, and this is what I
have", and it hears what time it is and whether there is anything new to fetch. It never
carries the layout or the reminders themselves.

**What the device sends:**

<!-- example: heartbeat-request -->
```json
{
  "has": {
    "layout_revision": 1,
    "reminders_up_to": "2026-12-03T13:40:02.000000Z"
  }
}
```

| Field | What to put in it |
|---|---|
| `has.layout_revision` | The `revision` that came with the layout the device has now (section 4) |
| `has.reminders_up_to` | The `complete_up_to` that came with the list of reminders the device has now (section 6), exactly as it came |

All of it may be left out. A device that has just started and has nothing sends an empty
request, or `{}`. A part that is left out says nothing: the server goes on believing what it
knew.

**A device that keeps the widgets' values and the background pictures by their versions says
those versions too.** This is the way to build a device now; the request above, without them,
is how the first devices asked, and it is still answered (below).

<!-- example: heartbeat-request-by-version -->
```json
{
  "has": {
    "layout_revision": 1,
    "reminders_up_to": "2026-12-03T13:40:02.000000Z",
    "widget_values_version": "603b18b92d1c",
    "backgrounds_version": "081960075114"
  }
}
```

| Field | What to put in it |
|---|---|
| `has.widget_values_version` | The `version` that came with the widgets' values the device has now (below), exactly as it came. `null` while it has none yet |
| `has.backgrounds_version` | The `version` that came with the list of backgrounds the device last followed (section 5), exactly as it came. `null` while it has none yet |

Naming one of them at all, also with `null`, is what tells the server that the device follows
that thing by its version. A version is a short text; treat it as text, and only compare it.

**What comes back:**

<!-- example: heartbeat-answer -->
```json
{
  "api_version": 1,
  "now": {
    "server_time": "2026-12-03T15:43:58.000000Z",
    "device_date": "2026-12-03",
    "device_time": "17:43:58",
    "device_weekday": "thu",
    "utc_offset_minutes": 120
  },
  "layout": { "revision": 1 },
  "reminders": { "complete_up_to": "2026-12-03T13:40:02.000000Z" },
  "widget_values": {
    "weather": [
      {
        "city": "Haifa", "found": true, "state": "found", "as_of": "2026-12-03T17:43:58",
        "temperature_celsius": 23.0, "high_celsius": 26.0, "low_celsius": 17.0,
        "condition": "partly_cloudy", "condition_label": "Partly cloudy"
      }
    ],
    "exchange_rates": [
      { "from": "USD", "to": "ILS", "as_of": "2026-12-03T17:43:58", "rate": 3.7037 }
    ]
  },
  "ask_again_in_seconds": 2
}
```

**What comes back for a device that named the two versions** is the same, with the newest
version of each in place of the values:

<!-- example: heartbeat-answer-by-version -->
```json
{
  "api_version": 1,
  "now": {
    "server_time": "2026-12-03T15:43:58.000000Z",
    "device_date": "2026-12-03",
    "device_time": "17:43:58",
    "device_weekday": "thu",
    "utc_offset_minutes": 120
  },
  "layout": { "revision": 1 },
  "reminders": { "complete_up_to": "2026-12-03T13:40:02.000000Z" },
  "widget_values": { "version": "603b18b92d1c" },
  "backgrounds": { "version": "081960075114" },
  "ask_again_in_seconds": 2
}
```

This answer is the same few hundred bytes whatever is on the display.

| Field | What it means | What the device does with it |
|---|---|---|
| `api_version` | The version of everything in this document. It is `1` | Nothing, for now (section 11) |
| `now.device_date` | Today's date where the device is | Sets its clock |
| `now.device_time` | The time of day where the device is, to the second | Sets its clock. Reminders' times are in this time |
| `now.device_weekday` | The day of the week: `sun`, `mon`, `tue`, `wed`, `thu`, `fri` or `sat` | Uses it to tell which weekly reminders are due (section 7) |
| `now.utc_offset_minutes` | How far the device's time is from world time, right now. It changes twice a year | Needs it only if it also takes the time from somewhere else, in world time |
| `now.server_time` | The server's own time | Nothing |
| `layout.revision` | A number that grows by one whenever a layout is saved in the web app | If it is not the revision of the layout the device has: fetches the layout (section 4) |
| `reminders.complete_up_to` | The time of the last change to any reminder. Before any reminder was ever added it is an empty text, `""` | If it is not the one that came with the list the device has: fetches the reminders (section 6) |
| `widget_values.version` | For a device that named `has.widget_values_version`: the version of what its weather and exchange rate widgets show. It changes when something on the screen would change: another temperature, another sky, nightfall, another city on the display. It does not change when the same values are fetched again | If it is not the version of the values the device has: fetches the values (below) |
| `widget_values` with `weather` and `exchange_rates` | For a device that named no version: the values themselves, with every answer | Shows them in the widgets (below) |
| `backgrounds.version` | Only for a device that named `has.backgrounds_version`: the version of the list of all the background pictures. It changes when a picture is added, taken away or replaced | If it is not the version of the list the device last followed: fetches the list (section 5) |
| `ask_again_in_seconds` | How long to wait before the next heartbeat | Waits that long. The number may have a fraction |

**Compare for "the same", not for "bigger".** The device asks "is this the one I have?",
never "is this later than mine?".

**Do not build the 2 seconds into the device.** Wait as long as `ask_again_in_seconds` says.
Then the pace can be changed on the server, on the day of a presentation too, without
programming the device again.

**What the heartbeat does on the server:**

- The web app says "Device online". When no heartbeat has come for 8 seconds, it says "Device
  offline". Nobody has to tell the server that the device was unplugged; the silence says it.
  Any other request of the device counts like a heartbeat for this, if it carries the header
  `X-Smart-Screen-Device` with any value: put it on every request, and the device does not
  look gone while it fetches something or sends a recording.
- The web app knows what the device has. While the device does not have a change yet, the
  web app says "Sending 1 change to the device", and stops saying it when a heartbeat shows
  that the device has it.

**How quick it is.** A change made in the web app reaches the device within 2 seconds (the
next heartbeat). The web app knows that it arrived within 4 seconds: the device says what it
has in the heartbeat after the one in which it fetched.

**Keep one connection for the heartbeats,** if you can, so that each one does not start from
nothing: opening a new `https` connection can take a second or more on an ESP32. The Arduino
library `HTTPClient` has `setReuse(true)` for it.

### The values of the widgets

Two kinds of widget show something that changes by itself in the world: the weather in a
city, and an exchange rate. **The device never asks a weather service or a bank.** The server
knows from the layout which cities and which currencies the device needs, and fetches them
when it sees fit.

```text
GET api/device/widget-values
```

**The device fetches the values when the heartbeat's `widget_values.version` is not the
version it has,** and at no other time. Nothing is sent with the request.

<!-- example: widget-values -->
```json
{
  "version": "603b18b92d1c",
  "weather": [
    {
      "city": "Haifa",
      "condition": "partly_cloudy", "condition_label": "Partly cloudy",
      "temperature_celsius": 23.0, "high_celsius": 26.0, "low_celsius": 17.0
    }
  ],
  "exchange_rates": [
    { "from": "USD", "to": "ILS", "rate": 3.7037 }
  ],
  "when_out_of_step": {
    "weather_uncertain_after_seconds": 10800,
    "weather_unknown_after_seconds": 86400,
    "rate_unknown_after_seconds": 345600
  }
}
```

**What the device does:** it shows the values, keeps them, and from then on says this
`version` in `has.widget_values_version`. It counts the version as its own only when the
whole answer has arrived and been read: an answer that was cut off is thrown away, and the
device goes on saying the version it had. Then nothing is lost if it is switched off in the
middle: the next heartbeat names the newer version again, and it fetches again.

**When the device has not been in step with the server for a long time,** because it has no
connection or was only just switched on, a value it kept is old, and the device shows it by
its age. It is in step at every heartbeat whose answer names the version the device has, and
right after it fetched the values; it remembers that moment, and counts from it by its own
clock. How long a value may be shown comes with the values, in `when_out_of_step`:

| Field | What the device shows, that long after it was last in step |
|---|---|
| `weather_uncertain_after_seconds` | The weather's picture as it was, the words "Uncertain", and no numbers. 3 hours |
| `weather_unknown_after_seconds` | The picture `unknown`, the words "Unknown", and no numbers. A day |
| `rate_unknown_after_seconds` | An exchange rate as `--`. Four days: a rate is set once on a working day, and Friday's is still the rate on Monday morning |

These are lengths of time and not moments, on purpose. The weather may stay the same for
hours, and then nothing new is sent: the version does not change. A moment such as "unsure
from 14:00" would pass, and a device that is in step every two seconds would call its weather
uncertain. Counted from the last time in step, that cannot happen.

They are the server's own rule for a value that grew old, which it applies to what it sends
(the table further down); they are handed over so that the rule is written in one place.
They are part of what `version` is made from: when the rule changes, the version changes, and
every device fetches again and follows it.

**The earlier way, which is still answered, and will not be for long.** It is taken out of
the server once the device's program asks by version: do not build on it. A device that names no
`has.widget_values_version` gets the values inside the answer to every heartbeat, in
`widget_values`, with three more fields in each entry that only the web app uses. It takes
them from there and shows them; if a heartbeat fails, it keeps the ones it has. This is how
the first devices worked. It makes the answer long, and a long answer needs care:

**Read a long answer with care.** An answer of more than about 1,400 bytes arrives in two
pieces, and the second may be late. The Arduino library's `HTTPClient::getString()` waits for
it in a loop that never pauses and has no limit of time. On an ESP32 that starves the chip's
idle task, and after five seconds its watchdog restarts the device. We had twenty such
restarts in 37 minutes ([the investigation](the_device_glitches.md)). Read the answer
yourself from the connection: when nothing has arrived, sleep for a few milliseconds and try
again, and give up after a limit of time. Following by version keeps the heartbeat's answer
short, so that this hardly ever comes up; the careful reading makes it harmless when it does.

**How a widget finds its values:** by what it is set to. A weather widget whose `city` is
`Haifa` takes the entry of `weather` whose `city` is `Haifa`, and an exchange rate widget takes
the entry of `exchange_rates` with its `from` and its `to`. Each thing is there once, also
when two widgets ask for it. A widget with no entry, or with a value that is `null`, shows
`--`.

| Field | What it means |
|---|---|
| `weather` (inside `widget_values` in the earlier way) | One entry for each city of the layout's weather widgets |
| `city` | The city, written exactly as in the widget's setting |
| `found` | Only in the earlier way. `true`: the weather service knows this city. `false`: it knows no city of this name. `null`: not known |
| `state` | Only in the earlier way. The same in more detail, for the web app's editors: `found`, `not_found`, `checking` (the first answer is on its way) or `could_not_check` (the weather service does not answer). The device does not need it |
| `as_of` | Only in the earlier way. When the server fetched the weather, in the device's time. `null` if there is none |
| `temperature_celsius` | The temperature now, **always in Celsius**, or `null`. A widget set to `fahrenheit` shows `C × 9 / 5 + 32` |
| `high_celsius`, `low_celsius` | Today's highest and lowest, in Celsius, or `null`. The `2x2` size shows them |
| `condition` | **Which picture to draw.** Always there, never `null`. One of the eleven names below |
| `condition_label` | **The words to write** in the `2x2` size, as they are: "Partly cloudy", "Light rain", "Uncertain", "Unknown". Always there |
| `exchange_rates` (inside `widget_values` in the earlier way) | One entry for each pair of currencies of the layout's exchange rate widgets |
| `from`, `to` | The two currencies, as in the widget's settings |
| `rate` | How many of `to` one of `from` is worth: the number the widget shows. It is the European Central Bank's rate, which is set once on every working day |

#### The weather: draw the picture, write the words, show the numbers

**The server decides everything about the weather, and the device only draws.** For each city
it sends the name of a picture, the words, and three temperatures. The device does not work
out whether it is day or night, how old the weather is, or what to say when there is none.

| `condition` | The picture |
|---|---|
| `sunny` | A sun with rays |
| `clear_night` | A thin crescent moon |
| `partly_cloudy` | A sun behind a cloud |
| `partly_cloudy_night` | A moon behind a smaller cloud |
| `cloudy` | A cloud |
| `foggy` | A cloud over two lines of mist |
| `rainy` | A cloud with drops of rain |
| `snowy` | A cloud with dots of snow |
| `stormy` | A cloud with a bolt of lightning |
| `loading` | A cloud with three dots in it: the first answer for this city is on its way |
| `unknown` | A cloud with a question mark in it: nobody knows the weather there |

The drawings of the web app are in `web_app/iot-team-13/static/js/common/icons.js`, each as
a few shapes on a 48 by 48 square: the same shapes can be drawn on the device.

**A `condition` that the device has no picture for is drawn as `cloudy`.** The server may
name a new picture one day, and a device that was programmed before then must not break, or
show nothing: a cloud, and the words that came with it.

**A temperature that is `null` shows `--`.** With `loading` and `unknown` all three are
`null`. They are also `null`, with a picture of the sky and the words "Uncertain", when the
weather service has not answered for three hours: the sky of three hours ago is still a fair
guess, and a number of three hours ago is not. When `high_celsius` or `low_celsius` is
`null`, the `2x2` size leaves the line of the high and the low empty.

**Day and night come from the server.** The same clear sky is `sunny` until the sun sets in
that city and `clear_night` after it. The device never has to know when that is.

| What the server knows | `condition` | `condition_label` | Temperatures |
|---|---|---|---|
| The weather, less than 3 hours old | the sky, by day or by night | the sky's words | numbers |
| The weather, 3 hours to a day old | the same | "Uncertain" | `null` |
| No weather for a day or more, or none in the first 10 seconds | `unknown` | "Unknown" | `null` |
| The first answer is on its way (up to 10 seconds) | `loading` | "Loading..." | `null` |
| No city of this name | `unknown` | "City not found" | `null` |

#### An exchange rate

**A `rate` that is `null`** means "not known": the server has only just started, or the bank's
service does not answer and the rate that the server had is more than four days old. The
widget shows `--`, and the next heartbeat may bring the rate.

## 4. The layout

```text
GET api/device/layout
```

What the device draws: the screens, the background of each, and the widgets on it. It is the
layout that was last **saved** in the web app. Work in the editor that has not been saved yet
never reaches the device.

Fetch it when the heartbeat's `layout.revision` is not the revision of the layout the device
has.

<!-- example: layout -->
```json
{
  "revision": 1,
  "grid": { "columns": 6, "rows": 4, "cell_pixels": 80 },
  "screens": [
    {
      "background": { "id": "calm-sea", "address": "static/backgrounds/calm-sea.jpg" },
      "widgets": [
        {
          "type": "clock", "size": "4x2", "col": 1, "row": 0,
          "settings": { "format": "24h", "show_seconds": false }
        },
        {
          "type": "reminders", "size": "4x2", "col": 0, "row": 2,
          "settings": {}
        },
        {
          "type": "weather", "size": "2x1", "col": 4, "row": 2,
          "settings": { "city": "Haifa", "units": "celsius" }
        },
        {
          "type": "exchange_rate", "size": "2x1", "col": 4, "row": 3,
          "settings": { "from": "USD", "to": "ILS" }
        }
      ]
    }
  ]
}
```

| Field | What it means | What the device does with it |
|---|---|---|
| `revision` | Which version of the layout this is. `0` is the layout the app starts with, before anything was saved | Keeps it, sends it in `has.layout_revision`, and compares it with the heartbeat's |
| `grid.columns`, `grid.rows` | The display is a grid of 6 columns and 4 rows | Places every widget by its cell |
| `grid.cell_pixels` | How wide and how high a cell is, in pixels. With the grid above, a cell is 80 pixels and the display is 480 by 320, lying on its side | |
| `screens` | One to five screens, in the order they are swiped through | Shows the first, and lets the user move between them |
| `screens[].background.id` | The background's short name | Nothing; it is there to read in a log |
| `screens[].background.address` | Where the picture is, after the address of the app. Always one of the pictures of `GET api/device/backgrounds`: a screen whose background was taken out of the web app is given another one by the server, in a layout with a new revision. (`null` would mean a picture the server does not have; it is not expected) | Fetches it if it does not have it (section 5) |
| `screens[].widgets` | The widgets of the screen, in no particular order. They never overlap and never stick out of the grid: the server checks that before a layout is saved | Draws each one |
| `widgets[].type` | Which kind of widget (the table below) | Draws that kind |
| `widgets[].size` | Its width and height in cells, as `"4x2"`: 4 columns wide, 2 rows high | |
| `widgets[].col`, `widgets[].row` | The cell of its top left corner. The first column and the first row are `0` | |
| `widgets[].settings` | The widget's own settings (the table below) | Follows them |

**The widgets:**

| `type` | Sizes | Settings |
|---|---|---|
| `clock` | `2x1`, `4x2` | `format`: `"24h"` or `"12h"`. `show_seconds`: `true` or `false`. The clock has no setting for the time itself: it always shows the device's own clock, which the heartbeat sets |
| `date` | `2x1` | `style`: `"short"` is one line, "Thu 3 Dec"; `"long"` is two lines, "Thursday" above "3 December" |
| `weather` | `2x1`, `2x2` | `city`: a name of up to 24 characters. `units`: `"celsius"` or `"fahrenheit"` |
| `exchange_rate` | `2x1` | `from`: `"USD"`, `"EUR"` or `"GBP"`. `to`: `"ILS"`, `"USD"` or `"EUR"` |
| `room_climate` | `2x1` | `units`: `"celsius"` or `"fahrenheit"` |
| `reminders` | `4x2` | None. It shows today's reminders (sections 6 and 7) |

The layout says where a widget is and how it is set. It does not say what the widget shows:
the temperature, the exchange rate. Those values have an address of their own
(section 3, "The values of the widgets").

## 5. A background picture

```text
GET <the address the layout gives>          for example: GET static/backgrounds/calm-sea.jpg
```

The address comes after the address of the app, like every other:
`https://<the server>/iot-team-13/static/backgrounds/calm-sea.jpg`.

The answer is the picture itself: a JPEG file of 480 by 320 pixels, between 8 and 11 KB.

**Keep it, and do not fetch it again.** A picture never changes under the same address: a
background that is changed gets a new file name. So the address is all the device needs to
remember in order to know that it has the picture.

### All the pictures there are

```text
GET api/device/backgrounds
```

The layout names only the pictures its screens use. This gives every picture that can be
chosen in the web app, so that a device can keep them all:

<!-- example: backgrounds -->
```json
{
  "version": "081960075114",
  "backgrounds": [
    { "id": "soft-hills",   "address": "static/backgrounds/soft-hills.jpg" },
    { "id": "night-sky",    "address": "static/backgrounds/night-sky.jpg" },
    { "id": "calm-sea",     "address": "static/backgrounds/calm-sea.jpg" },
    { "id": "morning-mist", "address": "static/backgrounds/morning-mist.jpg" },
    { "id": "lavender",     "address": "static/backgrounds/lavender.jpg" },
    { "id": "forest",       "address": "static/backgrounds/forest.jpg" }
  ]
}
```

| Field | What it means |
|---|---|
| `version` | The version of this list. The heartbeat's answer names it in `backgrounds.version`, for a device that says which one it has |
| `backgrounds` | Every background picture there is, in the order the web app shows them |
| `id` | The picture's short name, the one a screen of the layout has in `background.id` |
| `address` | Where the picture is: the same address the layout gives for a screen that uses it |

**Keep all of them in the device's storage, and fetch each one once.**

- **Why all, and not only the ones on the display:** a background that is chosen in the web
  app then shows at once, with nothing to fetch; the backgrounds are there after a restart,
  and with no internet.
- **When to fetch the list:** when the heartbeat's `backgrounds.version` is not the version of
  the list the device last followed. On a device that has just been set up that is at its
  first heartbeat, and the device then fetches every picture.
- **What to do with it:** fetch each picture whose address the device does not have, one at a
  time. Keep a picture only when all of it arrived: the answer says its length, and write
  it under another name first, renamed when it is whole, so that a power cut never leaves
  half a picture that looks like a whole one. Delete a kept picture that the list no longer
  names. No screen can still need it: the server gives such a screen another background,
  and the layout's new revision arrives with the same heartbeat.
- **When to say the new version:** only when every picture of the list is kept. Until then
  the device goes on saying the version it had, and the next heartbeat tells it again that
  there is something to fetch. So a device that is switched off in the middle loses nothing.

A new picture reaches every device this way, without a new program on any of them.

## 6. The reminders

```text
GET api/device/reminders
```

Every reminder there is, as a **rule**: "Morning pills, every day at 08:00". The server does
not say which reminders are due today. The device works that out by itself (section 7), so
that it goes on ringing when there is no internet, after midnight too.

Fetch them when the heartbeat's `reminders.complete_up_to` is not the one that came with the
list the device has.

<!-- example: reminders -->
```json
{
  "complete_up_to": "2026-12-03T13:40:02.000000Z",
  "reminders": [
    {
      "id": "Yy_B_FT_",
      "text": "Water the plants",
      "time": "17:00",
      "repeat": { "kind": "weekly", "days": ["sun", "wed", "thu", "sat"] },
      "icon": "water",
      "set_at": "2026-12-01T09:12:00"
    },
    {
      "id": "eejpryZh",
      "text": "Morning pills",
      "time": "08:00",
      "repeat": { "kind": "daily" },
      "icon": "pill",
      "set_at": "2026-12-02T22:00:30"
    },
    {
      "id": "k3Lm0pQz",
      "text": "Dentist",
      "time": "14:30",
      "repeat": { "kind": "once", "date": "2026-12-09" },
      "icon": "calendar",
      "set_at": "2026-12-03T11:05:10"
    }
  ],
  "cleared_today": { "date": "2026-12-03", "reminder_ids": ["eejpryZh"] }
}
```

| Field | What it means | What the device does with it |
|---|---|---|
| `complete_up_to` | Up to when this list is complete, in the server's time | Keeps it with the list, sends it in `has.reminders_up_to`, and compares it with the heartbeat's |
| `reminders` | Every reminder. Always the whole list, in the order the reminders were added | **Replaces** the list it had with this one. A reminder that is not in it any more was removed |
| `id` | The reminder's name for programs. It never changes | Uses it in its reports (section 8) |
| `text` | What to show: up to 25 characters, English letters, digits and signs | Shows it |
| `time` | The time of day it is for, in the device's time, as `"HH:MM"` | Rings then, on the days it is due |
| `repeat.kind` | `"once"`: on one date, in `repeat.date`. `"daily"`: every day. `"weekly"`: on the days of the week in `repeat.days` | Tells on which days the reminder is due (section 7) |
| `icon` | One of eight names: `bell`, `pill`, `phone`, `meal`, `water`, `bed`, `calendar`, `heart` | Draws the picture of that name |
| `set_at` | Since when the reminder has its time and its repeat, in the device's time | Needs it for one rule of section 7 |
| `cleared_today.date` | The day the list below is about, in the device's date | |
| `cleared_today.reminder_ids` | The reminders whose item was taken out of that day's list in the web app, with the small X. The reminders themselves stay | On that day, does not show or ring them. On any other day, ignores this list |

**The whole list, every time.** The device never adds one reminder or removes one. It throws
away its list and keeps the new one. So its list can never drift away from the server's.

**Keep the list where it survives a restart,** with its `complete_up_to`, so that a device
that is switched on with no internet still has its reminders.

## 7. Which reminders are due today

The server sends rules. The device decides, every day, which of them are due. These are the
rules, and they are the same ones the web app follows.

**A reminder is due on a day when both are true:**

1. **The day is one of its days.**
   - `"once"`: the day is `repeat.date`.
   - `"daily"`: every day.
   - `"weekly"`: the day's weekday is in `repeat.days`. The names are `sun`, `mon`, `tue`,
     `wed`, `thu`, `fri`, `sat`, the same ones the heartbeat gives in `now.device_weekday`.
2. **The reminder had been set by its time on that day.** Take the day at the reminder's
   `time`, and compare it with `set_at` with its seconds dropped. The reminder is due if its
   time is not earlier than that.
   This rule is about the day a reminder is added or moved. A reminder that is set at ten in
   the evening for eight every morning has nothing for this morning: at eight it did not
   exist, so nothing was missed. Its first time is tomorrow's.

**And it is not shown or rung on that day** if the day is `cleared_today.date` and the
reminder's id is in `cleared_today.reminder_ids`.

Examples, to check a program against. Each says whether the reminder is due on the day:

<!-- example: due-examples -->
```json
[
  { "time": "08:00", "repeat": { "kind": "daily" }, "set_at": "2026-12-02T22:00:30",
    "day": "2026-12-02", "due": false, "why": "it was set at 22:00, after 08:00 of that day" },
  { "time": "08:00", "repeat": { "kind": "daily" }, "set_at": "2026-12-02T22:00:30",
    "day": "2026-12-03", "due": true, "why": "every day, from the day after it was set" },

  { "time": "17:00", "repeat": { "kind": "weekly", "days": ["sun", "wed", "thu", "sat"] }, "set_at": "2026-12-01T09:12:00",
    "day": "2026-12-01", "due": false, "why": "a Tuesday, which is not one of its days" },
  { "time": "17:00", "repeat": { "kind": "weekly", "days": ["sun", "wed", "thu", "sat"] }, "set_at": "2026-12-01T09:12:00",
    "day": "2026-12-02", "due": true, "why": "a Wednesday" },
  { "time": "17:00", "repeat": { "kind": "weekly", "days": ["sun", "wed", "thu", "sat"] }, "set_at": "2026-12-01T09:12:00",
    "day": "2026-12-04", "due": false, "why": "a Friday" },
  { "time": "17:00", "repeat": { "kind": "weekly", "days": ["sun", "wed", "thu", "sat"] }, "set_at": "2026-12-01T09:12:00",
    "day": "2026-12-05", "due": true, "why": "a Saturday" },

  { "time": "14:30", "repeat": { "kind": "once", "date": "2026-12-09" }, "set_at": "2026-12-03T11:05:10",
    "day": "2026-12-08", "due": false, "why": "the day before its date" },
  { "time": "14:30", "repeat": { "kind": "once", "date": "2026-12-09" }, "set_at": "2026-12-03T11:05:10",
    "day": "2026-12-09", "due": true, "why": "its date" },
  { "time": "14:30", "repeat": { "kind": "once", "date": "2026-12-09" }, "set_at": "2026-12-03T11:05:10",
    "day": "2026-12-10", "due": false, "why": "its date has passed" },

  { "time": "21:00", "repeat": { "kind": "daily" }, "set_at": "2026-12-03T21:00:40",
    "day": "2026-12-03", "due": true, "why": "set at 21:00:40 for 21:00: the minute it was set in still counts" },
  { "time": "21:00", "repeat": { "kind": "daily" }, "set_at": "2026-12-03T21:01:00",
    "day": "2026-12-03", "due": false, "why": "set at 21:01, a minute after its time" },
  { "time": "07:00", "repeat": { "kind": "weekly", "days": ["thu"] }, "set_at": "2026-12-03T09:00:00",
    "day": "2026-12-03", "due": false, "why": "a Thursday, but it was set at 09:00, after 07:00" },
  { "time": "07:00", "repeat": { "kind": "weekly", "days": ["thu"] }, "set_at": "2026-12-03T09:00:00",
    "day": "2026-12-10", "due": true, "why": "the Thursday after" }
]
```

**More that follows from the rules:**

- **At midnight there is nothing to fetch.** The device works out the new day from the list
  it has. `cleared_today` is about yesterday by then, so it is ignored.
- **A one-time reminder whose date has passed can be dropped.** The server drops it too, and
  does not announce it: `complete_up_to` does not move for it.
- **A reminder's minute.** A reminder for 08:00 rings at 08:00:00. The web app treats the
  whole minute, up to 08:00:59, as "its time has not passed yet".

## 8. Reports: what became of a reminder

```text
POST api/device/reports
```

A reminder rings on the device, and it is on the device that Done is pressed. So only the
device knows what became of it, and it tells the server. The web app shows it.

Send a report when something happens. If there is no connection, keep it and send it when
the connection is back.

**What the device sends:** a list, with one report or with several.

<!-- example: reports-request -->
```json
{
  "reports": [
    {
      "id": "a1",
      "reminder_id": "eejpryZh",
      "date": "2026-12-03",
      "what": "done",
      "at": "2026-12-03T08:02:10"
    },
    {
      "id": "a2",
      "reminder_id": "Yy_B_FT_",
      "date": "2026-12-03",
      "what": "snoozed",
      "at": "2026-12-03T17:00:05",
      "until": "17:10"
    }
  ]
}
```

| Field | What to put in it |
|---|---|
| `id` | Any text of up to 64 characters that the device makes up, different for every report: a counter is enough |
| `reminder_id` | The `id` of the reminder, as it came in the list |
| `date` | The day the reminder was due, in the device's date. A reminder repeats, so its id alone does not say which day's ring this is about. For a reminder that was snoozed past midnight it is still the day it first rang |
| `what` | What happened: one of the four words below |
| `at` | When it happened, on the device's clock, to the second, with no time zone |
| `until` | Only for `"snoozed"`: the time of day it will ring again, as `"HH:MM"` |

| `what` | When to send it | What the web app then says |
|---|---|---|
| `"rang"` | The reminder started to ring | "Ringing" |
| `"snoozed"` | Someone asked to be reminded again later | "Snoozed until 17:10" |
| `"done"` | Done was pressed | "Done" |
| `"missed"` | It rang, nobody answered, and the device gave up | "Missed" |

Until the device reports something about a reminder whose time has passed, the web app says
"Unknown". It never assumes "Missed" by itself.

**What comes back:**

<!-- example: reports-answer -->
```json
{
  "received": ["a1", "a2"],
  "refused": []
}
```

The answer names the reports by their ids. `received` are the ones the server kept, or had
kept before. `refused` are the ones it did not understand, each with its `id` and a sentence
that says why, in `problem`. A refused report that had no usable id has `null` there.

<!-- example: reports-refused -->
```json
{
  "received": ["a3"],
  "refused": [
    { "id": "a4", "problem": "\"what\" must be one of: \"rang\", \"snoozed\", \"done\", \"missed\"." }
  ]
}
```

**The rule for the device: keep a report until its id comes back, in either list. Then drop
it.**

- If no answer came (no connection, the server failed), every report is kept, and sent again
  later.
- A report that is sent twice counts once, so sending again is always safe.
- A refused report is dropped too. Sending it again would get the same answer; it is a bug
  to fix in the device's program.

**More to know:**

- **The last thing that happened counts.** With several reports about one reminder, the web
  app shows the one with the latest `at`, whatever order they were sent in.
- **A report can be late.** A Done that was pressed on Wednesday with no internet, and sent
  on Thursday, is written into Wednesday's record.
- **A report is not a heartbeat.** It does not make the device "online", and it is not a
  reason to skip the next heartbeat.
- **At most 100 reports in one request.** A request with more, or one that is not a list of
  reports at all, is answered with `400`.
- **Not decided yet, and not the server's to decide:** how long a snooze is, how many are
  allowed, and when the device gives up on a ringing reminder and calls it missed. The
  reports carry whatever the team decides.

## 9. Three requests to try first

Before writing the device's program, try the server by hand. Put the address of the app
where it says `<app>`.

**1. The layout, in a browser.** Open `<app>/api/device/layout`. The answer of section 4
appears as text.

**2. The reminders, in a browser.** Open `<app>/api/device/reminders`. Add a reminder in the
web app, load the address again, and it is in the list.

**3. A heartbeat, from a terminal.** A browser cannot send it, because it is a `POST`.

```text
curl -X POST <app>/api/device/heartbeat
```

In PowerShell on Windows: `Invoke-RestMethod -Method Post <app>/api/device/heartbeat`.

The answer of section 3 appears. Now look at the web app's home page: it says "Device online"
for 8 seconds, and then "Device offline" again. That was the whole proof that the server
hears a device.

Then do the same three from the board, in this order: a `GET` that prints the answer, then
the heartbeat every 2 seconds with the web app saying "Device online" for as long as the
board is plugged in, then reading the JSON.

## 10. What the server does not provide yet

- **The room's temperature and humidity** come from a sensor on the device. If the web app is
  to show them, the device will report them, and that has no address yet either.
- **Which device is which.** Today there is one device, and nobody is asked who they are.
  Whoever calls these addresses is "the device".
- **Reminders that are added on the device itself.** They are added in the web app only.
- **News without asking.** The server has a connection that stays open, on which it sends
  news to the web pages. It is not for the device: the device hears of everything through
  its heartbeat.

## 11. What stays the same, and what may change

- **The addresses and the fields of this document stay.** None will be removed or renamed
  while `api_version` is `1`.
- **Fields may be added.** That is why the device ignores a field it does not know.
- **New kinds may be added:** a new widget `type`, a new `icon`. A device that meets one it
  does not know should leave it out, or draw a plain mark, and go on.
- **If something ever has to change in a way an older device could not read,** `api_version`
  goes up, and this document says what changed.
