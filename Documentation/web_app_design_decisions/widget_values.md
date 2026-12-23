# Design decisions: the weather and the exchange rate

**Status: built on the server and in the web app. The weather and exchange rate widgets show
real values on every page, and the server sends the same values to the device with every
heartbeat. Showing them is the device's own program's part, from the document for its
programmers.**

Two kinds of widget show something that changes by itself in the world: the weather in a
city, and an exchange rate. This document is about where those values come from, how they
travel, what happens when the outside world does not answer, and why we built it this way.
The screenshots are of the app itself.

<img src="screenshots/widget_values/desktop_the_home_page_with_the_weather.jpg" width="640" alt="The home page: the picture of the display shows the weather in Haifa">

## Two words

- **The values:** the temperature now, the day's highest and lowest, and what the sky is like,
  for a city; and for two currencies, how many of the second one of the first is worth.
- **A service:** a program of someone else's, on the internet, that the values are asked of.

## The server fetches, and the device never does

**The device asks our server, and our server asks the services.** The device never talks to a
weather service.

- **One door.** Everything the device knows comes through our server: the time, the layout,
  the reminders. The values of the widgets are no different. There is one place to look when
  something is wrong, and one place to change.
- **The server knows what the device needs.** The layout says which cities and which
  currencies its widgets are set to, and the server has the layout. The device does not have
  to ask for anything by name.
- **A request stops the device.** While the device's program waits for an answer, its screen
  and its touch stand still. A weather service that takes five seconds would be five seconds
  of a frozen screen. Our server answers at once (see below).
- **A service can be replaced without touching the device.** If a service closes or changes
  its answers, one file on the server changes, and no device has to be programmed again.
- **The pages show the same values.** The picture of the display on the home page and the
  page that plays the device ask the same server, so they agree with the device.

**What we did not choose: the device asking the services itself.** It would open secure
connections from a small board to several places, and read a long answer from each, to get
four numbers.

## Where the values come from

| Value | Service | Why this one |
|---|---|---|
| The weather | Open-Meteo (open-meteo.com) | It needs no account and no key, finds a city by its name, and gives exactly what the widget shows. Free for use that is not commercial, up to 10,000 requests a day; its data is under the CC BY 4.0 licence |
| An exchange rate | Frankfurter (frankfurter.dev) | It needs no account and no key, and gives the European Central Bank's rates, which include the shekel |

**No key means nothing to keep secret,** and nothing that stops working when an account
lapses. The services that ask for a key offer nothing that these widgets need.

**A rate that changes once a day is the honest one for this widget.** The bank sets its rates
once on every working day. That is the official rate, not a price that is traded by the
minute, and a table-side screen has no use for the second.

**What goes out to a service:** the name of a city, or two currencies. Nothing about the
user, and no name of the project.

**The sky comes as a number,** one of about thirty on the list of the World Meteorological
Organization. The widget has four pictures: sunny, partly cloudy, cloudy and rainy. Each
number is brought to the nearest of the four, and keeps its own words for the widget's large
size: fog is drawn as a cloud and says "Fog", snow is drawn as rain and says "Snow". More
pictures can be added without changing how the values travel.

## Nobody waits for the outside world

**The server answers at once with the last value it has, and fetches a newer one beside.**
A request from the device or from a page never waits for a service.

- **A value is kept with the time it is from.** The weather is fetched again when it is 15
  minutes old, and a rate when it is an hour old. Until the new one arrives, the old one is
  handed out.
- **The first time, there is nothing yet.** The answer says "not known", the widget shows
  `--`, and the value is there a moment later.
- **When a service does not answer, the last value stays,** until it is too old to be true:
  three hours for the weather, four days for a rate. Then the answer is "not known" again.
  Four days, because the bank sets no rate at the weekend: Friday's rate is still the rate on
  Monday morning.
- **A service that is down is left alone for a minute** before it is tried again. The device
  sends a heartbeat every two seconds, and a service in trouble must not be asked that often.
- **Each thing is fetched once,** however many widgets, pages or devices ask for it.

**What we did not choose: fetching when asked, and answering when it arrives.** It is the
simplest to write, and it hands every slowness of a service on to the device.

## The values travel inside the heartbeat

**Every answer to a heartbeat carries the values,** for the cities and the currencies of the
saved layout.

The layout and the reminders travel differently: the heartbeat only says that there is a new
one, and the device then asks for it at an address of its own. That is right for them: they
are long, and they change rarely. The values are a few numbers. So:

- **No second request, and no second address** for the device's programmers to build.
- **The device's rule is one sentence:** if the answer has the values, show them; if a
  heartbeat fails, keep the ones you have.
- **Nothing to remember.** There is no number to compare, and no state that can go wrong.

**What it costs:** about 200 bytes for each city and 80 for each pair of currencies, in every
answer. A heartbeat already opens a secure connection each time, which is several thousand
bytes, so this is little next to it.

**A widget finds its values by what it is set to:** the city, or the two currencies. A widget
has no name of its own in the layout, and it needs none. Two weather widgets for the same
city share one entry.

**Temperatures are always in Celsius.** A widget that is set to Fahrenheit turns the number
itself. The weather is the same weather, whichever way it is shown.

## The pages show the same values

**Every display in the web app shows the real values:** the picture of the display on the
home page, the page that plays the device, and the display in both editors.

- **A page asks for what its own display needs.** The home page asks for the saved layout's
  cities. An editor asks for the cities of the layout that is being changed, so the weather
  of a city is seen as it is chosen, before anything is saved.
- **An editor asks a moment after the last letter.** "Tel Aviv" is one question to the
  server, not eight.
- **A value that is not known shows `--`,** on a page as on the device.
- **The small pictures in the lists of widgets keep example values.** They show what a kind
  of widget looks like, they are not a display, and they ask the server for nothing.

## A city is accepted only when the weather service knows it

A city is typed freely, so it can be a name that is no city. **The City box of a weather
widget is a validation: a city becomes the widget's city only once the weather service has
found it.**

The server says which of four things is true of a city, and the box shows each differently:

| What is true of the city | Under the box | The widget |
|---|---|---|
| It was found | nothing | takes the city |
| It is being checked | "Checking the city...", over a line that moves | keeps its city for the moment |
| The service knows no such city | "City not found", and the box is red | keeps its last good city |
| The service does not answer | "The city could not be checked: the weather service is not answering", with a button "Try again" | keeps its last good city |

| Being checked | Not found |
|---|---|
| <img src="screenshots/widget_values/desktop_a_city_is_being_checked.jpg" width="460" alt="The editor: 'Checking the city...' under the City box, over a line that moves. The widget still shows Haifa"> | <img src="screenshots/widget_values/desktop_a_city_is_not_found.jpg" width="460" alt="The editor: the City box is red, with 'City not found' under it. The widget still shows Haifa"> |

<img src="screenshots/widget_values/desktop_a_city_could_not_be_checked.jpg" width="640" alt="The editor: the City box is red, with 'The city could not be checked: the weather service is not answering' and a Try again button. The widget still shows Haifa">

In all three, the widget on the display still shows Haifa: a city that is not accepted
changes nothing. (The city names in the pictures are the test server's: its stand-in for the
weather service answers late for one of them, knows nothing of another, and does not answer
at all for the third.)

- **A refused city behaves like an empty box.** What was typed stays, to be corrected. When
  the box is left, it goes back to the last good city. Nothing new to learn.
- **"Not found" and "could not be checked" are told apart,** because they ask for different
  things of the person: to correct the name, or to wait. The second says plainly that it is
  not their mistake.
- **A city that could not be checked is refused too.** A validation that lets in what it
  could not check is no validation. The price: while the weather service is down, a city
  cannot be changed. We chose that over a layout with a city that nobody checked.
- **"Try again" asks the service now,** and not after the minute that the server otherwise
  waits. It is offered only when the service did not answer: for a city that was not found,
  another try would find the same.
- **Save waits for a city that is still being checked,** with a line that moves by the
  button. Saved without waiting, the layout would keep the old city, and the Save would look
  as if it had worked.

**Where this check is not:** on the server, at Save. The server's check of a layout has to
answer at once, and cannot ask a weather service in the middle of it. A layout that reaches
the server some other way than through our editors can therefore still hold a name that is
no city. Its widget shows `--`, on the pages and on the device.

## Edge cases, and what happens in each

| What happens | What the user sees |
|---|---|
| The weather service does not answer | The last weather stays for up to three hours, then `--`. Nothing else in the app is touched |
| The server has just started | `--` for a moment, then the values. The device shows what it had until its next heartbeat brings them |
| The device has no internet | It keeps showing the values it has |
| A city that is no city is typed | The box turns red with "City not found", and the widget keeps its city |
| A city is typed while the weather service is down | The box says that the city could not be checked, and offers "Try again" |
| Save is pressed while a city is still being checked | Save waits, then saves with the new city, or says why it did not |
| The same city in two widgets, or on two screens | One entry, one question to the service |
| A widget is set to Fahrenheit | The same weather, shown in Fahrenheit. Nothing new is fetched |
| It is the weekend | Friday's rate, since the bank sets none on a Saturday or a Sunday |
| A currency against itself | 1, and no service is asked |
| A city is typed in Hebrew | The letters are erased as they are typed: the device's font has English letters only |
| The sky is one we have no picture for | The nearest of the four pictures, with its own words |

## How it is tested without the internet

- **The tests never ask a real service.** Each service has a stand-in that answers the same
  thing every time: one city that is not found, one whose service does not answer, one that
  answers late. So every row of the table above is a test that gives the same result on any
  day, in any weather.
- **Real fetching is switched on only when the server is started for real.** Nothing that
  builds the server for a test can reach the internet by accident.
- **A small tool asks the real services by hand,** and prints what came back: the way to see
  that they still answer as the server expects.
- **The pages and the server share one rule for what the display can show,** and one test
  gives both the same texts and compares what they make of them.
- **The examples in the document for the device's programmers are compared with the server**
  by a test, like the rest of that document.

## What this does not cover

- **The room's temperature and humidity on the web pages.** They are measured on the device,
  and the server does not have them.
- **Pictures for more skies:** night, snow, fog, a storm. Each is the nearest of the four for
  now.
- **Drawing the values on the device.** The server sends them; the device's program shows
  them.
