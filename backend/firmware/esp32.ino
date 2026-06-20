#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>
#include <ESP32Servo.h>
#include <LiquidCrystal_I2C.h>
#include <SPI.h>
#include <MFRC522.h>

// ================= WIFI =================
const char* ssid = "anhlalyn";
const char* password = "12345789";

// ================= MQTT =================
const char* mqtt_server = "1b109cda0d224abcaef01224c2e9bd06.s1.eu.hivemq.cloud";
const int mqtt_port = 8883;
const char* mqtt_user = "anhlalyn";
const char* mqtt_pass = "Dinhluyen1403@";

const char* topic_control = "parking/control";
const char* topic_request_ai = "parking/request_ai";

// ================= FLASK =================
const char* flask_server = "http://172.20.10.4:5000";
const uint16_t HTTP_TIMEOUT_MS = 3000;
const unsigned long PROCESSING_TIMEOUT_MS = 180000;

// ================= PIN =================
#define IR_PIN 34
#define SERVO_PIN 13
#define RST_PIN 4
#define SS_PIN 5

// ================= OBJECT =================
LiquidCrystal_I2C lcd(0x27, 16, 2);
Servo barrier;
MFRC522 rfid(SS_PIN, RST_PIN);
WiFiClientSecure espClient;
PubSubClient client(espClient);

// ================= STATE =================
bool isProcessing = false;
unsigned long processingStartedAt = 0;

void showReadyScreen() {
  lcd.clear();
  lcd.print("He thong SS!");
}

void resetProcessingState(bool showReady = true) {
  isProcessing = false;
  processingStartedAt = 0;
  if (showReady) {
    showReadyScreen();
  }
}

// ================= RFID -> FLASK =================
bool postRFIDToFlask(String uid) {
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("WiFi mat ket noi");
    lcd.clear();
    lcd.print("Mat WiFi");
    delay(1500);
    resetProcessingState();
    return false;
  }

  HTTPClient http;
  String url = String(flask_server) + "/api/rfid_scan";

  http.begin(url);
  http.addHeader("Content-Type", "application/json");
  http.setConnectTimeout(HTTP_TIMEOUT_MS);
  http.setTimeout(HTTP_TIMEOUT_MS);

  StaticJsonDocument<128> doc;
  doc["rfid_tag"] = uid;

  String body;
  serializeJson(doc, body);

  int code = http.POST(body);

  if (code <= 0) {
    Serial.printf("HTTP loi: %s\n", http.errorToString(code).c_str());
    lcd.clear();
    lcd.print("Loi ket noi");
    lcd.setCursor(0, 1);
    lcd.print("Thu lai");
    http.end();
    delay(1500);
    if (isProcessing) {
      lcd.clear();
      lcd.print("Quet lai the");
    } else {
      showReadyScreen();
    }
    return false;
  }

  String response = http.getString();
  Serial.println("Response: " + response); // DEBUG

  StaticJsonDocument<512> res;
  DeserializationError error = deserializeJson(res, response);

  if (error) {
    Serial.println("JSON loi!");
    lcd.clear();
    lcd.print("Server loi");
    http.end();
    delay(1500);
    if (isProcessing) {
      lcd.clear();
      lcd.print("Quet lai the");
    } else {
      resetProcessingState();
    }
    return false;
  }

  const char* status = res["status"] | "fail";
  const char* message = res["msg"] | "";
  const char* type = res["type"] | "";
  float parkingFee = res["parking_fee"] | 0.0;
  const char* durationText = res["duration_text"] | "";

  http.end();

  Serial.printf("RFID status=%s type=%s msg=%s\n", status, type, message);

  if (String(status) == "success") {
    lcd.clear();
    if (String(type) == "exit") {
      lcd.print("Phi gui xe:");
      lcd.setCursor(0, 1);
      lcd.print((int)parkingFee);
      lcd.print(" VND");
      delay(2000);

      lcd.clear();
      if (strlen(durationText) > 0) {
        lcd.print("Thoi gian:");
        lcd.setCursor(0, 1);
        lcd.print(durationText);
      } else {
        lcd.print("Xe duoc ra");
      }
    } else {
      lcd.print("The hop le");
      lcd.setCursor(0, 1);
      lcd.print("Cho mo cong");
    }
    isProcessing = false;
    processingStartedAt = 0;
    return true;
  }

  if (String(status) == "no_pending") {
    lcd.clear();
    lcd.print("Chua co xe cho");
    lcd.setCursor(0, 1);
    lcd.print("Nhan dien");
    delay(1800);
    resetProcessingState();
    return false;
  }

  lcd.clear();
  if (strlen(message) > 0) {
    lcd.print(message);
  } else {
    lcd.print("The loi");
  }
  delay(2000);
  if (isProcessing) {
    lcd.clear();
    lcd.print("Quet lai the");
  } else {
    showReadyScreen();
  }
  return false;
}

// ================= OPEN BARRIER =================
void openBarrier() {
  lcd.clear();
  lcd.print("MOI VAO!");
  barrier.write(90);
  delay(5000);
  barrier.write(0);
  resetProcessingState();
}

// ================= MQTT CALLBACK =================
void callback(char* topic, byte* payload, unsigned int length) {
  StaticJsonDocument<200> doc;
  DeserializationError error = deserializeJson(doc, payload, length);

  if (error) {
    Serial.println("MQTT JSON loi");
    return;
  }

  const char* status = doc["status"] | "";
  const char* message = doc["message"] | "";

  Serial.println("MQTT: " + String(status));

  if (String(status) == "open") {
    openBarrier();
  } else if (String(status) == "display") {
    lcd.clear();
    lcd.print(message);
  } else if (String(status) == "close") {
    resetProcessingState();
  } else if (String(status) == "denied") {
    lcd.clear();
    lcd.print("Tu choi!");
    delay(2000);
    if (isProcessing) {
      lcd.clear();
      lcd.print("Quet lai the");
    } else {
      resetProcessingState();
    }
  }
}

// ================= SETUP =================
void setup() {
  Serial.begin(115200);

  pinMode(IR_PIN, INPUT);

  lcd.init();
  lcd.backlight();
  lcd.print("Dang khoi dong");

  barrier.attach(SERVO_PIN);
  barrier.write(0);

  SPI.begin();
  rfid.PCD_Init();

  // WIFI
  WiFi.begin(ssid, password);
  Serial.print("Dang ket noi WiFi");
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println("\nWiFi OK");

  // MQTT
  espClient.setInsecure();
  client.setServer(mqtt_server, mqtt_port);
  client.setCallback(callback);

  lcd.clear();
  showReadyScreen();
}

// ================= MQTT RECONNECT =================
void reconnect() {
  while (!client.connected()) {
    Serial.print("MQTT dang ket noi...");
    if (client.connect("ESP32_Parking", mqtt_user, mqtt_pass)) {
      Serial.println("OK");
      client.subscribe(topic_control);
    } else {
      Serial.println("That bai -> retry");
      delay(3000);
    }
  }
}

// ================= LOOP =================
void loop() {
  if (!client.connected()) reconnect();
  client.loop();

  int irState = digitalRead(IR_PIN);

  // 🚗 XE ĐẾN
  if (irState == LOW && !isProcessing) {
    Serial.println("Co xe -> goi AI");

    lcd.clear();
    lcd.print("Dang doc bien so");

    StaticJsonDocument<50> doc;
    doc["trigger"] = "car_detected";

    char buffer[50];
    serializeJson(doc, buffer);

    client.publish(topic_request_ai, buffer);

    isProcessing = true;
    processingStartedAt = millis();
  }

  // 🚗 XE ĐI
  if (irState == HIGH && isProcessing) {
    Serial.println("Xe da di");
    resetProcessingState();
  }

  if (isProcessing && processingStartedAt > 0 && millis() - processingStartedAt > PROCESSING_TIMEOUT_MS) {
    Serial.println("Qua thoi gian cho xu ly -> reset");
    lcd.clear();
    lcd.print("Het TG cho");
    lcd.setCursor(0, 1);
    lcd.print("Moi thu lai");
    delay(1500);
    resetProcessingState();
  }

  // 💳 RFID
  if (rfid.PICC_IsNewCardPresent() && rfid.PICC_ReadCardSerial()) {

    String uid = "";
    for (byte i = 0; i < rfid.uid.size; i++) {
      if (rfid.uid.uidByte[i] < 0x10) uid += "0";  // FIX CHÍNH
      uid += String(rfid.uid.uidByte[i], HEX);
    }
    uid.toUpperCase();

    Serial.println("UID: " + uid);

    lcd.clear();
    lcd.print("Check Card");

    postRFIDToFlask(uid);

    rfid.PICC_HaltA();
    delay(1000);
  }
}
