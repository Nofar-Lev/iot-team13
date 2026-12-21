# Connection diagram

The wiring of the device: every part, its pins, and the wires between them.

![Wiring diagram](wiring.svg)

`wiring.svg` is the same drawing as a vector file.

## Parts

| Part | Role | Connects through |
|---|---|---|
| Guition JC3248W535C (ESP32-S3 N16R8) | The main board: 3.5" touch display, Wi-Fi, speaker output | USB-C for power, upload and the Serial Monitor |
| Speaker | Reminder chime | The board's own speaker connector (I2S, built in) |
| DS3231 clock module, with a CR2032 battery | Keeps the time with no internet and while unplugged | Connector P3, through the breadboard |
| DHT11 module | Room temperature and humidity (the Room widget) | Power from P3 through the breadboard; data to connector P1 |
| Breadboard | Splits P3's 3V3 and GND between the two modules | – |

## Wires

| From | Breadboard row | To |
|---|---|---|
| P3 **3V3** | A | DS3231 **VCC**, DHT11 **+** (middle pin) |
| P3 **GND** | B | DS3231 **GND**, DHT11 **−** |
| P3 **IO17** | C | DS3231 **SDA** |
| P3 **IO18** | D | DS3231 **SCL** |
| P1 **RX (GPIO44)** | – (direct wire) | DHT11 **S** (data) |

P1's **+5V**, **TX** and **GND** are not used.

## Why these pins

- **The DS3231 is on its own I2C bus** (`Wire1`, SDA IO17, SCL IO18), because the board's first I2C bus (`Wire`, SDA 4, SCL 8) is used by the built-in touch screen. The clock answers at address `0x68`. The module also has a memory chip at `0x57`.
- **The DHT11 data goes to GPIO44 (P1 "RX")**, because IO17/IO18 are taken by the clock and connector P2 is not available.
  - RX was chosen over TX (GPIO43), because the board prints its boot messages on TX at start-up.
  - Both pins are free: with *USB CDC On Boot: Enabled*, the Serial Monitor runs over the native USB, not over these pins.
- **Everything is powered from 3V3, never from P1's +5V.** The board's pins take 3.3 V only. A DHT11 powered at 5 V would put 5 V on GPIO44.
- **No battery.** The LiPo battery was removed from the project for safety: the lecturer was asked not to hand out LiPo batteries, because they have no protection against fire or explosion. The board runs on USB-C only.

## Built-in pins (no wires, for reference)

| Function | Pins |
|---|---|
| Display (AXS15231B, QSPI) | CS 45, SCK 47, D0 21, D1 48, D2 40, D3 39 |
| Backlight | GPIO 1 (PWM) |
| Touch (I2C `Wire`, address 0x3B) | SDA 4, SCL 8 |
| Speaker (I2S) | BCLK 42, LRC 2, DOUT 41 |

## Tested

Both modules were tested together on this wiring with `dht_and_clock_test.ino`: 61 readings in a row with 0 failures, and the clock read on every line (see the hardware unit tests report).

## Sources

- [Guition JC3248W535 – done.land](https://done.land/components/microcontroller/families/esp/esp32/developmentboards/esp32-s3/guitionjc3248w535/):
  the board's connectors (P1, P2, P3) and their GPIO pins. The board sits in a cover that
  hides the pin labels, so the pin choices in this diagram were checked against this page.
