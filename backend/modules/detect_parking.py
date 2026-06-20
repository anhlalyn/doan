import cv2
import pickle
import os
import numpy as np
import requests
import time
import threading
from dotenv import load_dotenv

# ================= CONFIG =================
load_dotenv()

camera_source = os.getenv("CAMERA_SOURCE")
API_URL = "http://127.0.0.1:5000/api/update-parking"

SEND_INTERVAL = 0.3
API_TIMEOUT_SECONDS = 0.35

if camera_source and camera_source.isdigit():
    camera_source = int(camera_source)

# ================= LOAD SLOT =================
with open('parking_slots.pkl', 'rb') as f:
    posList = pickle.load(f)

last_send_time = 0
 
sending = False  # tránh spam thread


# ================= API THREAD =================
def send_api(results):
    global sending
    try:
        sending = True
        requests.post(API_URL, json={"slots": results}, timeout=API_TIMEOUT_SECONDS)
    except:
        pass
    finally:
        sending = False


class LatestFrameCapture:
    def __init__(self, source):
        self.cap = self._open_capture(source)
        self.frame = None
        self.ok = False
        self.running = self.cap.isOpened()
        self.lock = threading.Lock()
        self.thread = None

    def _open_capture(self, source):
        if isinstance(source, str) and source.startswith(("http://", "https://", "rtsp://")):
            cap = cv2.VideoCapture(source, cv2.CAP_FFMPEG)
            if not cap.isOpened():
                cap = cv2.VideoCapture(source)
        else:
            cap = cv2.VideoCapture(source)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        return cap

    def isOpened(self):
        return self.cap.isOpened()

    def start(self):
        if self.running:
            self.thread = threading.Thread(target=self._reader, daemon=True)
            self.thread.start()
        return self

    def _reader(self):
        while self.running:
            ok, frame = self.cap.read()
            with self.lock:
                self.ok = ok
                if ok:
                    self.frame = frame
            if not ok:
                time.sleep(0.02)

    def read(self):
        with self.lock:
            if self.frame is None:
                return False, None
            return self.ok, self.frame.copy()

    def release(self):
        self.running = False
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=0.5)
        self.cap.release()


# ================= DETECT =================
def checkParkingSpace(imgPro, img):
    spaceCounter = 0
    slot_results = []

    for i, pos in enumerate(posList):
        x, y, w, h = pos

        imgCrop = imgPro[y:y+h, x:x+w]
        if imgCrop.size == 0:
            continue

        # crop viền
        pad = int(min(w, h) * 0.1)
        if pad > 0:
            imgCrop = imgCrop[pad:-pad, pad:-pad]

        count = cv2.countNonZero(imgCrop)

        area = imgCrop.shape[0] * imgCrop.shape[1]
        ratio = count / area

        # ===== LOGIC NỀN ĐEN =====
        if ratio > 0.3:   # 🔥 tăng lên cho ổn định
            status = "Full"
            color = (0, 255, 0)
            spaceCounter += 1
        else:
            status = "Empty"
            color = (0, 0, 255)

        cv2.rectangle(img, (x, y), (x+w, y+h), color, 2)

        cv2.putText(img, f"ID:{i+1}", (x, y+20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

        cv2.putText(img, f"{int(ratio*100)}%",
                    (x, y+h-5),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4,
                    (255, 255, 255), 1)

        slot_results.append({
            "id": i + 1,
            "status": status
        })

    cv2.putText(img,
                f'CO XE: {spaceCounter}/{len(posList)}',
                (20, 50),
                cv2.FONT_HERSHEY_SIMPLEX,
                1, (255, 255, 0), 2)

    return slot_results


# ================= MAIN =================
def run_parking_ai():
    global last_send_time, sending

    cap = LatestFrameCapture(camera_source)

    if not cap.isOpened():
        print("❌ Không mở được camera")
        return
    cap.start()

    while True:
        success, img = cap.read()
        if not success:
            print("⚠️ Lỗi frame")
            time.sleep(0.02)
            continue

        # ===== XỬ LÝ ẢNH (ỔN ĐỊNH HƠN) =====
        imgGray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        # 🔥 Tự động cân sáng
        imgGray = cv2.equalizeHist(imgGray)

        imgBlur = cv2.GaussianBlur(imgGray, (5, 5), 1)

        # 🔥 Threshold động theo ánh sáng
        _, imgThresh = cv2.threshold(
            imgBlur,
            0,
            255,
            cv2.THRESH_BINARY + cv2.THRESH_OTSU
        )

        kernel = np.ones((3, 3), np.uint8)
        imgThresh = cv2.morphologyEx(imgThresh, cv2.MORPH_OPEN, kernel)
        imgThresh = cv2.morphologyEx(imgThresh, cv2.MORPH_CLOSE, kernel)

        # ===== DETECT =====
        results = checkParkingSpace(imgThresh, img)

        # ===== GỬI API (ANTI SPAM) =====
        if time.time() - last_send_time > SEND_INTERVAL and not sending:
            threading.Thread(
                target=send_api,
                args=(results,),
                daemon=True
            ).start()
            last_send_time = time.time()

        # ===== HIỂN THỊ =====
        cv2.imshow("AI Detect", img)
        cv2.imshow("Threshold", imgThresh)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()


# ================= RUN =================
if __name__ == "__main__":
    run_parking_ai()
