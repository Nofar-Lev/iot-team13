/*
 * ============================================================
 *  Network test 3 - MQTT with a cloud broker
 *  Board: Guition JC3248W535C (ESP32-S3)
 *  Project: Configurable Ambient Reminder & Info Display - Group 13
 * ============================================================
 *  Environment: same as board_test.ino.
 *  Library: PubSubClient (Nick O'Leary).
 *  Broker for testing: broker.hivemq.com, port 1883 (public).
 *  On the PC: MQTT Explorer connected to the same broker.
 *
 *  STEPS
 *  1. Connect to the broker; publish "online" to group13/status.
 *  2. Every 5 s publish a counter to group13/count (see it in MQTT Explorer).
 *  3. Round trip: publish a ping and receive it back; print the delay.
 *  4. From MQTT Explorer publish any text to group13/cmd:
 *     the board prints it immediately.
 *  5. Offline message: with the board UNPLUGGED, publish to group13/cmd
 *     with "retain" ticked. Plug the board in: it receives the message
 *     on start (this is how waiting reminders reach the display).
 *  6. Last will: unplug the board. Within about 15 s MQTT Explorer shows
 *     group13/status = "offline" (this is how the admin learns the
 *     display went offline).
 *
 *  PASS if: all 6 steps work as described.
 */

#include <WiFi.h>
#include <PubSubClient.h>

const char *WIFI_NAME = "YOUR_WIFI";
const char *WIFI_PASS = "YOUR_PASSWORD";

const char *BROKER = "broker.hivemq.com";
const int   PORT   = 1883;

#define T_STATUS "group13/status"
#define T_COUNT  "group13/count"
#define T_CMD    "group13/cmd"
#define T_PING   "group13/ping"

WiFiClient net;
PubSubClient mqtt(net);
unsigned long pingSentAt = 0;

void onMessage(char *topic, byte *payload, unsigned int len) {
  String msg;
  for (unsigned int i = 0; i < len; i++) msg += (char)payload[i];

  if (String(topic) == T_PING) {
    Serial.printf("Step 3: round trip %lu ms - PASS\n", millis() - pingSentAt);
  } else {
    Serial.printf("Step 4/5: received on %s: \"%s\" - PASS\n", topic, msg.c_str());
  }
}

void connectMqtt() {
  String id = "group13-display-" + String((uint32_t)ESP.getEfuseMac(), HEX);
  while (!mqtt.connected()) {
    Serial.print("Connecting to MQTT broker... ");
    // Last will: if the board disappears, the broker publishes "offline"
    if (mqtt.connect(id.c_str(), T_STATUS, 1, true, "offline")) {
      Serial.println("connected");
      mqtt.publish(T_STATUS, "online", true);
      mqtt.subscribe(T_CMD, 1);
      mqtt.subscribe(T_PING);
      Serial.println("Step 1: connected, status = online - PASS");
    } else {
      Serial.printf("failed (state %d), retry in 3 s\n", mqtt.state());
      delay(3000);
    }
  }
}

void setup() {
  Serial.begin(115200);
  delay(2000);
  Serial.println("===== Network test 3: MQTT =====");

  WiFi.begin(WIFI_NAME, WIFI_PASS);
  while (WiFi.status() != WL_CONNECTED) delay(250);
  Serial.printf("Wi-Fi connected, IP %s\n", WiFi.localIP().toString().c_str());

  mqtt.setServer(BROKER, PORT);
  mqtt.setCallback(onMessage);
  mqtt.setKeepAlive(10);  // broker notices a lost board after about 15 s
  connectMqtt();

  pingSentAt = millis();
  mqtt.publish(T_PING, "ping");
}

void loop() {
  if (!mqtt.connected()) connectMqtt();
  mqtt.loop();

  static unsigned long last = 0;
  static int count = 0;
  if (millis() - last > 5000) {
    last = millis();
    char text[16];
    sprintf(text, "%d", ++count);
    mqtt.publish(T_COUNT, text);
    Serial.printf("Step 2: published count %d\n", count);
  }
}