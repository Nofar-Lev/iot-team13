# The Voice page and the microphone: how to try them

Two programs, to be tried one after the other. Neither changes `smart_screen.ino`.

1. `Unit Tests/new-screen/hardware/INMP441_test`: does the microphone hear?
2. This folder, `voice`: the device with the assistant's Voice page. You speak or type on the
   website, and the screen shows the question, with Yes and No. The page's own microphone button
   records a sentence and sends it to the server, where Gemini writes down its words.

| File | What is in it |
|---|---|
| `voice.ino` | a copy of `smart_screen.ino`; every changed place is marked `VOICE:` |
| `voice_page` | the page: what it shows and when it opens |
| `voice_net` | the requests to the server, in the background |
| `voice_mic` | the microphone: records and sends, in the background |

## 1. Set up the Arduino IDE (once)

Libraries (Library Manager): **lvgl 9.2.2**, **GFX Library for Arduino 1.7.0**, **ArduinoJson 7**,
**RTClib**, **JPEGDEC 1.8.5**, **DHT sensor library** (with Adafruit Unified Sensor).

`lv_conf.h`: copy `Documents/Arduino/libraries/lvgl/lv_conf_template.h` to
`Documents/Arduino/libraries/lv_conf.h` (next to the `lvgl` folder, not inside it). In the copy:
the first `#if 0` becomes `#if 1`, and `LV_FONT_MONTSERRAT_24` and `LV_FONT_MONTSERRAT_48` become `1`.

Tools menu: board **ESP32S3 Dev Module**, USB CDC On Boot **Enabled**, Flash Size **16MB (128Mb)**,
Partition Scheme **16M Flash (3MB APP/9.9MB FATFS)**, PSRAM **OPI PSRAM**.

If an upload does not start: hold BOOT, press RESET, release BOOT.

## 2. The microphone alone

Unplug the USB cable before touching a wire. **Take the clock (DS3231) and the DHT11 off first:**
this test borrows their pins, because the cable for connector P2 may not be there yet.

| INMP441 | Board |
|---|---|
| VDD | P3 3V3, **never 5V** |
| GND | P3 GND |
| L/R | P3 GND |
| SCK | P3 IO17 |
| WS | P3 IO18 |
| SD | P1 RX (GPIO44) |

Upload `INMP441_test.ino` and open the Serial Monitor at 115200. The bar should grow when you
speak. Type `r`, speak for 3 seconds, and the board plays it back (the speaker must be connected).

| What you see | What to check |
|---|---|
| Only zeros | VDD, GND and SD; whether the module's pins are soldered |
| Sound on the right side | L/R is not on GND |
| A bar that never changes | SCK and WS may be swapped |

## 3. The Voice page

Leave the microphone connected as in part 2, and the clock and the DHT11 **off**: for now they
share its pins, and `CLOCK_AND_ROOM_SENSOR_OFF` in `voice.ino` switches them off. The time comes
from the server. The page also works without a microphone.

1. Copy `secrets_example.h` to `secrets.h`, and fill in the Wi-Fi and the server's address. The
   address ends with the app's path and a slash: `http://THE-COMPUTER'S-ADDRESS:5000/iot-team-13/`.
2. The server must be one that has the assistant. If the page says "This server has no assistant
   yet", it is an older one.
3. The computer and the board must be on the same Wi-Fi, at 2.4 GHz.

### If the server runs in WSL on Windows

The board cannot see into WSL by itself. In PowerShell **as administrator** (WSL's address, the
first one that `wsl hostname -I` shows, can change after a restart):

```powershell
$wsl = (wsl hostname -I).Trim().Split(" ")[0]
netsh interface portproxy add v4tov4 listenaddress=0.0.0.0 listenport=5000 connectaddress=$wsl connectport=5000
New-NetFirewallRule -DisplayName "Smart Screen 5000" -Direction Inbound -Protocol TCP -LocalPort 5000 -Action Allow -Profile Any -RemoteAddress LocalSubnet
```

`ipconfig` shows the computer's address, under Wi-Fi. Open the app at that address **on a phone**
first: if the phone cannot open it, the board cannot either.

Afterwards, to undo it:

```powershell
netsh interface portproxy delete v4tov4 listenaddress=0.0.0.0 listenport=5000
Remove-NetFirewallRule -DisplayName "Smart Screen 5000"
```

### What to try

| Do this | It should |
|---|---|
| Swipe to the left, past the last screen | Show the Voice page |
| Type "remind me to stretch at 11 pm" on the website | Open it by itself, with Yes and No |
| Press Yes on the screen | Show "Added", then the reminders, with the new one in green |
| Type "remind me to stretch" and press Cancel | Show "Cancelled", and go back |
| Ask a question | Show the answer until Done |
| Tap the microphone button, speak, and tap again | Show what you said, and the question about it |
| Tap it while the page asks "At what time?" | Take what you say as the answer |
| Tap it, speak, and swipe to the right | Throw the recording away |
| Stop the server, and swipe | Still change screens at once |
| Let a reminder ring during a question | Show the ringing screen on top |

## The pins, with every part connected (a proposal, not tried)

| Part | Power | Pins |
|---|---|---|
| DS3231 clock | 3V3 | P3: IO17, IO18 (as now) |
| HLK radar (LD2410C) | 5V from P1 | P1: GPIO43, GPIO44 |
| DHT11 | 3V3 | P2: IO6 (from GPIO44, which the radar needs) |
| INMP441 | 3V3 | P2: SCK IO7, WS IO15, SD IO16 |

P2 needs its 8-wire cable. Compare P2's pin order with the board's own documents before connecting.
IO5 (battery) and IO46 (read when the board starts) are better left alone.

## Not yet

- The server's 30 seconds to answer go on while a reminder rings. The design says that they stop.
- The recording ends with a second tap, or after 15 seconds. It does not notice that you stopped speaking.
- A changed list, layout or background picture is still fetched by the main loop, which stops the
  screen for a moment. The heartbeat and the page's own requests do not.
- The page asks the server by itself every half second. Later the heartbeat will carry the
  conversation's revision, as the design says.
- With no reminders widget in the layout, the result stays on the Voice page for 15 seconds.
  There is no temporary page with the list.
- The fonts have English letters only. Any other letter is shown as "?".
