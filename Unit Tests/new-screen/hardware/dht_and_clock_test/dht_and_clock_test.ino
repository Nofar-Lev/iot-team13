// dht_and_clock_test.ino
// DHT11 data on P1 RX (GPIO44) + DS3231 on P3 (IO17/IO18), both at the same time.
// Libraries: Adafruit DHT sensor library, RTClib

#include <Wire.h>
#include <RTClib.h>
#include <DHT.h>

#define CLOCK_SDA_PIN 17
#define CLOCK_SCL_PIN 18
#define DHT_PIN       44     // P1 "RX"
#define DHT_TYPE      DHT11

RTC_DS3231 clockUnit;
DHT dht(DHT_PIN, DHT_TYPE);
int goodReads = 0, badReads = 0;

void setup() {
  Serial.begin(115200);
  delay(1500);
  Serial.println("\n===== DHT11 on GPIO44 + DS3231 on IO17/IO18 =====");

  // 1. Who is on the clock's I2C bus
  Wire1.begin(CLOCK_SDA_PIN, CLOCK_SCL_PIN);
  Serial.print("I2C scan on IO17/IO18:");
  for (uint8_t a = 1; a < 127; a++) {
    Wire1.beginTransmission(a);
    if (Wire1.endTransmission() == 0) Serial.printf(" 0x%02X", a);
  }
  Serial.println();

  // 2. The clock
  if (clockUnit.begin(&Wire1)) Serial.println("Clock unit (DS3231): found");
  else Serial.println("Clock unit (DS3231): NOT found");

  // 3. The DHT11
  dht.begin();
  Serial.println("DHT11 started on GPIO44; first reading in 2 s");
}

void loop() {
  delay(2000);                        // the DHT11 gives a new reading at most every 2 s
  float t = dht.readTemperature();    // °C
  float h = dht.readHumidity();       // %
  DateTime now = clockUnit.now();

  if (isnan(t) || isnan(h)) {
    badReads++;
    Serial.printf("%02d:%02d:%02d  DHT11: READ FAILED   (good %d, failed %d)\n",
                  now.hour(), now.minute(), now.second(), goodReads, badReads);
  } else {
    goodReads++;
    Serial.printf("%02d:%02d:%02d  DHT11: %.1f C, %.0f %%   (good %d, failed %d)\n",
                  now.hour(), now.minute(), now.second(), t, h, goodReads, badReads);
  }
}