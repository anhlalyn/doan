import json
import ssl
import paho.mqtt.client as mqtt
from config import Config

mqtt_client = mqtt.Client()
_mqtt_started = False

def init_mqtt():
    global _mqtt_started
    if _mqtt_started:
        return
    if not Config.MQTT_BROKER:
        print("--- [MQTT] Chua cau hinh MQTT_BROKER, bo qua ket noi MQTT. ---")
        return

    mqtt_client.username_pw_set(Config.MQTT_USER, Config.MQTT_PASSWORD)
    mqtt_client.tls_set(cert_reqs=ssl.CERT_NONE) # Đổi thành NONE nếu certificate của HiveMQ gây lỗi kết nối
    
    def on_connect(client, userdata, flags, rc):
        if rc == 0:
            print("--- [MQTT] Da ket noi HiveMQ! ---")
            client.subscribe("parking/control")
            
    mqtt_client.on_connect = on_connect
    try:
        mqtt_client.connect(Config.MQTT_BROKER, Config.MQTT_PORT)
        mqtt_client.loop_start()
        _mqtt_started = True
    except Exception as exc:
        print(f"--- [MQTT] Khong the ket noi broker: {exc} ---")

def open_barrier(plate):
    payload = json.dumps({"status": "open", "plate": plate})
    print("📤 MQTT:", payload)
    mqtt_client.publish("parking/control", payload)

def close_barrier():
    mqtt_client.publish("parking/control", json.dumps({"status": "close", "plate": "ADMIN"}))

def show_led_message(message):
    payload = json.dumps({"status": "display", "message": message})
    mqtt_client.publish("parking/control", payload)

def send_app_notification(plate, title, body):
    payload = json.dumps({"title": title, "body": body, "plate": plate})
    mqtt_client.publish(f"parking/notify/{plate}", payload)
