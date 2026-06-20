# Smart Parking BDU

Hệ thống quản lý bãi xe thông minh gồm backend Flask, ứng dụng Flutter, MySQL, MQTT và module nhận diện biển số.

## Cấu trúc thư mục

```text
E:\DoAnNganh
├── backend/              # Flask API, web dashboard, xử lý AI/MQTT
│   ├── modules/          # Các blueprint và nghiệp vụ chính
│   ├── static/           # CSS, JS, hình ảnh web
│   ├── templates/        # Giao diện Flask
│   ├── utils/            # Tiện ích OCR/xử lý ảnh
│   ├── plate_model/      # Model nhận diện biển số đang dùng khi chạy
│   ├── main.py           # Điểm chạy backend
│   ├── config.py         # Cấu hình đọc từ .env
│   ├── database.py       # Khởi tạo/kết nối MySQL
│   ├── .env.example      # Mẫu cấu hình môi trường
│   └── requirements.txt
├── mobile_app/           # Ứng dụng Flutter
│   ├── lib/
│   ├── assets/
│   ├── android/
│   └── pubspec.yaml
├── data/
│   ├── database/         # File SQL tham khảo/backup
│   └── dataset/          # Dataset train/val cho model
├── docs/
│   └── report/           # Báo cáo, slide, poster, video demo
└── README.md
```

## Yêu cầu

- Python 3.10 trở lên
- MySQL Server
- Flutter SDK
- Git nếu muốn quản lý phiên bản

## Chạy backend Flask

Mở terminal tại thư mục backend:

```powershell
cd E:\DoAnNganh\backend
```

Tạo và kích hoạt môi trường ảo:

```powershell
python -m venv venv
venv\Scripts\activate
```

Cài thư viện:

```powershell
pip install -r requirements.txt
```

Tạo file `.env` từ mẫu:

```powershell
copy .env.example .env
```

Sau đó chỉnh `DB_PASSWORD`, thông tin MQTT và camera cho đúng máy của bạn.

Chạy backend:

```powershell
python main.py
```

Web chạy tại:

```text
http://127.0.0.1:5000
```

Backend sẽ tự tạo database và các bảng cần thiết khi khởi động, miễn là MySQL đang chạy và thông tin trong `.env` đúng.

## Chạy ứng dụng Flutter

Mở terminal tại thư mục mobile:

```powershell
cd E:\DoAnNganh\mobile_app
```

Cài dependencies và chạy app:

```powershell
flutter pub get
flutter run
```

Lưu ý API:

- Android Emulator dùng `http://10.0.2.2:5000/api`
- Điện thoại thật dùng IP LAN của máy chạy backend, ví dụ `http://192.168.1.10:5000/api`
- Có thể đổi nhanh API khi chạy Flutter:

```powershell
flutter run --dart-define=API_BASE_URL=http://192.168.1.10:5000/api
```

## Tối ưu hiệu năng AI

Các biến trong `.env` có thể chỉnh để máy chạy nhẹ hơn:

```env
MODEL_CONFIDENCE=0.4
MODEL_IMAGE_SIZE=640
MODEL_MAX_DETECTIONS=1
OCR_GPU=1
OCR_VARIANT_LIMIT=2
OCR_HIGH_CONFIDENCE=0.82
DETECTION_FRAME_SKIP=2
OCR_INTERVAL_FRAMES=2
PLATE_CHANGE_THRESHOLD=0.9
```

Nếu máy yếu, có thể đặt `OCR_VARIANT_LIMIT=1`, tăng `DETECTION_FRAME_SKIP=3`, hoặc đặt `OCR_GPU=0` nếu GPU khởi tạo chậm/lỗi.

## Lỗi thường gặp

### Backend không kết nối được MySQL

- Kiểm tra MySQL đã chạy chưa
- Kiểm tra `DB_HOST`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` trong `backend\.env`
- Kiểm tra tài khoản MySQL có quyền tạo database/bảng không

### App Flutter không gọi được API

- Kiểm tra backend đã chạy ở port `5000`
- Nếu dùng Android Emulator, giữ `baseUrl` là `http://10.0.2.2:5000`
- Nếu dùng điện thoại thật, đổi `baseUrl` sang IP LAN của máy tính và đảm bảo cùng mạng Wi-Fi

### Web mở được nhưng không có dữ liệu

- Kiểm tra log terminal backend
- Kiểm tra API `/api/stats`, `/api/history/get_all_logs`, `/api/sub/plans`
- Kiểm tra database có các bảng `app_customers`, `registered_users`, `parking_logs`, `subscription_plans`
