# Unit Tests

A small test program for each hardware part of the device (the screen, the touch layer, each
sensor, the sound), and for each network and cloud interface.

Each test checks one part on its own. They are also the first tool for finding a faulty part:
run the tests one by one and see which one stops working.

## How the folder is arranged

One folder per screen we worked with, then one folder per kind of test, and inside it one folder
per test. Each test is an Arduino sketch: a folder holding one `.ino` file of the same name,
which is the form the Arduino IDE expects.

```text
Unit Tests/
  old-screen/                ILI9488 4" SPI display (no longer used)
    green_test/green_test.ino
    touch_test/touch_test.ino
    pattern_slides/pattern_slides.ino
    color_test/color_test.ino
    backgrounds/backgrounds.ino
  new-screen/                Guition JC3248W535C board (current)
    hardware/
      board_test/board_test.ino
      display_test/display_test.ino
      ...
    network/
      network_test/network_test.ino
      server_test/server_test.ino
      MQTT_test/MQTT_test.ino
      ...
```

Every test starts with a comment that says what it checks, how the part is wired, and what
you should see when it works.

**Why there are two screens:** we started with an ILI9488 4" SPI display wired to an ESP32.
The lecturer then gave us the Guition JC3248W535C, a single board with an ESP32-S3, a 3.5"
display, capacitive touch, a speaker output, a microSD reader and a battery charger. All new
work uses the new board; the old tests are kept for the record.

## The tests

### Old screen – ILI9488 (no longer used)

| Part | Test | What it checks | What you should see |
|---|---|---|---|
| Old Screen ILI9488 | [`old-screen/green_test`](old-screen/green_test/green_test.ino) | The ESP32 can talk to the display's driver chip (ILI9488) and draw on it | A black screen with one green rectangle |
| Old Screen ILI9488 | [`old-screen/touch_test`](old-screen/touch_test/touch_test.ino) | The touch chip (XPT2046) reports where the screen is pressed, on the same wires the display uses | A green dot wherever you press, and a `Touch at x=... y=...` line in the Serial Monitor |
| Old Screen ILI9488 | [`old-screen/pattern_slides`](old-screen/pattern_slides/pattern_slides.ino) | Whether a whole screen can be redrawn fast enough for a sliding animation between two screens | Four patterns that slide from one to the next, and the time each slide took in the Serial Monitor. What it showed: the picture arrives intact but is redrawn too slowly to look smooth, so the project uses no sliding animations |
| Old Screen ILI9488 | [`old-screen/color_test`](old-screen/color_test/color_test.ino) | A colour that is asked for is the colour the screen shows, both when the library fills an area and when it is handed ready-made pixels | Two rows of eight colour bars in the same colours, and a strip that goes smoothly from black to white |
| Old Screen ILI9488 | [`old-screen/backgrounds`](old-screen/backgrounds/backgrounds.ino) | How the web app's six background pictures look on the real screen, with white text over them | Each background in turn with "12:34" and a date over it, changing every 3 seconds, and the time each took to draw in the Serial Monitor |

Run them in this order. Every test after the first assumes the display already works.

### New screen – Guition JC3248W535C (current)

| Part | Test | What it checks | What you should see | Result |
|---|---|---|---|---|
| Board | [`hardware/board_test`](new-screen/hardware/board_test/board_test.ino) | ESP32-S3 chip, 16 MB flash, 8 MB PSRAM really usable | Chip, flash and PSRAM sizes and `PSRAM allocation: PASS` in the Serial Monitor | PASS |
| Display | [`hardware/display_test`](new-screen/hardware/display_test/display_test.ino) | The ESP32 can draw on the AXS15231B QSPI display | Hello World, then full-screen red, green, blue, white, black, then words in the 4 corners and a frame on the edges | PASS |
| Touch | [`hardware/touch_test`](new-screen/hardware/touch_test/touch_test.ino) | The capacitive touch reports where and when the screen is touched | 5 red circles that turn green when touched, yellow dots under the finger, the swipe direction on the screen | PASS |
| Backlight | [`hardware/backlight_test`](new-screen/hardware/backlight_test/backlight_test.ino) | Brightness control (PWM) and the flashing-screen reminder alert | 5 brightness levels, a smooth fade, then the screen flashing twice a second | PASS |
| LVGL | [`hardware/lvgl_test`](new-screen/hardware/lvgl_test/lvgl_test.ino) | LVGL draws widgets and reacts to touch | A DONE button that counts taps, a brightness slider, a dark mode switch, a seconds counter | PASS |
| Speaker | [`hardware/speaker_test`](new-screen/hardware/speaker_test/speaker_test.ino) | The built-in speaker output (I2S) | A 1 kHz tone, 3 volume levels, the alert chime, the confirmation tone, then silence with no hum | PASS |
| Battery clock | [`hardware/DS3231_test`](new-screen/hardware/DS3231_test/DS3231_test.ino) | The DS3231 clock unit on its own I2C bus (connector P3, IO17 and IO18), and that it keeps the time while the board is unplugged | The clock found at address `0x68`, the time printed every second, and still right after two minutes without power | PASS |
| Room sensor | [`hardware/DHT11_test`](new-screen/hardware/DHT11_test/DHT11_test.ino) | The DHT11 reads temperature and humidity | Room values every 2 seconds, rising in a hand and when breathed on | PASS |
| Room sensor and clock | [`hardware/dht_and_clock_test`](new-screen/hardware/dht_and_clock_test/dht_and_clock_test.ino) | Both parts at once, on the wiring the device uses: the sensor's data on connector P1 (GPIO44), the clock on P3 | A line with the time and a reading every few seconds, with no failed reading | PASS: 61 readings, 0 failures |
| Microphone | [`hardware/INMP441_test`](new-screen/hardware/INMP441_test/INMP441_test.ino) | The INMP441 microphone (I2S) hears, and which side it sends on | A sound level that grows when you speak, with the right side at 0. Type `r`: 3 seconds are recorded and played back | PASS |
| Network | [`network/network_test`](new-screen/network/network_test/network_test.ino) | Wi-Fi, automatic reconnect, weather API, time from the internet | `PASS` lines for each step in the Serial Monitor | PASS (see known limits) |
| Network | [`network/NTP_test`](new-screen/network/NTP_test/NTP_test.ino), [`network/raw_NTP_test`](new-screen/network/raw_NTP_test/raw_NTP_test.ino) | Why NTP fails: the library function vs. a request sent by hand | The time from an NTP server, or `no answer` | NTP blocked |
| Our server | [`network/server_test`](new-screen/network/server_test/server_test.ino) | The device's five conversations with our own server over HTTPS: the heartbeat, the layout, a background picture, the reminders, the reports; then ten heartbeats with the time each takes | `Test 1: PASS` to `Test 7: PASS`, and `7 of 7 passed` on the last line | compiles (esp32 core 3.3.3, ArduinoJson 7.4.3); not run on the board yet |
| Network | [`network/MQTT_test`](new-screen/network/MQTT_test/MQTT_test.ino) | MQTT publish, subscribe, retained message and last will | Messages in MQTT Explorer and in the Serial Monitor | not run yet |

Run the hardware tests in this order. Each one assumes the parts before it already work.

**Waiting for hardware:** microSD card and HLK-2410C radar. Their tests will be added when the
parts arrive. The LiPo battery is no longer part of the project: the
device runs on USB-C only ([the wiring](../Documentation/connection%20diagram/README.md) says
why).

**The same conversations are also tested on a computer,** with no board: a small program
plays the device against the real server code and checks every answer. Those tests are in
[`web_app/iot-team-13/tests/`](../web_app/iot-team-13/tests/) (`test_device_api.py`,
`pretend_device.py` and the files next to them: 233 tests), and
[`communication_tests_with_our_server.md`](communication_tests_with_our_server.md) lists both
kinds in the form of the course's report.

The results of every test, in the course's form, are in
[`Documentation/hardware_unit_tests.pdf`](../Documentation/hardware_unit_tests.pdf).

## How to run a test

1. Install the library the test names at its top. For the old screen tests that is
   **LovyanGFX**, from the Arduino IDE's Library Manager. For the new screen:
   - Board package **esp32 by Espressif 3.3.3** (do not update it during the project).
   - **GFX Library for Arduino** (Moon On Our Nation) **1.7**.
   - **lvgl 9.2.2** for the LVGL test, with a `lv_conf.h` placed next to the `lvgl` folder in
     `Documents/Arduino/libraries` (first `#if 0` changed to `#if 1`, `LV_COLOR_DEPTH 16`,
     `LV_FONT_MONTSERRAT_24 1`).
   - **PubSubClient** (Nick O'Leary) for the MQTT test.
2. Wire the part as the comment at the top of the test says. The new screen's parts are all on
   the board, so its current tests need no wiring.
3. Open the test's `.ino` file in the Arduino IDE, choose the board and its port, and upload.
   For the new screen choose **ESP32S3 Dev Module** with USB CDC On Boot: **Enabled**,
   Flash Size: **16MB (128Mb)**, Partition Scheme: **16M Flash (3MB APP/9.9MB FATFS)** and
   PSRAM: **OPI PSRAM**. If the upload does not start, hold BOOT, press RESET, release BOOT.
4. For a test that prints, open the Serial Monitor at 115200 baud.
5. For the network tests, write your Wi-Fi name and password in place of `YOUR_WIFI` and
   `YOUR_PASSWORD` before uploading, and never commit them to Git.

## Wiring used by the screen tests

### Old screen

The 4-inch display module has the display's driver chip (ILI9488) and a separate touch chip
(XPT2046) on one board. Both are connected over SPI and share the clock and data wires.

| Module pin | ESP32 pin | Used by |
|---|---|---|
| SCK and T_CLK | GPIO 18 | Both tests |
| SDI (MOSI) and T_DIN | GPIO 23 | Both tests |
| DC (RS) | GPIO 15 | Both tests |
| CS | GPIO 5 | Both tests |
| RESET | GPIO 4 | Both tests |
| T_DO | GPIO 19 | Touch test |
| T_CS | GPIO 21 | Touch test |
| SDO (MISO) | not connected | |
| T_IRQ | not connected | |

- **The display's SDO pin stays unconnected on purpose.** The ILI9488 does not let go of that
  wire when it is not selected, so it would talk over the touch chip. Nothing is ever read
  from the display, so only the touch chip's T_DO is connected.
- Power, ground and the backlight (LED) are not set by the tests' code. They have to be wired
  as well.

### New screen

Everything below is already wired on the board; these are the pins the tests use.

| Part | ESP32-S3 pins |
|---|---|
| Display (AXS15231B, QSPI) | CS 45, SCK 47, D0 21, D1 48, D2 40, D3 39 |
| Backlight (PWM) | GPIO 1 |
| Touch (AXS15231B, I2C address 0x3B) | SDA 4, SCL 8 |
| Speaker output (I2S) | BCLK 42, LRC 2, DOUT 41 |
| microSD reader (SPI) | CS 10, MOSI 11, SCK 12, MISO 13 |

## Known limits

### Old screen

- The touch test's numbers for translating a press into a screen position are rough guesses,
  so a dot may land beside the press. A calibration step will replace them.
- In the touch test's first version the dot came out mirrored along the screen's long side.
  The test now has `y_min` and `y_max` the other way round, which fixed it.
- Both tests use the screen upright (320 wide, 480 tall). The project will use it sideways
  (480 wide, 320 tall).

### New screen

- **Time:** NTP got no answer on the phone hotspot, even when a request was sent by hand
  (`raw_NTP_test`), so UDP port 123 is blocked there. The display takes the time from the
  `Date` header of a normal web request instead, and will keep it in a DS3231 battery clock.
- **Technion IoT network:** the board connects and gets an IP address but has no internet
  access, probably until the device is registered. We use a phone hotspot for now.
- **Touch:** our first touch code accepted invalid data after the finger was lifted, which
  looked like reversed axes and broke dragging. The touch reading from the lvgl-basic example
  of [sirisakG2/JC3248W535C](https://github.com/sirisakG2/JC3248W535C) fixed it; no axis
  inversion is needed.
- **Colors:** GFX Library 1.7 renamed the color constants (for example `RED` became
  `RGB565_RED`), so the tests define their own color values.
- **LVGL dark mode:** a label inside a container takes its text color from the container, so it
  needs its own color in dark mode.
