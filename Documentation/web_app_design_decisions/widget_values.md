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

**The sky comes as a number,** one of 29 on the weather service's list. What becomes of it
has a section of its own, below.

## Nobody waits for the outside world

**The server answers at once with the last value it has, and fetches a newer one beside.**
A request from the device or from a page never waits for a service.

- **A value is kept with the time it is from.** The weather is fetched again when it is 15
  minutes old, and a rate when it is an hour old. Until the new one arrives, the old one is
  handed out.
- **The first time, there is nothing yet.** The answer says so, and the value is there a
  moment later.
- **When a service does not answer, the last value stays.** A rate stays for four days,
  because the bank sets none at the weekend: Friday's rate is still the rate on Monday
  morning. What becomes of a weather that grows old is in the next section.
- **A service that is down is left alone for a minute** before it is tried again. The device
  sends a heartbeat every two seconds, and a service in trouble must not be asked that often.
- **Each thing is fetched once,** however many widgets, pages or devices ask for it.

**What we did not choose: fetching when asked, and answering when it arrives.** It is the
simplest to write, and it hands every slowness of a service on to the device.

## The sky: a picture for every weather, and an old weather says so

<img src="screenshots/widget_values/the_pictures_of_the_sky.jpg" width="760" alt="The eleven pictures, each in the small and in the large weather widget: sunny, clear at night, partly cloudy by day and by night, cloudy, foggy, rainy, snowy, stormy, loading, unknown. The twelfth is a rainy sky of hours ago: its picture, the word Uncertain, and no number">

The eleven pictures, each in the widget's two sizes. The twelfth, at the bottom right, is no
picture of its own: it is a weather of hours ago, which keeps its picture and loses its
numbers.

**There is a picture for every sky the weather service can name.** Its list has 29 skies. Nine
pictures cover all of them:

| The service says | By day | At night |
|---|---|---|
| Clear sky, mainly clear | a sun with rays | a thin moon |
| Partly cloudy | a sun behind a cloud | a moon behind a smaller cloud |
| Overcast | a cloud | the same |
| Fog | a cloud over mist | the same |
| Drizzle, rain, showers, freezing rain | a cloud with rain | the same |
| Snowfall, snow grains, snow showers | a cloud with snow | the same |
| Thunderstorm, with or without hail | a cloud with lightning | the same |

- **Skies that look alike in a small picture share one, and keep their own words.** "Light
  rain" and "Heavy rain" are the same cloud with drops; the widget's large size says which.
- **A test holds our table against the service's list.** A sky that is on their list and not
  in ours fails the test. Before that test, one sky ("Heavy thunderstorm") was missing, and
  would have been drawn as a plain cloud.
- **A sky that is on nobody's list is not guessed at.** The service gives a number and no
  words, so there would be nothing true to draw or to write. The whole answer is thrown
  away, the last weather that was understood stays, and the number is written to the
  server's log.

**Day or night is the clock's to say, never the last answer's.** The server keeps what kind of
sky it is, and when the sun rises and sets in that city, today and tomorrow. Which side of
sunset it is, it works out from the clock with every answer.

- **So a sun is never shown at night, or a moon by day,** however old the weather is, and
  also when the weather service cannot be reached for hours.
- **It also ends a small daily mistake.** The weather is fetched every 15 minutes, so a sun
  could outlast the sunset by a quarter of an hour.
- **The sun and the moon are drawn to be told apart at a glance:** the sun has rays, the moon
  is a thin crescent, and the cloud that goes with the moon is smaller, so that the moon
  shows.

**A weather that grows old says that it is old, in steps:**

| The last good answer of the weather service | Picture | Words | Temperatures |
|---|---|---|---|
| Less than 3 hours ago | the sky, by day or by night | the sky's words | shown |
| 3 hours to a day ago | the same | "Uncertain" | `--` |
| A day ago or more | a cloud with a question mark | "Unknown" | `--` |

- **Three hours as it is.** The weather does not change by a lot in a few hours, and a
  forecast is not that exact to begin with. It is a meaningful guess, and is shown as one.
- **After that the picture stays, and says that it is a guess.** The sky of four hours ago is
  still more likely than not. But the user is told that we are less sure.
- **The numbers go before the picture does.** "23°" from four hours ago can be ten degrees
  off, and looks exactly as certain as a fresh one. A picture of a cloud does not claim that
  much.
- **After a day it is no guess any more.** The cloud with the question mark says "we do not
  know", which is true. An empty widget would say "something is broken".

**The first answer may take ten seconds.** A city that was just chosen, or a server that has
just started, has no weather yet. For up to ten seconds the widget shows a cloud with three
dots, "Loading...". If no good answer came in that time, it shows the cloud with the question
mark, and the weather as soon as an answer does come. The question is not given up at ten
seconds: only what the widget says while it waits changes.

**What we did not choose:** fading the picture of an old weather. Nobody knows what a faded
cloud means; the word "Uncertain" says it.

**The server decides all of this, and whoever draws only draws.** For each city it sends the
name of a picture, the words, and the temperatures. The pages and the device show them as
they come, and neither has to know what time the sun sets in Haifa.

- **A picture that a device has no drawing for is drawn as a cloud.** So the server can name a
  new picture one day without breaking a device that was programmed before it.
- **A device with no internet keeps the last picture it got,** a sun included. Having it turn
  that into a moon by itself would mean sending it the sunset and having its program do the
  sum. It is the one place where a sun can still be seen at night.

## The values have a version, and the device fetches them when it changes

**The heartbeat's answer carries the version of the values, and the device fetches the values
themselves from an address of their own when its version is another one.** That is how the
layout and the reminders travel too.

- **The version is made from the data itself:** the picture's name, the words, the numbers,
  for the cities and the currencies of the saved layout. The same weather fetched again a
  quarter of an hour later keeps its version; another temperature, another sky, nightfall
  (the picture changes), a weather that grew old, or another city on the display gives
  another one. So the version changes when something on the screen would change, and only
  then.
- **The device says which version it has,** with every heartbeat, and the answer names the
  newest. When they differ, the device asks `GET api/device/widget-values`, when it is free
  to. It gets only what it draws from: not when a value was fetched, and not what only the
  web app's editors use.
- **The answer to a heartbeat is the same few hundred bytes whatever is on the display.**

**This was not the first design, and the reason it changed is worth telling.** At first every
answer to a heartbeat carried the values in full. We chose that for its simplicity: no second
request, no second address, and no number for the device to compare. Its cost looked small:
about 200 bytes for each city in every answer, next to the several thousand of the secure
connection that every heartbeat opens anyway.

The cost was not in the bytes. With six cities and four pairs of currencies the answer was
about 1,800 bytes, which is more than one network packet carries, so it arrived in two
pieces. The device's library waits for a second piece in a loop that never pauses, and when
that piece was five seconds late, the chip's watchdog restarted the device: twenty times in
37 minutes. With the widgets taken off the display, and so a short answer, it ran for 57
minutes with no restart. The whole account is in
[the investigation](../the_device_glitches.md).

So the values became the third thing to travel by version. The device's own way of reading
an answer is being repaired as well, so that no answer of any length can do this again; but
there was never a reason to send the same numbers thirty times a minute.

**A device with the earlier program is answered as before.** It names no version in its
heartbeat, and gets the values inside the answer. Nothing breaks on the day the server
changes, and a device moves over when it gets its new program. (That is the state today: the
server does both, and the device's program still gets the values the first way.)

**A device that is cut off shows a value by its age, and the server tells it the rule.**
While the device is in step with the server, nothing can grow old on it unnoticed: the
server applies the rule of age to what it sends (above), and a value that turned
"Uncertain" is a new version, which the device fetches. But a device that has lost its
connection, or was only just switched on and shows what it kept, hears nothing. So the
values come with three lengths of time, `when_out_of_step`: after how long without the
server the weather is "Uncertain", after how long "Unknown", and after how long a rate is
not shown. The device counts by itself, from the last heartbeat at which its version was
the server's.

- **Lengths, and not moments.** The weather may stay the same for hours, and then nothing
  new is sent. A moment such as "unsure from 14:00" would pass on a device that is in step
  every two seconds. A length counted from the last time in step cannot.
- **From the server, and not written into the device's program.** The rule is then in one
  place, `server/widget_values.py`. The lengths are part of what the version is made from,
  so a change of the rule reaches every device by itself, with no new program.

The server's part is built (1 January 2027). The device's part, keeping the values in its
storage and showing them by their age, is decided and not built yet.

**The first way goes when the device has moved over** (decided on 31 December; not built).
There is one device and one program for it. Once that program asks by version, nothing asks
the first way any more, and keeping it would mean code, tests and documents for a case that
does not exist. So it is taken out of the server then, and not before: the device's program
first, the server after.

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
| The weather service does not answer | The last weather stays as it is for three hours. Then its picture stays, with "Uncertain" and `--`. After a day: the cloud with the question mark. Nothing else in the app is touched |
| The server has just started, or a city was just chosen | The cloud with three dots, "Loading...", for up to ten seconds, then the weather |
| No good answer in those ten seconds | The cloud with the question mark, "Unknown", and the weather when an answer comes |
| The sun sets while the widget is on the screen | The sun becomes a moon, with no new answer from the weather service |
| The weather service names a sky that is on nobody's list | That answer is thrown away, and the last weather stays |
| The device has no internet | It keeps showing the values it has |
| A city that is no city is typed | The box turns red with "City not found", and the widget keeps its city |
| A city is typed while the weather service is down | The box says that the city could not be checked, and offers "Try again" |
| Save is pressed while a city is still being checked | Save waits, then saves with the new city, or says why it did not |
| The same city in two widgets, or on two screens | One entry, one question to the service |
| A widget is set to Fahrenheit | The same weather, shown in Fahrenheit. Nothing new is fetched |
| It is the weekend | Friday's rate, since the bank sets none on a Saturday or a Sunday |
| A currency against itself | 1, and no service is asked |
| A city is typed in Hebrew | The letters are erased as they are typed: the device's font has English letters only |
| A device is given the name of a picture that it has no drawing for | It draws a cloud, with the words that came |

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
- **Day and night on a device that has no internet.** It keeps the last picture it got.
- **Drawing the values on the device.** The server sends them; the device's program shows
  them.
