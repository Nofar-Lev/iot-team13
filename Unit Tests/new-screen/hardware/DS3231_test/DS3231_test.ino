/*
 * ============================================================
 *  Hardware test - DS3231 real-time clock with battery (I2C)
 *  Board: Guition JC3248W535C. Project: Group 13.
 * ============================================================
 *  Environment: esp32 core 3.3.3, ESP32S3 Dev Module.
 *  Library: RTClib (Adafruit).
 *
 *  Wiring, connector P3:
 *    VCC -> 3V3  (P3 pin 2)   - never 5V
 *    GND -> GND  (P3 pin 1)
 *    SDA -> IO17 (P3 pin 3)
 *    SCL -> IO18 (P3 pin 4)
 *    32K and SQW are not connected.
 *  A CR2032 coin battery is in the module.
 *  The clock uses its own I2C bus (Wire1), because Wire is used by the touch.
 *
 *  STEPS
 *  1. I2C scan finds the clock at 0x68.
 *  2. The time is printed every second.
 *  3. Unplug the board for 2 minutes, plug it back in:
 *     the time is still correct.
 *
 *  PASS if: found at 0x68, the time counts up correctly, and it is kept
 *  without power thanks to the coin battery.
 */

#include <Wire.h>
#include <RTClib.h>

#define RTC_SDA 17
#define RTC_SCL 18

RTC_DS3231 rtc;

void setup() {
  Serial.begin(115200);
  delay(2000);
  Serial.println("===== DS3231 test =====");

  Wire1.begin(RTC_SDA, RTC_SCL);

  // Step 1: I2C scan
  Serial.print("I2C devices found:");
  int found = 0;
  for (uint8_t addr = 1; addr < 127; addr++) {
    Wire1.beginTransmission(addr);
    if (Wire1.endTransmission() == 0) {
      Serial.printf(" 0x%02X", addr);
      found++;
    }
  }
  if (found == 0) Serial.print(" none");
  Serial.println();

  if (!rtc.begin(&Wire1)) {
    Serial.println("Problem: DS3231 not found - check power, and try swapping SDA/SCL");
    while (true) delay(1000);
  }
  Serial.println("Step 1: DS3231 found at 0x68 - PASS");

  // Set the clock only if it lost its time (first use, or no battery)
  if (rtc.lostPower()) {
    Serial.println("Clock had no time - setting it to the compile time");
    rtc.adjust(DateTime(F(__DATE__), F(__TIME__)));
  } else {
    Serial.println("Clock kept its time from before - battery works");
  }
}

void loop() {
  DateTime now = rtc.now();
  Serial.printf("Step 2: %02d/%02d/%04d %02d:%02d:%02d   (chip temperature %.1f C)\n",
                now.day(), now.month(), now.year(),
                now.hour(), now.minute(), now.second(),
                rtc.getTemperature());
  delay(1000);
}