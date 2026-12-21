# ESP32

Source code for the device: an ESP32 with a touch screen, sensors, a Done button, a light and
sound. This is the part that shows the screens and fires the reminders, also when there is no
internet connection.

## What is here

| Folder | What it is |
|---|---|
| [`smart_screen/`](smart_screen/) | **The device's program:** `smart_screen.ino`. `secrets_example.h` is the pattern for `secrets.h`, which holds the Wi-Fi name, its password and the server's address and is never committed |
| [`ESP32_development_steps/`](ESP32_development_steps/) | The steps the program was built in, each a program that runs by itself and adds one part to the one before: the first heartbeat, the heartbeat loop, the screen lying on its side, the reminders, ringing and reports, and the layout in four pieces |

## Where it is described

- [How the program works](../Documentation/device_program.md): the main loop, the heartbeat,
  the time with no internet, what is saved, ringing and its reports, drawing the layout.
- [How to build it and upload it](../Documentation/arduino_setup.md): the board package, the
  libraries and their versions, the Tools menu, `secrets.h`, and the problems met on the way.
- [The wiring](../Documentation/connection%20diagram/README.md): the clock unit and the room
  sensor, with every wire.
- [What the server gives the device](../Documentation/server_api_for_the_device.md): every
  address the program calls, and what comes back.
