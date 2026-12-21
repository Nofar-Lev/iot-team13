# Communication unit tests: the device and our own server

In the form of the course's "Communication and network unit tests report". The other
interfaces (Wi-Fi, the time from the internet, a weather service) are in
[`Documentation/hardware_unit_tests.pdf`](../Documentation/hardware_unit_tests.pdf).

The interface itself is described in
[`Documentation/server_api_for_the_device.md`](../Documentation/server_api_for_the_device.md):
the device always starts, every request is an ordinary HTTPS request, and the answers are JSON.

Each conversation is tested from both ends:

- **On the ESP32:** `new-screen/network/server_test/server_test.ino` asks the real server
  from the board, over a phone hotspot, and checks each answer.
- **On a computer:** the server's own tests (`pytest`, in `web_app/iot-team-13/tests/`) play
  the device against the server's code, with no board and no network.

| # | Interface name | Test conditions and results | Test code filename in git repo | References |
|---|---|---|---|---|
| 1 | The heartbeat: `POST api/device/heartbeat` | The device says what it has; the answer gives the time where the device is, what is newest, and when to ask again. **On a computer: PASS** (the answer's every part; a device counts as online while its heartbeats come and offline after 5 seconds without one; a heartbeat with no body, or with no `Content-Type`, is still read). **On the ESP32: not run yet** | On esp32 – `server_test.ino` (tests 2 and 7); On PC – `test_device_api.py`, `test_device_heartbeats.py`, `test_device_online_by_heartbeat.py` | Arduino-ESP32 `HTTPClient`; ArduinoJson 7 |
| 2 | The layout: `GET api/device/layout` | The screens, their widgets and the address of each background picture, on a grid of 480 x 320. **On a computer: PASS** (a saved layout comes back as it was saved; a new revision after every save). **On the ESP32: not run yet** | On esp32 – `server_test.ino` (test 3); On PC – `test_device_api.py`, `test_device_answers.py` | |
| 3 | A background picture: `GET static/backgrounds/...` | A JPEG file of 480 x 320, 8 to 11 KB, fetched whole. **On a computer: PASS**. **On the ESP32: not run yet** | On esp32 – `server_test.ino` (test 4); On PC – `test_device_api.py` | |
| 4 | The reminders: `GET api/device/reminders` | The whole list as rules, with what was cleared today. **On a computer: PASS** (the list after adding, changing and removing; the thirteen cases of "is it due today"). **On the ESP32: not run yet** | On esp32 – `server_test.ino` (test 5); On PC – `test_device_api.py`, `test_pretend_device.py`, `test_todays_items.py` | |
| 5 | The reports: `POST api/device/reports` | The device says what became of a reminder; the server names every report it took and every one it refused, with the reason. **On a computer: PASS** (rang, snoozed, done, missed; a report sent twice counts once; 34 cases of wrong reports are refused with a sentence). **On the ESP32: not run yet**; its test sends one report that is wrong on purpose and checks that it is refused, so nothing is stored | On esp32 – `server_test.ino` (test 6); On PC – `test_device_api.py`, `test_report_validation.py`, `test_item_reports_store.py` | |
| 6 | The document against the server | Every example in `server_api_for_the_device.md` is compared with what the server really answers. **On a computer: PASS** (14 tests) | On PC – `test_document_for_the_device.py` | |

**On a computer: 233 tests in these files, all passing** (17 December 2026). Run them from the repository's
top folder with `python -m pytest web_app/iot-team-13/tests`.

**On the ESP32:** the full program in `ESP32/smart_screen/` holds these same conversations and
was run on the board. `server_test.ino` asks each one alone and prints a PASS line for it. It
compiles for the board (esp32 core 3.3.3, ArduinoJson 7.4.3, with the Tools settings of
`Documentation/arduino_setup.md`: 32% of the program space) and has not been run on a board
yet.

To run it: in its folder, copy `secrets_example.h`, name the copy `secrets.h` and fill in the
three values; upload; open the Serial Monitor at 115200. The last line must say
`7 of 7 passed`.
