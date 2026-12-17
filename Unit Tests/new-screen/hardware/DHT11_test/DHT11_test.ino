/*
 * ============================================================
 *  Hardware test - DHT11 temperature and humidity sensor
 *  Board: Guition JC3248W535C. Project: Group 13.
 * ============================================================
 *  Environment: esp32 core 3.3.3, ESP32S3 Dev Module.
 *  Library: DHT sensor library (Adafruit) + Adafruit Unified Sensor.
 *
 *  Wiring (through a breadboard), connector P3:
 *    DHT11 "+"  -> 3V3  (P3 pin 2)   - never 5V
 *    DHT11 "-"  -> GND  (P3 pin 1)
 *    DHT11 "S"  -> IO17 (P3 pin 3)
 *  Tested on IO17 because connector P2 is not wired yet;
 *  in the final project the sensor moves to IO6 (P2), since
 *  IO17/IO18 are kept for the DS3231 clock (I2C).
 *
 *  STEPS
 *  1. Readings every 2 s in room conditions for 1 minute.
 *  2. Hold the sensor in your hand for 30 s: temperature rises.
 *  3. Breathe on the sensor: humidity rises.
 *
 *  PASS if: room values (about 20-30 C, 30-70%) with no read errors,
 *  and the values change in steps 2 and 3.
 */

#include <DHT.h>

#define DHT_PIN  17
#define DHT_TYPE DHT11

DHT dht(DHT_PIN, DHT_TYPE);
int okCount = 0;
int errorCount = 0;

void setup() {
  Serial.begin(115200);
  delay(2000);
  Serial.println("===== DHT11 test =====");
  dht.begin();
}

void loop() {
  delay(2000);  // the DHT11 needs about 2 s between readings

  float h = dht.readHumidity();
  float t = dht.readTemperature();

  if (isnan(h) || isnan(t)) {
    errorCount++;
    Serial.printf("Problem: no reading (%d errors) - check +, - and S on IO17\n", errorCount);
    return;
  }

  okCount++;
  Serial.printf("Reading %d: Temperature %.1f C   Humidity %.0f %%\n", okCount, t, h);
}