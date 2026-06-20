import cv2
import pickle
import os
from dotenv import load_dotenv

load_dotenv()

camera_source = os.getenv("CAMERA_SOURCE")

if camera_source and camera_source.isdigit():
    camera_source = int(camera_source)


def run_draw_slots():
    print("Camera source:", camera_source)

    cap = cv2.VideoCapture(camera_source, cv2.CAP_FFMPEG)

    if not cap.isOpened():
        print("❌ Không mở được camera")    
        return

    # load slot
    try:
        with open('parking_slots.pkl', 'rb') as f:
            posList = pickle.load(f)
    except:
        posList = []

    drawing = False
    x_start, y_start = -1, -1

    def mouseClick(events, x, y, flags, params):
        nonlocal x_start, y_start, drawing, posList

        if events == cv2.EVENT_LBUTTONDOWN:
            drawing = True
            x_start, y_start = x, y

        elif events == cv2.EVENT_LBUTTONUP:
            drawing = False
            w = x - x_start
            h = y - y_start

            if w < 0:
                x_start += w
                w = abs(w)
            if h < 0:
                y_start += h
                h = abs(h)

            posList.append((x_start, y_start, w, h))

            with open('parking_slots.pkl', 'wb') as f:
                pickle.dump(posList, f)

        elif events == cv2.EVENT_RBUTTONDOWN:
            for i, pos in enumerate(posList):
                x1, y1, w, h = pos
                if x1 < x < x1 + w and y1 < y < y1 + h:
                    posList.pop(i)
                    break

            with open('parking_slots.pkl', 'wb') as f:
                pickle.dump(posList, f)

    print("👉 Chuột TRÁI: vẽ | Chuột PHẢI: xóa | Nhấn Q để thoát")

    while True:
        success, img = cap.read()

        if not success or img is None:
            print("❌ Không nhận được frame")
            continue

        for pos in posList:
            x, y, w, h = pos
            cv2.rectangle(img, (x, y), (x + w, y + h), (255, 0, 255), 2)

        cv2.imshow("VE O DO XE", img)
        cv2.setMouseCallback("VE O DO XE", mouseClick)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()
print("🔥 ROY FILE ĐANG BỊ IMPORT")


# 🔥 QUAN TRỌNG NHẤT
if __name__ == "__main__":
    run_draw_slots()