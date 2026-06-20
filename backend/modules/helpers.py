import os
import base64
import datetime

from config import BASE_DIR

PENDING_GUEST_TIMEOUT_SECONDS = 180
PENDING_RFID_ENROLLMENT_TIMEOUT_SECONDS = 60
pending_rfid_session = None
pending_rfid_enrollment = None
CAPTURE_DIR = os.path.join(BASE_DIR, "static", "captures")

def ensure_capture_dir():
    os.makedirs(CAPTURE_DIR, exist_ok=True)

def save_base64_image(plate_num, image_b64, now):
    ensure_capture_dir()
    safe_plate = "".join(ch for ch in plate_num if ch.isalnum() or ch in "-.") or "plate"
    img_name = f"{safe_plate}_{now.strftime('%H%M%S')}.jpg"
    img_path = os.path.join("static", "captures", img_name)
    abs_img_path = os.path.join(BASE_DIR, img_path)
    if image_b64:
        with open(abs_img_path, "wb") as fh:
            fh.write(base64.b64decode(image_b64))
    return img_path

def set_pending_rfid_session(session_data):
    global pending_rfid_session
    pending_rfid_session = session_data

def get_pending_rfid_session():
    global pending_rfid_session
    if not pending_rfid_session:
        return None
    age = (datetime.datetime.now() - pending_rfid_session["detected_at"]).total_seconds()
    if age > PENDING_GUEST_TIMEOUT_SECONDS:
        pending_rfid_session = None
        return None
    return pending_rfid_session

def clear_pending_rfid_session():
    global pending_rfid_session
    pending_rfid_session = None

def set_pending_guest(plate_num, image_path, detected_at):
    set_pending_rfid_session({
        "action": "entry",
        "plate": plate_num,
        "image_path": image_path,
        "detected_at": detected_at,
    })

def get_pending_guest():
    session = get_pending_rfid_session()
    if session and session.get("action") == "entry":
        return session
    return None

def clear_pending_guest():
    clear_pending_rfid_session()

def set_pending_rfid_enrollment(enrollment_data):
    global pending_rfid_enrollment
    pending_rfid_enrollment = enrollment_data

def get_pending_rfid_enrollment():
    global pending_rfid_enrollment
    if not pending_rfid_enrollment:
        return None

    status = pending_rfid_enrollment.get("status")
    if status == "waiting":
        age = (datetime.datetime.now() - pending_rfid_enrollment["started_at"]).total_seconds()
        if age > PENDING_RFID_ENROLLMENT_TIMEOUT_SECONDS:
            pending_rfid_enrollment["status"] = "expired"
            pending_rfid_enrollment["msg"] = "Hết thời gian chờ quét thẻ RFID"

    return pending_rfid_enrollment

def clear_pending_rfid_enrollment():
    global pending_rfid_enrollment
    pending_rfid_enrollment = None
