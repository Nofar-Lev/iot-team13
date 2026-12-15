# Design decision: how the device talks to the server

**Status: decided. The server's side is built and tested, with a web page playing the device.
The ESP32's side is not written yet.**

**One part of this document is out of date and waits to be rewritten.** It says that the
device keeps a connection open, on which the server sends news. That was decided against
since: the device hears of everything through a heartbeat that it sends every 2 seconds, and
keeps no connection open. The reasons not to use MQTT stand as they are. What the device
calls today is in [`server_api_for_the_device.md`](../server_api_for_the_device.md).

The device and the web app meet at the server. The device has to get the layout of its display
and its reminders from there, hear of changes soon after they are made, and say back what it
has. This document is about how that conversation is carried: what we chose, what we looked at
and did not choose, and why. The main alternative was MQTT, and most of this document is
about it.

## What we chose

**The device talks to the server the way a web page does: ordinary web requests, over https,
and one connection that stays open, on which the server sends news.**

| The device wants to | It does this |
|---|---|
| Get the layout, or the reminders | Asks for them: one request, one answer |
| Know that something changed | Keeps one connection open. The server sends a line down it when a layout was saved or the reminders changed, and the device then asks for the new version |
| Say which reminders it has | Sends one request with the time that came with the list (see [reminders](reminders.md)) |
| Know that the server is still there | The server sends a short "nothing happened" down the open connection every two seconds. Silence means the connection is lost |

The server learns that the device is gone the same way round: the open connection closes, and
within two seconds the web app shows "Device offline".

Until there is an ESP32 that does this, a page of the web app plays the device. It uses the
same addresses, in the same order, that the ESP32 will use.

## The alternative: MQTT

MQTT is a way of passing messages that was made for small devices. It is built around a
program in the middle, the **broker**:

- Nobody talks to anybody directly. Everyone connects to the broker.
- The broker keeps named notice boards, called **topics**.
- Anyone can pin a note to a board (**publish**), and everyone who asked to watch that board
  (**subscribe**) gets the note at once.
- A note can be left pinned (**retained**), so that someone who connects later still finds the
  last one.
- A device can leave a note with the broker in advance, to be pinned if the device vanishes
  (a **last will**).

```text
What we chose                        With MQTT

  web pages                            web pages
      |                                    |
   server  <------>  device             server  <----->  broker  <----->  device
```

A unit test for it is written, against a public broker
(`Unit Tests/new-screen/network/MQTT_test`). It has not been run on the board yet, and with
this decision it stays as a record of what was looked at.

## Why not MQTT

**1. It needs a second program, kept running next to our server.** A broker has to be
installed, started with the machine, given passwords and encryption, and watched. It is one
more thing that can be down while everything else is up. A public broker, like the one a
quick test uses, has no passwords at all: anyone can read our messages and write their own.

**2. The server would stop being the only door.** Today everything goes through the server.
It checks every reminder, tells the time on the device's clock, writes each finished day down,
and announces changes. With a broker, the device talks to the broker and not to the server,
so the server has to connect to the broker too and listen in. Then there are two ways into
the system, the pages' and the device's, each to be built, secured and tested, and they have
to agree.

**3. The two things MQTT is known for, we have.**

| MQTT's feature | What it is for | How we do it |
|---|---|---|
| A retained note | A device that was away finds what it missed | The device says up to when it has the reminders, and the server knows exactly what it lacks. The web app shows it: "2 changes waiting for the device to reconnect" |
| A last will | Others learn that a device vanished | The server notices the closed connection within 2 seconds. A broker waits one and a half times the device's "I am alive" interval: about 15 seconds as our test sets it, more than 20 with the library's own setting |

A retained note also holds only the last note of each board. Ours answers a sharper question:
not "what was the last message" but "which reminders differ from what the device has", with
removed ones included.

**4. It travels on a port of its own, and unusual ports are often closed.** Web traffic uses
one port, which every network leaves open. MQTT uses another. We may already have met this:
in our tests on a phone hotspot the internet's time service, which also has a port of its
own, got no answer. The final demonstration runs on a phone hotspot.

**5. The device's side of our conversation is already tested, before the device exists.** The
page that plays the device talks to the server exactly as the ESP32 will. So every rule of
that conversation is tried by the web app's tests: a device that connects late, one that
loses the connection, one that never answers. The ESP32 only has to do what a page already
does.

**6. Every request gets an answer, and an answer can be as long as it needs to be.** When
the device says which reminders it has, the server answers, and the device knows that it
arrived. The MQTT library that is usual on the ESP32 (PubSubClient) sends its messages
without a confirmation, and takes messages of up to 256 bytes unless it is told otherwise; a
list of reminders is longer than that.

## Where MQTT would be the better choice

- **Many devices talking to each other,** with no one program that all of it passes through.
  We have one device and one server.
- **Devices on batteries,** which must send as little as possible and sleep in between. Ours
  is plugged in.
- **Networks that are slow or cut out all the time.** MQTT's messages are smaller than web
  requests.

If the project grew into one of these, the decision would be looked at again. What we built
does not stand in the way: "every reminder has a time it was last modified, and the device
says up to when it has them" works the same whichever way the messages are carried.

## Other alternatives

| Alternative | Why not |
|---|---|
| The device only asks, every few seconds, with no open connection | Simple, and a good fallback. But a change takes up to a few seconds to arrive, and the server learns that the device is gone only when it stops asking. **This is our fallback:** if keeping a connection open proves unreliable on the ESP32, the device asks every few seconds, and the server's addresses already allow it |
| A two-way open connection (WebSocket) | It lets the device send news as well as hear it. The device has little to say, and says it in a request. One more thing to get right on the ESP32, for no gain here |
| A cloud database that the device and the pages both talk to | Our server already stands in the middle, and has to: it is the one that checks, keeps the rules of the editor, and knows the time |

## Edge cases, and what happens in each

| Case | What happens |
|---|---|
| The device connects after changes were made | It asks for the reminders, gets them all, and says up to when it has them. The web app stops showing them as waiting |
| The connection is lost | The device keeps what it has and goes on showing it. The server marks it offline within 2 seconds. When the connection is back, the device asks for everything again: it cannot know what it missed |
| The server is restarted | The same, from the device's side. What the device had said is kept in the database |
| The device is connected, and does not take a change | The web app says "Sending 1 change to the device", and never claims that it arrived |
| The network closes unusual ports | Nothing changes: everything travels as ordinary web traffic |
| The device cannot keep a connection open | It asks every few seconds instead |

## What this does not cover

- **The ESP32's own code** for this conversation. It will get a unit test against the real
  server before anything is built on it.
- **Who a device belongs to,** and how it proves it. That is a piece of its own.
- **Changes made on the device itself,** such as a reminder added there. Then both sides can
  change the list while they are apart, and the two lists have to be merged.
