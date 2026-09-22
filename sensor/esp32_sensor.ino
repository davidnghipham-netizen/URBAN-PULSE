/*
  Urban Pulse ESP32 sensor node.
  Hardware example:
    - ESP32
    - DHT22 temperature/humidity sensor

  Install the DHT sensor library before compiling.
  Change SERVER_URL to the IP address of the computer running FastAPI.
*/

#include <WiFi.h>
#include <HTTPClient.h>
#include "DHT.h"

#define DHTPIN 4
#define DHTTYPE DHT22

const char* WIFI_SSID = "YOUR_WIFI_NAME";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";
const char* SERVER_URL = "http://192.168.1.100:8000/measurements";

DHT dht(DHTPIN, DHTTYPE);

void setup() {
  Serial.begin(115200);
  dht.begin();

  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.print("Connecting to WiFi");

  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }

  Serial.println();
  Serial.println("WiFi connected");
  Serial.println(WiFi.localIP());
}

void loop() {
  float temperature = dht.readTemperature();
  float humidity = dht.readHumidity();

  if (isnan(temperature) || isnan(humidity)) {
    Serial.println("Sensor read failed.");
    delay(5000);
    return;
  }

  if (WiFi.status() == WL_CONNECTED) {
    HTTPClient http;
    http.begin(SERVER_URL);
    http.addHeader("Content-Type", "application/json");

    String json =
      "{\"device_id\":\"esp32_01\","
      "\"timestamp\":\"2026-01-01T00:00:00Z\","
      "\"latitude\":10.7769,"
      "\"longitude\":106.7009,"
      "\"temperature\":" + String(temperature, 2) + ","
      "\"humidity\":" + String(humidity, 2) + "}";

    int responseCode = http.POST(json);

    Serial.print("HTTP response: ");
    Serial.println(responseCode);

    http.end();
  }

  delay(30000);
}
