# ESP32

Source code for the device: an ESP32 with a touch screen, sensors, a Done button, a light and
sound. This is the part that shows the screens and fires the reminders, also when there is no
internet connection.

## What is here

| Folder | What it is |
|---|---|
| [`smart_screen/`](smart_screen/) | **The device's program:** `smart_screen.ino`, with the Voice page in `voice_page.h/.cpp` (the page and its buttons), `voice_net.h/.cpp` (requests to the server in the background, one at a time) and `voice_mic.h/.cpp` (recording from the microphone). `widget_values.h/.cpp` keeps the weather and the exchange rates, and the version of them: the heartbeat says which version the device has, and they are fetched only when the server names another, `exchange_rate_widget.h/.cpp` is the widget that shows a rate, and `weather_widget.h/.cpp` the one that shows the weather. `start_reason.h/.cpp` prints, as the first thing after a start, why the board started: switched on, or a restart and its cause. `answer_reading.h/.cpp` reads the server's answer by sleeping while it waits, with a limit of time (the library's own way of reading never sleeps, which restarted the device: `Documentation/the_device_glitches.md`). `server_jobs.h/.cpp` decides which request to the server goes next (one at a time; what a person waits for, then the heartbeat, then data); it is not used by the program yet. `server_connection.h/.cpp` is what every request to the server goes through: it marks the request as the device's own, and reads the answer with that reader. `kept_pictures.h/.cpp` keeps a background picture in the board's storage, so that it is fetched once and is there after a restart: written under another name first and renamed when it is whole, so that a power cut never leaves half a picture; `picture_storage_on_the_board.h/.cpp` is the board's storage behind it. `picture_list.h/.cpp` follows the server's list of all pictures, so that the storage holds exactly the pictures that can be chosen in the web app: what is missing is fetched, one after each heartbeat, and what the list no longer names is removed. `busy_message.h/.cpp` is the message in the middle of the display while pictures are fetched ("Getting the backgrounds", with how far it is), under which the screens are held. `sky_pictures.h/.cpp` hands out the eleven pictures of the sky by name; their pixels are in `sky_pictures_pixels.h`, which is made by a script from the web app's drawings (`web_app/iot-team-13/tools/make_sky_pictures_for_the_device.py`) and is not changed by hand. `secrets_example.h` is the pattern for `secrets.h`, which holds the Wi-Fi name, its password and the server's address and is never committed. `#define POC_DEMO 1` near the top gives short ringing times for a demonstration (rings 10 s, snooze 20 s); `0` gives the real ones (60 s, 5 min). `secrets_example.h` is the pattern for `secrets.h`, which holds the Wi-Fi name, its password and the server's address and is never committed |
| [`lv_conf.h`](lv_conf.h) | **The settings of the graphics library, LVGL, for this project.** To be copied next to the `lvgl` folder in `Documents/Arduino/libraries/` on every computer that builds the program ([how to build](../Documentation/arduino_setup.md), section 3). It gives LVGL a memory pool of its own, outside the chip |
| [`smart_screen_tests/`](smart_screen_tests/) | **Parts of the device's program, tried on a computer:** the logic that needs no board, each part with a test program that is compiled for the computer and run (`python3 -m pytest ESP32/smart_screen_tests`). Its README lists them |
| [`ESP32_development_steps/`](ESP32_development_steps/) | The steps the program was built in, each a program that runs by itself and adds one part to the one before: the first heartbeat, the heartbeat loop, the screen lying on its side, the reminders, ringing and reports, and the layout in four pieces |

## Where it is described

- [How the program works](../Documentation/device_program.md): the main loop, the heartbeat,
  the time with no internet, what is saved, ringing and its reports, drawing the layout.
- [How to build it and upload it](../Documentation/arduino_setup.md): the board package, the
  libraries and their versions, the Tools menu, `secrets.h`, and the problems met on the way.
- [The wiring](../Documentation/connection%20diagram/README.md): : the clock unit on P3, the room sensor on P1 and the microphone on P2, with every wire.
- [What the server gives the device](../Documentation/server_api_for_the_device.md): every
  address the program calls, and what comes back.
