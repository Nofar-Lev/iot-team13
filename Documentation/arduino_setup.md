# Building and uploading the device's program

How to compile `ESP32/smart_screen/smart_screen.ino` and put it on the board.

## 1. Arduino IDE and the board package

- **Arduino IDE 2.**
- Board package **esp32 by Espressif**. The program was built and tested with **3.3.12**.
  The unit tests were written with 3.3.3; both work.

## 2. Libraries (Library Manager)

| Library | Author | Version used | For |
|---|---|---|---|
| GFX Library for Arduino | Moon On Our Nation | 1.7 | Drawing on the AXS15231B display |
| lvgl | LVGL | 9.2.2 | Widgets, layout, touch |
| ArduinoJson | Benoit Blanchon | 7 | Reading and writing the server's JSON |
| RTClib | Adafruit | latest | The DS3231 clock |
| JPEGDEC | Larry Bank | 1.8.5 | Decoding the background pictures |
| DHT sensor library | Adafruit | latest | The DHT11 room sensor |
| Adafruit Unified Sensor | Adafruit | latest | Needed by the DHT library ("Install all") |

`WiFi`, `HTTPClient`, `FFat` and `ESP_I2S` come with the esp32 board package.

## 3. `lv_conf.h`: the project's own, copied next to the library

LVGL reads its settings from a file `lv_conf.h` that sits next to the `lvgl` folder, in
`Documents/Arduino/libraries/`. **Use the project's file:** copy
[`ESP32/lv_conf.h`](../ESP32/lv_conf.h) there, over the one that is there. Every computer
that builds the program has to have this file, and the same one.

After the file was changed, the first compile builds the whole library again, which takes
long. Later compiles are short.

What the project's file sets, and the rest is LVGL's own template:

| Setting | Value | Why |
|---|---|---|
| `LV_FONT_MONTSERRAT_14`, `_24`, `_48` | `1` | The three sizes of text the program uses (`_20` and `_28` are on too, and not used) |
| `LV_USE_STDLIB_MALLOC` | `LV_STDLIB_BUILTIN` | LVGL takes its memory from a pool of its own, not from the chip's common memory |
| `LV_MEM_SIZE` | 256 KB | The size of that pool. A full screen of widgets uses less than a tenth of it |
| `LV_MEM_POOL_ALLOC` | `ps_malloc` | The pool is outside the chip, in the PSRAM |

**Why the pool matters.** With LVGL's usual setting on this board it took every piece of its
memory from the chip's common memory. A screen that is drawn again gives back hundreds of
small pieces and asks for hundreds of new ones, and that left the chip's inner memory in
pieces too small for a secure connection: after a layout was changed, every request to the
server failed until the board was switched off and on.

**That LVGL no longer takes the chip's memory was checked on the device** (31 December).
The program writes the chip's free memory with every heartbeat, and widgets were added to a
screen one at a time. Before the change, every widget took about 1 KB of the chip's memory:
73.0 KB free with one widget, 69.8 KB with four. With the pool, the chip's free memory
stays at 97.4 KB whether one widget is on the screen or six, and the pool grows by 0.7 KB
with every widget in its place. The whole account, with the table, is in
[the investigation](the_device_glitches.md), "A fourth thing".

If the program does not compile with an error about `lv_font_montserrat_24` or `_48`, or if
the Serial Monitor's line "graphics memory" shows only zeros, the file next to the library
is not the project's.

## 4. Tools menu settings

| Setting | Value |
|---|---|
| Board | ESP32S3 Dev Module |
| USB CDC On Boot | **Enabled** (the Serial Monitor runs over USB; this also frees the P1 RX pin for the DHT11) |
| Flash Size | 16MB (128Mb) |
| Partition Scheme | 16M Flash (3MB APP/9.9MB FATFS) |
| PSRAM | **OPI PSRAM** (the background pictures live in PSRAM) |
| Core Debug Level | None |

Serial Monitor: **115200 baud**.

## 5. `secrets.h`

The Wi-Fi name, its password and the server's address are not in the repository.

1. In `ESP32/smart_screen/`, copy `secrets_example.h` and name the copy `secrets.h`.
2. Fill in your values:

```cpp
#define WIFI_NAME      "your hotspot name"
#define WIFI_PASSWORD  "your hotspot password"
#define SERVER_ADDRESS "https://.../iot-team-13/"   // must end with a slash
```

`secrets.h` is listed in `.gitignore`. Upload code with GitHub Desktop or `git`, not by
dragging files onto the GitHub website: the website does not follow `.gitignore`.

## 6. The network

- Use a **phone hotspot on 2.4 GHz** ("Maximize Compatibility" on an iPhone). The ESP32
  cannot see 5 GHz networks.
- The university's Wi-Fi gives the board an address but no internet.
- Some phones' hotspots block the server's name. After Wi-Fi connects, the Serial Monitor
  prints `The server's name leads to ...`. If it prints `0.0.0.0`, use another phone's
  hotspot.

## 7. Upload and check

1. Plug the board in with USB-C, choose its port, and click Upload.
   If the upload does not start: hold BOOT, press RESET, release BOOT, and upload again.
2. Open the Serial Monitor. A good start looks like:

```text
--- The 13 cases of section 8 ---
  13 of 13 correct
Saved reminders loaded: ...
Saved layout loaded: revision ...
Clock unit found. It says 2026-12-16 21:13:30
Room sensor: DHT11 on GPIO44, read every 5 s
Wi-Fi connected in ... ms, IP ...
The server's name leads to ...
POST api/device/heartbeat -> 200
```

3. The web app's home page says "Device online".

## Common problems

| Problem | Fix |
|---|---|
| `redefinition of 'void setup()'` | Two `.ino` files in one sketch folder. Each program needs its own folder, named like its `.ino` |
| Linker error `objs.a ... is not an object` (lvgl) | Damaged build cache. Close the IDE, delete everything in `%LOCALAPPDATA%\arduino\sketches`, open it again |
| Serial Monitor shows nothing | USB CDC On Boot must be Enabled; 115200 baud; press RESET |
| `ps_malloc failed`, or a black screen | PSRAM must be OPI PSRAM |
| `FFat.begin failed` | Wrong Partition Scheme (see section 4) |
| `Problem: no Wi-Fi after 15 seconds` | Hotspot off, on 5 GHz, or a wrong name/password in `secrets.h` |
| Every request gives `-1` | Look at `The server's name leads to ...`; `0.0.0.0` means the hotspot blocks the name |
