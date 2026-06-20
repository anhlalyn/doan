import os
from dotenv import load_dotenv

# 1. Tải các biến từ file .env (nếu có)
load_dotenv()

# 2. Xác định thư mục gốc của dự án
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

class Config:
    # --- CẤU HÌNH DATABASE ---
    DB_HOST = os.getenv('DB_HOST', 'localhost')
    DB_USER = os.getenv('DB_USER', 'root')
    DB_PASSWORD = os.getenv('DB_PASSWORD', '')
    DB_NAME = os.getenv('DB_NAME', 'smart_parking_db')

    # --- CẤU HÌNH AI MODEL ---
    # Đường dẫn trỏ thẳng vào file ONNX bạn đã tải về
    MODEL_PATH = os.path.join(BASE_DIR, 'plate_model', 'weights', 'best.pt')
    MODEL_CONFIDENCE = float(os.getenv('MODEL_CONFIDENCE', 0.4))
    MODEL_IMAGE_SIZE = int(os.getenv('MODEL_IMAGE_SIZE', 640))
    MODEL_MAX_DETECTIONS = int(os.getenv('MODEL_MAX_DETECTIONS', 1))
    OCR_GPU = os.getenv('OCR_GPU', '1').lower() in ('1', 'true', 'yes', 'on')
    OCR_VARIANT_LIMIT = int(os.getenv('OCR_VARIANT_LIMIT', 2))
    OCR_HIGH_CONFIDENCE = float(os.getenv('OCR_HIGH_CONFIDENCE', 0.82))
    DETECTION_FRAME_SKIP = max(1, int(os.getenv('DETECTION_FRAME_SKIP', 2)))
    OCR_INTERVAL_FRAMES = max(1, int(os.getenv('OCR_INTERVAL_FRAMES', 2)))
    PLATE_CHANGE_THRESHOLD = float(os.getenv('PLATE_CHANGE_THRESHOLD', 0.9))

    # --- CẤU HÌNH CAMERA ---
    # Camera 01: Nhận diện (Webcam)
    source_det = os.getenv('CAMERA_DETECTION', '0')
    CAM_DETECTION = int(source_det) if source_det.isdigit() else source_det

    # Camera 02: Giám sát (Điện thoại IP Webcam)
    CAM_MONITOR = os.getenv('CAMERA_MONITOR', 'http://172.20.10.5:8080/video')

    # --- CẤU HÌNH MQTT CLOUD ---
    MQTT_BROKER = os.getenv('MQTT_BROKER', '')
    MQTT_PORT = int(os.getenv('MQTT_PORT', 8883))
    MQTT_USER = os.getenv('MQTT_USER', '')
    MQTT_PASSWORD = os.getenv('MQTT_PASSWORD', '')

    # --- CẤU HÌNH FLASK ---
    SECRET_KEY = os.getenv('SECRET_KEY', 'luyen_parking_secret_key')
    JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY', SECRET_KEY)
    DEBUG = False # Để False để tránh lỗi MQTT kết nối 2 lần

    # --- QUYỀN ADMIN CHO APP QUẢN LÝ ---
    ADMIN_PHONE = os.getenv('ADMIN_PHONE', 'admin')
    ADMIN_PASSWORD = os.getenv('ADMIN_PASSWORD', 'admin123')

    # --- GUEST PARKING FEE / RFID WALLET ---
    GUEST_FEE_GRACE_MINUTES = int(os.getenv('GUEST_FEE_GRACE_MINUTES', 15))
    GUEST_FEE_FIRST_HOUR = int(os.getenv('GUEST_FEE_FIRST_HOUR', 5000))
    GUEST_FEE_NEXT_HOUR = int(os.getenv('GUEST_FEE_NEXT_HOUR', 3000))
