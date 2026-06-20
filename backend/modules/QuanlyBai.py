import cv2
import pickle
import numpy as np
import requests

# Load tọa độ đã vẽ ở Bước 1
with open('parking_slots.pkl', 'rb') as f:
    posList = pickle.load(f)

width, height = 100, 150
API_URL = "http://127.0.0.1:5000/api/update-parking" # URL Server của Luyến

def checkParkingSpace(imgPro, img):
    spaceCounter = 0
    results = []

    for i, pos in enumerate(posList):
        x, y = pos
        imgCrop = imgPro[y:y + height, x:x + width]
        count = cv2.countNonZero(imgCrop) # Đếm số điểm ảnh trắng (vật thể)

        # Nếu số điểm ảnh trắng ít -> Ô trống. Nhiều -> Có xe.
        if count < 900: # Ngưỡng này Luyến tự điều chỉnh tùy ánh sáng
            color = (0, 255, 0) # Xanh
            status = "Empty"
            spaceCounter += 1
        else:
            color = (0, 0, 255) # Đỏ
            status = "Full"

        cv2.rectangle(img, pos, (pos[0] + width, pos[1] + height), color, 2)
        results.append({"id": i + 1, "status": status})

    # Gửi dữ liệu lên Server
    try:
        requests.post(API_URL, json={"slots": results})
    except:
        pass

# Phần loop chính để đọc Webcam
cap = cv2.VideoCapture(0)
while True:
    success, img = cap.read()
    imgGray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    imgBlur = cv2.GaussianBlur(imgGray, (3, 3), 1)
    imgThreshold = cv2.adaptiveThreshold(imgBlur, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                         cv2.THRESH_BINARY_INV, 25, 16)
    
    checkParkingSpace(imgThreshold, img)
    cv2.imshow("He thong quan ly bai xe BDU", img)
    if cv2.waitKey(10) & 0xFF == ord('q'):
        break