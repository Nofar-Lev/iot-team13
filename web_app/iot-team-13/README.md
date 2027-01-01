# web_app

The web app that manages the smart screen, and the server code behind it.

The working pieces are the **home page**, the **display editor** and the **reminders**. In
the editor the user decides what the device shows by putting widgets onto a picture of its
screen, and the device redraws when they save. On the home page the user adds reminders, sees
them, changes them and removes them, and the device shows today's. The app works in a desktop
browser and on a phone. The server also has the addresses that the real device, the ESP32,
calls. The device's own program is not written yet, so a web page plays the part of the
device.

The editor can be open in several places, and only one of them is in use at a time. Unsaved
work is kept on the server as a draft, so a closed tab or a lost connection does not lose it.
See "One editor at a time" below.

## What is in it

The whole app is served under one path, `/iot-team-13`, on a laptop and online alike: its home
page is `http://localhost:<port>/iot-team-13/`. The addresses below are inside the app, after
that path. Opening the bare address, `http://localhost:<port>`, forwards to the app.

| Page | Address | What it is |
|---|---|---|
| Home | `/` | A picture of what the display shows now, whether the device is connected, an Edit button, and the reminders: today's, and those of other days. The box "Tell it what to remember" adds or removes a reminder from a sentence that is typed or spoken, after a Yes. The microphone needs a browser that turns speech into text (Chrome, Edge), and an `https` address or `localhost`. One page for a desktop and a phone; it adapts to the window |
| Editor, on a desktop | `/editor` | The display on a 6x4 grid, between a list of widgets and a settings panel. Drag widgets from the list, move them, change their settings, choose a background per screen, add and remove screens, then Save |
| Editor, on a phone | `/editor` | The same editing, in a design of its own for a phone held sideways, in full screen: the display's preview and one panel. See "The editor on a phone" below |
| Device | `/device` | A stand-in for the real device, for a phone held sideways. It redraws by itself when a layout is saved or the reminders change, and a small icon shows whether it is connected. The arrow keys, or a swipe, move between its screens. After them comes the Voice page, which opens by itself when a sentence is sent to the assistant and shows the question, Yes and No, and the result. It was made to show the idea before there is hardware, and is not part of the final system |

What is real and what is not:

- **Real:** the two editors, the draft and saving, taking over from another editor, the live
  update of the device page, the connection state, the clock and the date, and the reminders:
  on the home page and in the display's reminders widget.
- **Example data:** the room's temperature and humidity, which only the device measures.
  They come from one file, `data/demo_data.json`. The same file holds an example weather,
  example exchange rates and example reminders, which only the small pictures in the
  editors' lists of widgets show: on a display, the weather and the exchange rates are the
  real ones, and the reminders are the real list.
- **The device's side:** a reminder rings on the device, and Done is pressed there. The web
  app does not ring: it shows what the device reports (see "Reminders" below). The server's
  side of that is built; the ESP32's program is not written yet.

### The editor on a phone

The Edit button of the home page opens it. It starts with "Loading editor...", and then one
button, **Open the editor**: a browser only lets a page go full screen as the answer to a tap.
The tap switches to full screen and turns the picture sideways. If the editor is in use
somewhere else, or unsaved changes were left behind, it asks about that first, before the
button.

| To | Do this |
|---|---|
| Add a widget | Tap **Add widget**, then tap a widget: it lands in the first free place. The clock and the weather ask for a size first. What has no room on this screen is greyed out |
| Put a new widget where you want it | Press and hold it in the list, carry it onto the preview, and let go |
| Change a widget | Tap it on the preview: the panel shows its settings. Tap anywhere else, or Back, to let go of it |
| Move a widget | Press and hold it on the preview until it lifts, carry it, and let go. A green ghost shows where it will land; red means it would overlap another widget |
| Remove a widget | Tap it, then **Remove widget** |
| Move between screens | Swipe the preview sideways, or tap the round arrows on its edges |
| Add a screen | On the last screen, the right arrow is a **+** |
| Remove a screen | **Remove this screen**. It asks for a second tap if the screen has widgets on it |
| Choose a background | **Backgrounds**, then tap one |
| Save | **Save layout**. **Discard** goes back to what was saved, after a second tap |
| Leave | **Home**. With unsaved changes it asks: Keep as draft, Save changes, Discard changes, or Return to the editor |

It was made for Android phones and tried on one. An iPhone's browser gives a page neither full
screen nor a say over rotation: there the editor asks for the phone to be turned, and works
under the browser's bars.

### One editor at a time

Both editors follow the same rules. The reasons for them, with screenshots, are in
`Documentation/web_app_design_decisions/one_editor_at_a_time.md`.

- **Every change goes to the server's draft** as it is made. The device and the home page go
  on showing the saved layout until Save.
- **Only one editor is in use.** A second one that opens takes over at once if the first has
  nothing unsaved; the first is told.
- **If the first has unsaved changes,** the second chooses: take over and continue them, take
  over and discard them, or leave. The first is then asked to approve or refuse, with a
  20-second timer on both sides. No answer counts as approval.
- **A draft that was left behind** (a closed tab, a dead battery) is offered to the next editor
  that opens: resume it or discard it.
- **An editor that loses the server stops,** says so, and offers to reload. It does not
  reconnect by itself. After the reload it is a new editor, by the same rules.
- **Home asks** what should happen to unsaved changes: keep them as a draft, save them, or
  discard them. Closing the tab asks nothing and keeps the draft.

To see it, open `/editor` in two tabs, change something in the first, and look at the second.

### Reminders

The reasons for what follows, with screenshots, are in
`Documentation/web_app_design_decisions/reminders.md`.

A **reminder** is the rule the user writes: a text, a time, when it repeats (once on a date,
every day, or on chosen days of the week), and an icon. **Today's item** is one time a rule
comes due, with what became of it. Only the device knows that, and it reports it. An item
says nothing while its time has not come; **Unknown**, in grey, when its time has passed and
the device has not said what happened; and **Ringing**, **Snoozed until 10:45**, **Done** or
**Missed** when the device reported so. The server never decides "missed" by the clock.

The home page's card has two parts: **Today**, and, folded shut, **On other days** (every
reminder that repeats, and one-time reminders for a later date).

| To | Do this |
|---|---|
| Add a reminder | **Add**, in the card's header. A long list has a second button under it |
| Change a reminder | Press its line, in either part |
| Clear from today an item that is over (done, missed, or unknown) | Its X. Nothing is asked |
| Remove a one-time reminder | Its X. Nothing is asked |
| Remove a reminder that repeats | Its X. In Today it asks: **Only today**, or **Remove completely**. Under On other days it asks: **Delete** |
| Leave the form without saving | **Cancel**, or the Escape key. A click beside the form does nothing |

- **The form refuses** an empty text, no time, "Some days" with no day, and a one-time
  reminder whose time has already passed. It says why next to the field.
- **A reminder's first item is the first one after it was set.** Set in the evening for seven
  every morning, it shows nothing for this morning and starts tomorrow.
- **Every open page follows.** A reminder added on a phone is on the laptop's page and on the
  device page at once.
- **The day is the device's day.** "Today" and midnight are told in the device's time zone
  (`device_time_zone` in `server/config.py`), whatever clock the server's machine or the
  browser keeps. An item's time passes, and the list starts fresh at midnight, by itself.
- **Past days are remembered.** When a day has ended, the server writes down every item that
  was due and how it ended: done, missed, or unknown. A report that arrives later, from a
  device that had no internet, corrects the record. Nothing shows this record yet.
- **The display's widget** shows today's items in five rows. On a day with more, the ones
  still to come get the rows.
- **The card says what the device does not have yet.** The device keeps its own copy of the
  reminders, to ring with no internet. While it is away, a line counts what is waiting for it
  ("2 changes waiting for the device to reconnect"), each reminder it lacks carries a small
  grey mark, and saving says what that means ("Removed. The device still has it until it
  reconnects."). A reminder whose time passed before the device ever got it carries the same
  mark in dark red: it is too late to tell the device. It all clears by itself when the
  device is back. The device page plays the device here too: close it, change something, and
  open it again.
- **The device page reports as well.** It plays a device that nobody touches: it does not
  ring and has no Done. So of a reminder whose time has passed it reports "missed". With it
  open, a past item says "Missed"; with no device at all, the item's line shows the dark red
  mark, or "Unknown" if a device once had it.

To see it, open the home page in one window and `/device` in another (the reminders widget is
on the display's second screen), and add a reminder.

### The real device

The ESP32 does not open pages. It calls a few addresses of its own, under `api/device/`:
a **heartbeat** every 2 seconds ("I am here, and this is what I have"), whose answer says the
time and whether the layout or the reminders changed; the layout; the reminders; and its
**reports** of what became of each reminder. While heartbeats keep coming the home page says
"Device online"; after 8 seconds without one, "Device offline".

Everything the device's programmers need is in `Documentation/server_api_for_the_device.md`:
every address, what is sent, what comes back, and what each field means. A test compares
every example in that document with what the server really answers. The reasons are in
`Documentation/web_app_design_decisions/talking_to_the_device.md`.

To try it without a board, send one heartbeat by hand while the home page is open; it says
"Device online" for 8 seconds:

```
curl -X POST http://localhost:<port>/iot-team-13/api/device/heartbeat
```

## Run it

You need Python 3.9 or newer. Nothing else: the pages need no build step.

On Windows, in this folder:

```
py -m pip install -r requirements.txt
py run_server.py --port 23634
```

On Linux or macOS, use `python3` in place of `py`.

**The port must be given every time; there is no default.** Any free number from 1024 to
65535 will do, and it does not have to be the same from one run to the next. Without
`--port` the server does not start and says how to choose one. If the chosen port is taken,
it says that too and suggests another.

Then open `http://localhost:<port>` on the same computer (http://localhost:23634 for the
command above). It forwards to the app, at `http://localhost:23634/iot-team-13/`. Stop the
server with Ctrl+C.

**On a phone.** The phone must be on a network that reaches the computer. When the server
starts it prints this computer's addresses. Open `http://<the computer's address>:<port>` on
the phone for the app, and the same with `/device` at the end for the device page. The first
time, Windows Firewall may ask whether Python may accept connections; the phone cannot reach
the server until that is allowed.

**The phone editor on a computer.** Open `http://localhost:<port>/iot-team-13/editor?view=phone`.
In the same way, `editor?view=desktop` shows the desktop editor on a phone.

**The assistant's key.** The box "Tell it what to remember" asks Google's AI model, Gemini, what a
sentence means. The server needs a key for it, from [Google AI Studio](https://aistudio.google.com),
in the environment variable `GEMINI_API_KEY`. On Linux, put this line at the end of `~/.bashrc`
and open a new terminal:

```bash
export GEMINI_API_KEY="the key"
```

The key is a secret: never write it in a file of the project. Without it the assistant says that
it is not set up, and everything else works. The model is `gemini_model` in `server/config.py`.
`python tools/try_the_assistant.py` shows what the real model understands; it uses the key's quota.

**Who can open it.** There is no sign-in. While the server runs, anyone who can reach the
computer on the server's port can open the pages and change the layout, so run it on a network you
trust. To accept connections from one network only, give the computer's address on that
network:

```
py run_server.py --port 23634 --host 192.168.1.20
```

The server then answers on that address only. `http://localhost:23634` stops working, even on
the same computer: open `http://192.168.1.20:23634` there too. The server prints the addresses
that work when it starts.

`requirements.txt` holds Flask and, on Windows only, `tzdata`: the list of the world's time
zones, which Linux and macOS have built in. Without it the server does not start on Windows.

**Not more than five tabs of the app in one browser.** A browser allows six connections at a
time to one site, and every open tab of the app holds one for its live channel. With six tabs
open, on this computer's own server, the tabs stop updating until one is closed or refreshed;
with seven, a tab does not finish loading. Old tabs left open count. Online this does not
happen: the server there speaks HTTP/2, which carries everything on one connection.

**Starting over.** The saved layout is kept in `data/saved_layout.json`, unsaved work in
`data/draft_layout.json` while there is any, and the reminders with the record of past days in
the database `data/smart_screen.db` (none of them is in the repository). Stop the server and
delete the two layout files to go back to the layout the app starts with; delete the database
to go back to no reminders.

## How it fits together

- **One path, and relative addresses.** The app is served under `/iot-team-13`, and that name
  is written in exactly one place: `app_path` in `server/config.py`. The pages, scripts and
  styles never mention it. Every address in them is relative (`static/css/home.css`,
  `api/layout`), never one that starts with a slash, so the app works under any path. An
  address that starts with a slash points at the top of the site, outside the app, and finds
  nothing there. Two things keep this true: a test that reads every page, script and style
  for such an address (`tests/test_addresses_are_relative.py`), and a browser test that tours
  the pages with the app served at four different paths. For the same reason every page sits
  directly under the app's path, never deeper.
- **The layout** is a small piece of JSON: which screens exist, which background each has, and
  which widgets sit where, with which settings. Positions are in grid cells, not pixels. The
  editor produces it, the server checks and stores it, and the device draws it. It is the
  agreement between the web side and the device side; `data/default_layout.json` is an example.
- **The widget catalog** (`data/widget_catalog.json`) is the single place that says which
  widgets exist, in which sizes, with which settings. The editors' lists, the settings form and
  the server's checks are all built from it.
- **One drawing module** (`static/js/display/`) turns a layout into a picture of the display.
  Both editors, the home page and the device page all use it, so they always agree.
- **Two editors, one set of rules.** The desktop editor and the phone editor are separate
  pages, each with its own styles and its own code for arrangement and gestures. No file asks
  "is this a phone?". What they share is only what is exactly the same for both
  (`static/js/editing/`): the rules of editing, the form of a widget's settings, the small
  pictures of widgets, and everything about one editor at a time.
- **The server keeps the rules of one editor at a time** (`server/one_editor_at_a_time.py`):
  which editor is the one in use, the draft, and the take-over with its timer. Only the editor
  in use can change the draft, save or discard, and the server has no other way to save a
  layout, so a page cannot go around the rules.
- **An editor page's part in those rules is the editing session**
  (`static/js/editing/editing_session.js`). It asks to be the editor in use, sends every change
  to the draft one at a time, and tells the page its situation by name ("editing",
  "asked_to_hand_over", "connection_lost"). The messages' wording (`session_messages.js`) and
  the dialog (`common/dialog.js`) are shared too; each editor only gives the dialog its place.
- **The server chooses the editor** (`server/which_editor.py`). Both are at `/editor`. A
  browser on a phone says so in the label it sends with every request, and gets the phone
  editor; everything else, tablets included, gets the desktop editor.
- **A layout that was saved earlier is brought up to today's catalog when it is read**
  (`server/layout_updating.py`): a setting that was taken out of the catalog since is dropped
  from its widgets, and one that was added gets its default; a screen whose background was
  taken out of the catalog gets another one, and keeps its widgets. What we decided for each
  kind of change, and why a kind of widget is moved over case by case, is in
  `Documentation/web_app_design_decisions/when_the_catalog_changes.md`. Without that, the rules would
  refuse the whole layout, and the user's own layout would be replaced by the one the app
  starts with.
- **The server checks every layout before saving it** (`server/layout_validation.py`): inside
  the grid, no overlaps, only known widgets, sizes, backgrounds and settings. The editors do
  not let the user break these rules, and the server checks anyway, because the saved layout
  is what the device will trust.
- **The live channel** (`/api/events`) is one connection that a page keeps open. The server
  pushes news down it: "a layout was saved", "the device went online or offline", "the
  reminders changed". No page polls. (The real device does: see the next point.) To the server, an editor is its live channel: it is given its id when the channel
  opens, and is gone when it closes. That is how the server knows whether the other editor is
  still there, and why a reloaded editor counts as a new one.
- **The real device only asks** (`server/device_api.py`). It sends a heartbeat every 2
  seconds, and fetches what the answer shows to be new. No connection to it stays open, and
  the server never calls it. The heartbeat is also how the server knows that the device is
  there (`server/device_heartbeats.py`): silence for 8 seconds means it is gone, and any request that says it is the device's counts like a heartbeat. Both numbers
  are settings (`server/config.py`), and the device learns the pace from every answer.
- **What became of an item is what the device reported last** (`server/item_reports_store.py`,
  `server/todays_items.py`). Every report is kept as it came. With no report, an item whose
  time has passed is "unknown": the server does not guess.
- **A reminder is a rule, and today's items are worked out from the rules**
  (`server/todays_items.py`). That file reads no clock and no file: the day, the moment and
  the reminders are handed to it. The clock is the device's (`server/local_time.py`), set by
  one setting, and the tests hand in a clock of their own.
- **The server checks every reminder** (`server/reminder_validation.py`) and answers with the
  problems by field. The form shows the server's answer next to its fields, so there is one
  set of rules.
- **The reminders and the record of past days are in a database, SQLite**
  (`server/database.py`): one file, next to the saved layout, with five tables. A change is
  saved whole or not at all, and nothing is held in memory between two requests. The layout
  is one document and stays a file.
- **A day is closed when it has ended** (`server/day_closing.py`): the first time anyone asks
  about reminders after midnight, before that request is answered, the day is written down.
- **The device says what it has** (`server/device_sync.py`). Every reminder carries the time
  it was last modified; the list of reminders goes out with the time up to which it is
  complete; and the device says that time back, in its next heartbeat, when it has taken the
  list in. What the device
  lacks is then every reminder modified after it. A removed reminder is only marked as
  deleted until the device has heard of it, so that it still has a time to be found by.
- **Two kinds of time** (`server/local_time.py`, `server/server_time.py`). A reminder's time,
  and "today", are the device's time: one setting, `device_time_zone`. Anything technical
  (last modified, what the device has) is the server's time, which never repeats and never
  goes back, and which the device repeats without using its own clock.
- **A page has one copy of the reminders** (`static/js/common/reminders_feed.js`), which all
  of its parts read: on the home page, the card and the picture of the display. It asks the
  server when the live channel says something changed, and when the server's answer stops
  being true by itself (an item's time passes, the day ends).
- **One dialog for every page** (`static/js/common/dialog.js`): the editors' messages, and
  the home page's reminder form and questions.
- **Pictures are kept by browsers.** A browser may keep the background pictures and the font
  for a day, so they are there at once on the next visit. It asks about pages, styles and
  scripts every time, so an edit to one of those shows on the next refresh. For that reason
  **a background picture is never changed in place**: a new version is a new file with a new
  name (`forest-v2.jpg`), the old file is deleted, and the catalog's entry is pointed at the
  new file.

### To add a widget

1. Describe it in `data/widget_catalog.json`: its name, sizes and settings.
2. Write its drawing file in `static/js/display/widgets/`, and its styles in
   `static/css/display.css`.
3. Add one line to `static/js/display/widgets/index.js`.

Both editors' lists, the settings form and the server's checks pick it up from the catalog.

## The server's addresses

All of them are inside the app, after `/iot-team-13`. Outside that path the server answers
only the bare address, which forwards to the app.

| Address | What it does |
|---|---|
| `/`, `/device` | The home page and the device page |
| `/editor` | The desktop editor or the phone editor, by the kind of browser. `/editor?view=phone` and `/editor?view=desktop` choose by hand |
| `/static/...` | The files the pages load |
| `GET /api/catalog` | The widget catalog: widgets, grid, backgrounds |
| `GET /api/layout` | The saved layout, its revision number and when it was saved |
| `GET /api/events?role=device` | The live channel. `role` is `device`, `home` or `editor`. An editor is given its id in the first news |
| `GET /api/demo-data` | The example values, for what has no real source yet |
| `GET /api/widget-values?city=Haifa&rate=USD-ILS` | The weather in these cities and these exchange rates, as the server has them from the internet |

The weather is from [Open-Meteo](https://open-meteo.com/) (its data is under the CC BY 4.0
licence), and the exchange rates are the European Central Bank's, through
[Frankfurter](https://frankfurter.dev/). Neither needs a key. A server that is started with
`run_server.py` fetches them; the tests never do.

The addresses for reminders. A reminder that breaks a rule is answered with status 400 and the
problems by field; one that is no longer there with 404. Every change is announced on the live
channel:

| Address | What it does |
|---|---|
| `GET /api/reminder-catalog` | What a reminder may hold: the icons, the days of the week, the longest text |
| `GET /api/reminders` | Everything a page shows: today's date and time on the device's clock, today's items, the reminders of other days, every reminder, and how long this answer stays true by itself. Also `complete_up_to`, the time up to which the list is complete, and `device`: whether the device is connected, up to when it has the reminders, and which of them it lacks |
| `POST /api/reminders` | Add a reminder |
| `PUT /api/reminders/<id>` | Change a reminder |
| `DELETE /api/reminders/<id>` | Remove a reminder for good |
| `POST /api/reminders/<id>/hide-today` | Take its item out of today's list. The reminder stays |

The addresses the real device calls. `Documentation/server_api_for_the_device.md` describes
them in full:

| Address | What it does |
|---|---|
| `POST /api/device/heartbeat` | "I am here, and this is what I have." The answer: the time on the device's clock, the layout's revision, up to when the reminders are complete, and how long to wait before the next heartbeat |
| `GET /api/device/layout` | The saved layout, with the address of each screen's background picture |
| `GET /api/device/reminders` | Every reminder, as a rule, and what was cleared from today. The device works out what is due |
| `POST /api/device/reports` | What became of items: it rang, it was snoozed, Done was pressed, nobody answered. The answer names the reports it received and the ones it refused |
| `POST /api/device/reminders-received` | The older way of saying up to when the device has the reminders, which the device page still uses. The real device says it in its heartbeat |

The addresses an editor calls. Each request carries the editor's id, and one that the rules do
not allow is answered with status 409 and a `reason`:

| Address | What it does |
|---|---|
| `POST /api/editing/enter` | A newly opened editor asks to be the one in use. The answer is its situation: editing (with the saved layout and the draft), a draft that was left behind, another editor with unsaved changes, or a take-over in progress |
| `POST /api/editing/draft-left-behind` | Its choice about a draft it found: resume it or discard it |
| `PUT /api/editing/draft` | The editor in use changed something: the layout as it is now. It is checked like every layout |
| `POST /api/editing/save` | The draft becomes the saved layout, and the connected pages are told |
| `POST /api/editing/discard` | The draft is erased |
| `POST /api/editing/take-over` | Ask the editor in use to hand over, continuing its changes or discarding them |
| `POST /api/editing/take-over/approve`, `.../refuse` | The answer of the editor in use |
| `POST /api/editing/leave` | An editor page is going away |

## What is where

| Folder or file | What it holds |
|---|---|
| `run_server.py` | Starts the server |
| `server/` | The server's code, one file per job |
| `data/widget_catalog.json` | The widgets, the grid and the backgrounds |
| `data/default_layout.json` | The layout shown before anything was saved |
| `data/demo_data.json` | **Example data only.** Stands in for the real data sources until they exist |
| `data/reminder_catalog.json` | What a reminder may hold: the eight icons, the days of the week, the longest text |
| `data/smart_screen.db` | The database of the server that runs here: its reminders and its record of past days. Made when the server first runs; not in the repository |
| `static/home.html`, `editor.html`, `editor_phone.html`, `device.html` | The pages. The editor has two: one for a desktop, one for a phone |
| `static/css/` | Styles: `display.css` for the display and its widgets, `base.css` for what the pages share, one file per page (`editor.css` for the desktop editor, `editor_phone.css` for the phone editor), `dialog.css` for the dialog that every page shows, and `reminder_form.css` for the fields of the reminder form |
| `static/js/common/` | Shared by the pages: talking to the server, the live channel, the page's copy of the reminders, the dialog, grid arithmetic, icons |
| `static/js/display/` | The drawing module, with one file per widget in `widgets/` |
| `static/js/editing/` | What the two editors share: the rules of editing a layout, the form of a widget's settings, the small pictures of widgets, and one editor at a time (the editing session, the sender that keeps the draft up to date, the messages, Save and Discard, and leaving with unsaved changes) |
| `static/js/editor/` | The desktop editor: the widget list, dragging, screens, backgrounds, the Save and Discard buttons |
| `static/js/editor_phone/` | The phone editor, one file per part. `phone_editor_main.js` lists them all: the start screen and full screen, the preview and what a touch on it means (tap, swipe, press and hold), carrying a widget, moving between screens, the panel and its screens |
| `static/js/device/` | The device page: connection icon, switching screens, the Voice page and which page comes after it, full screen, saying which reminders it has, and reporting what was missed |
| `static/js/home/` | The home page: the device card. `assistant/` holds the box for typing or saying a reminder, and the microphone (`listening.js`): the words for each stage of the conversation and the requests to the server are in `common/`, since the device page uses them too. `reminders/` holds the reminders card, one file per part: the card, its lines, the form and its fields, the small X and its questions, the sentence that says when a reminder comes up, the line that says what the device lacks, the words after a change, and the requests to the server |
| `static/backgrounds/` | The six background pictures, 480x320 |
| `static/fonts/` | The display's font, Outfit, with its licence (SIL Open Font License) |
| `static/favicon.svg`, `static/favicon.png` | The app's small picture in a browser's tab: the device's screen lying on its side, with a reminder on it. The `.svg` is the drawing. The `.png` is the same picture for browsers that cannot show a drawing in a tab, and is made from it by `tools/make_icon_pictures.py` |
| `static/app_icon.svg`, `static/app_icon_192.png`, `app_icon_512.png`, `app_icon_180.png` | The app's icon on a phone's home screen, when the app is added to it. The whole icon is the device's screen, in the app's colour to every edge, since a phone cuts the icon to its own shape. The `.svg` is the drawing; the `.png` files are the sizes phones ask for, made from it by `tools/make_icon_pictures.py` |
| `static/app.webmanifest` | What a phone needs to add the app to its home screen: the name, the icons, where it opens (the home page), and that it opens without the browser's bars. Its addresses are relative, like every address in the app |
| `tools/make_backgrounds.py` | The script that drew the backgrounds (needs Pillow and numpy). A new version of a picture gets a new file name; see "Pictures are kept by browsers" above |
| `tools/try_the_assistant.py` | Asks the real Gemini what it understands from some sentences. The tests never do |
| `tools/make_icon_pictures.py` | Makes the `.png` files of the favicon and of the home-screen icon from their two drawings, with a real browser (needs Playwright). Run it after a drawing changes |
| `tools/make_sky_pictures_for_the_device.py` | Makes the device's eleven pictures of the sky from the app's own drawings (`static/js/common/icons.js`), as pixels inside the device's program: `ESP32/smart_screen/sky_pictures_pixels.h`. Run it when a drawing of the sky changes; `tests/test_sky_pictures_for_the_device.py` fails until it has been (needs Playwright) |
| `tools/take_screenshots.py`, `tools/screenshots/` | Takes the screenshots that the documents use, from the app itself: see "The documents' screenshots" below |
| `tests/` | Tests for the server, and tests that drive the pages in a browser, as a desktop and as a phone, with one editor and with several at once. `browser_fixtures.py`, `phone_editor_helpers.py`, `live_channel.py` and `reminder_helpers.py` hold what they share |
| `js_tests/` | Tests for the logic of the pages: the grid, the rules of editing, the editing session and its messages, what counts as a swipe, time and units, and for the reminders: the sentence that says when, what the X does, which rows the display shows |
| `package.json` | Only tells Node that the `.js` files are modules. There are no packages to install |

## Run the tests

```
py -m pip install pytest
py -m pytest
```

That runs three kinds of test, and takes about eleven minutes with all of them:

- **The server's tests.** Always run. They include the check that no address in a page, a
  script or a style starts with a slash. The rules of one editor at a time are tried with a clock
  that the tests move, so nothing waits for the 20-second timer. The reminders are tried the
  same way: the tests set the device's clock, so midnight comes when they say. A **pretend
  device** (`tests/pretend_device.py`), a small program that is not a browser, plays the real
  device against the running server: it takes the layout and the reminders, says what it has,
  reports, loses the server and comes back. And the document for the device's programmers is
  checked against the server, example by example.
- **The pages' logic tests** (`js_tests/`). They need Node.js and are skipped without it.
  They can also be run alone, from this folder: `node --test`. (With nothing after it, Node
  finds the test files by itself. Given the folder's name, some versions of Node fail.)
- **Tests that use the pages in a real browser.** As a desktop: dragging, saving, watching the
  device page redraw, stopping and restarting the server. As a phone, with real touches: the
  home page upright and sideways, and the whole phone editor (taps, swipes, press and hold,
  the panel's screens, loading, saving and leaving). And with several editors open at once:
  two laptops, a phone and a laptop, several phones, taking over, refusing, letting the timer
  run out, and losing the server in the middle. And the reminders: adding, changing and
  removing as a laptop and as a phone, the display's widget, and two pages following each
  other. They need Playwright and are skipped without it:

  ```
  py -m pip install playwright
  py -m playwright install chromium
  ```

The tests save only into a temporary folder. The browser tests start the server on this
computer only, and nothing reaches the internet.

## The documents' screenshots

The screenshots in `Documentation/` are of the app itself, and a script takes them:

```
py tools/take_screenshots.py
```

It starts the server by itself, on this computer only and with data of its own, opens the
pages in a browser without a window as a laptop and as a phone, plays the situations the
pictures need (a second editor opening, a take-over timer running out, a lost server, a day
with reminders on it, a device that is away and comes back), and saves the pictures into the
folder of the document they belong to. It needs Playwright, like the browser tests, and takes
about three minutes.

Run it again when something in the pictures changes its look, and look at the new pictures
before keeping them. Every page, and the server's device clock, is told that it is the same
moment, 10:30 on Tuesday 10 March 2026, so a retaken picture only differs where the app does.

The pictures are grouped in sets, one per document. `py tools/take_screenshots.py --list`
names them, and a name after the command takes only that set. To add a set, write a file in
`tools/screenshots/` that says where its pictures go and plays its scenes, the way
`one_editor_at_a_time.py` and `reminders.py` do, and add it to the list in
`take_screenshots.py`.
