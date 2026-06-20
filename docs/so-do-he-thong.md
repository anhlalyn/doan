# Sơ đồ hệ thống quản lý bãi xe thông minh

Tài liệu này tổng hợp các sơ đồ chính của đồ án Smart Parking BDU dựa trên source code hiện có: Flask backend, web dashboard, ứng dụng Flutter, MySQL, MQTT, ESP32, camera AI YOLO/EasyOCR và module giám sát ô đỗ.

## 1. Sơ đồ tổng quan hệ thống

```mermaid
flowchart LR
    User[Khách hàng] --> Mobile[Ứng dụng Flutter]
    Admin[Quản trị viên] --> Web[Web Dashboard Flask]
    Operator[Nhân viên vận hành] --> Desktop[Màn hình AI PyQt]

    CamPlate[Camera nhận diện biển số] --> Desktop
    CamSlot[Camera giám sát ô đỗ] --> Desktop
    Desktop -->|POST /api/receive_plate| Backend[Flask API]
    Desktop -->|POST /api/update-parking| Backend

    Mobile -->|REST API + JWT| Backend
    Web -->|Fetch API| Backend

    Backend --> MySQL[(MySQL smart_parking_db)]
    Backend -->|Publish parking/control| MQTT[MQTT Broker HiveMQ]
    ESP32[ESP32 + RFID + LCD + Servo + IR] -->|POST /api/rfid_scan| Backend
    ESP32 -->|Subscribe parking/control| MQTT
    ESP32 -->|Publish parking/request_ai| MQTT

    Backend -->|open/close/display| ESP32
```

## 2. Sơ đồ thành phần

```mermaid
flowchart TB
    subgraph Client["Tầng giao diện"]
        Flutter[Flutter Mobile App]
        Dashboard[Flask Web Dashboard]
        PyQt[PyQt AI Dashboard]
    end

    subgraph Backend["Tầng xử lý Flask"]
        Main[main.py]
        Auth[auth blueprint]
        Profile[profile blueprint]
        History[history blueprint]
        Subscription[subscription blueprint]
        Parking[parking blueprint]
        MQTTHandler[mqtt_handler.py]
        DBLayer[database.py]
    end

    subgraph AI["Tầng AI và camera"]
        Yolo[YOLO biển số]
        OCR[EasyOCR]
        SlotDetect[OpenCV slot detection]
    end

    subgraph IoT["Tầng IoT"]
        ESP[ESP32 firmware]
        RFID[Đọc thẻ RFID]
        LCD[LCD I2C]
        Servo[Servo barrier]
        IR[Cảm biến hồng ngoại]
    end

    Flutter --> Main
    Dashboard --> Main
    PyQt --> Yolo --> OCR --> Parking
    PyQt --> SlotDetect --> Parking

    Main --> Auth
    Main --> Profile
    Main --> History
    Main --> Subscription
    Main --> Parking
    Parking --> MQTTHandler
    Auth --> DBLayer
    Profile --> DBLayer
    History --> DBLayer
    Subscription --> DBLayer
    Parking --> DBLayer
    DBLayer --> MySQL[(MySQL)]

    Parking --> MQTTHandler --> ESP
    ESP --> RFID
    ESP --> LCD
    ESP --> Servo
    ESP --> IR
    ESP --> Parking
```

## 3. Sơ đồ use case tong quat

```mermaid
flowchart LR
    Khach[Khách hàng]
    Admin[Quản trị viên]
    Xe[Phuong tien]
    ESP[Thiet bi ESP32/RFID]
    AI[Hệ thống AI]

    UC1((Đăng ký / đăng nhập))
    UC2((Xem thông tin cá nhân))
    UC3((Đăng ký xe))
    UC4((Xem xe da dang ky))
    UC5((Xem lịch sử ra vao))
    UC6((Gia hạn goi))
    UC7((Quản lý tai khoan))
    UC8((Quản lý goi thang))
    UC9((Quản lý the RFID))
    UC10((Cài đặt bang gia va camera))
    UC11((Nhận diện biển số))
    UC12((Xu ly xe vao / xe ra))
    UC13((Mo / dong cong))
    UC14((Cập nhật trang thai ô đỗ))

    Khach --> UC1
    Khach --> UC2
    Khach --> UC3
    Khach --> UC4
    Khach --> UC5
    Khach --> UC6

    Admin --> UC7
    Admin --> UC8
    Admin --> UC9
    Admin --> UC10
    Admin --> UC13
    Admin --> UC5

    Xe --> UC11
    AI --> UC11
    AI --> UC14
    UC11 --> UC12
    ESP --> UC12
    UC12 --> UC13
```

## 4. Sơ đồ ERD cơ sở dữ liệu

```mermaid
erDiagram
    APP_CUSTOMERS {
        int id PK
        varchar phone_number UK
        varchar password_hash
        varchar full_name
        boolean is_admin
        datetime created_at
    }

    REGISTERED_USERS {
        int id PK
        int customer_id FK
        varchar plate_number UK
        varchar owner_name
        date expiry_date
        int plan_id FK
        varchar plan_name
        decimal subscription_amount
        varchar subscription_payment_status
        datetime last_subscription_at
    }

    PARKING_LOGS {
        int id_or_log_id PK
        varchar plate_number
        varchar rfid_tag
        varchar image_path
        enum vehicle_type
        datetime entry_time
        datetime exit_time
        decimal parking_fee
        decimal paid_amount
        varchar payment_status
    }

    SUBSCRIPTION_PLANS {
        int id PK
        varchar plan_name
        int months
        decimal price
        varchar description
        boolean is_active
        datetime created_at
    }

    ALLOWED_RFID_CARDS {
        int id PK
        varchar rfid_tag UK
        varchar owner_name
        boolean is_active
        datetime created_at
    }

    PARKING_SLOT_STATUS {
        int slot_id PK
        boolean is_occupied
        datetime updated_at
    }

    SYSTEM_SETTINGS {
        varchar setting_key PK
        varchar setting_value
        datetime updated_at
    }

    PAYMENT_TRANSACTIONS {
        int id PK
        int customer_id FK
        varchar plate_number
        decimal amount
        int duration_days
        datetime transaction_date
    }

    APP_CUSTOMERS ||--o{ REGISTERED_USERS : owns
    SUBSCRIPTION_PLANS ||--o{ REGISTERED_USERS : selected_by
    APP_CUSTOMERS ||--o{ PAYMENT_TRANSACTIONS : pays
    REGISTERED_USERS ||--o{ PARKING_LOGS : matches_plate
    ALLOWED_RFID_CARDS ||--o{ PARKING_LOGS : guest_card
```

Ghi chu: mot so quan he trong code dang duoc rang buoc bang logic ứng dụng thay vi foreign key vat ly trong MySQL.

## 5. Sơ đồ luong xe thành viên vao bai

```mermaid
sequenceDiagram
    participant Camera as Camera biển số
    participant AI as PyQt AI YOLO/EasyOCR
    participant API as Flask /api/receive_plate
    participant DB as MySQL
    participant MQTT as MQTT Broker
    participant ESP as ESP32 Barrier/LCD

    Camera->>AI: Gui frame video
    AI->>AI: Detect biển số bang YOLO
    AI->>AI: OCR va xac nhan qua nhieu frame
    AI->>API: POST plate + anh biển số
    API->>DB: Tìm log dang mo theo biển số
    DB-->>API: Khong co log dang mo
    API->>DB: Kiem tra registered_users con han
    DB-->>API: Thành viên hop le
    API->>DB: Insert parking_logs vehicle_type=MEMBER, payment_status=PAID
    API->>MQTT: Publish status=open, plate
    API->>MQTT: Publish display="CHAO ..."
    MQTT-->>ESP: Lenh mo cong va hien thi LCD
    ESP->>ESP: Mo servo, dong lai sau thoi gian cho
    API-->>AI: type=entry_member
```

## 6. Sơ đồ luong xe thành viên ra bai

```mermaid
sequenceDiagram
    participant Camera as Camera biển số
    participant AI as PyQt AI
    participant API as Flask /api/receive_plate
    participant DB as MySQL
    participant MQTT as MQTT Broker
    participant ESP as ESP32

    Camera->>AI: Frame biển số xe ra
    AI->>API: POST plate
    API->>DB: Tim parking_logs exit_time IS NULL
    DB-->>API: Co log MEMBER dang trong bai
    API->>DB: Cập nhật exit_time
    API->>MQTT: Publish status=open
    API->>MQTT: Publish display="TAM BIET"
    MQTT-->>ESP: Mo barrier
    API-->>AI: type=exit
```

## 7. Sơ đồ luong xe vãng lai vao bai

```mermaid
sequenceDiagram
    participant Camera as Camera biển số
    participant AI as PyQt AI
    participant API as Flask API
    participant DB as MySQL
    participant ESP as ESP32 RFID
    participant MQTT as MQTT Broker

    Camera->>AI: Frame xe vao
    AI->>API: POST /api/receive_plate
    API->>DB: Kiem tra xe dang trong bai
    DB-->>API: Khong co
    API->>DB: Kiem tra registered_users
    DB-->>API: Không phải thành viên / het han
    API->>DB: Dem so xe dang trong bai
    alt Bai day
        API->>MQTT: display="BAI DAY"
        API-->>AI: status=full
    else Con cho
        API->>API: Luu anh va tao pending guest
        API->>MQTT: display="QUET THE"
        API-->>AI: type=pending_rfid
        ESP->>API: POST /api/rfid_scan voi rfid_tag
        API->>DB: Kiem tra allowed_rfid_cards active
        DB-->>API: Thẻ hợp lệ
        API->>DB: Insert parking_logs GUEST + rfid_tag + UNPAID
        API->>MQTT: status=open
        API->>MQTT: display="WELCOME"
        MQTT-->>ESP: Mở cổng
    end
```

## 8. Sơ đồ luong xe vãng lai ra bai va tinh phi

```mermaid
sequenceDiagram
    participant Camera as Camera biển số
    participant AI as PyQt AI
    participant API as Flask API
    participant DB as MySQL
    participant ESP as ESP32 RFID
    participant MQTT as MQTT Broker

    Camera->>AI: Frame xe ra
    AI->>API: POST /api/receive_plate
    API->>DB: Tim parking_logs GUEST dang mo
    DB-->>API: Tra ve entry_time va rfid_tag
    API->>DB: Doc system_settings bang gia
    API->>API: Tính phí theo thoi gian gui
    API->>API: Tao pending_rfid_session action=exit
    API->>MQTT: display="QUET THE RA"
    API-->>AI: type=pending_rfid_exit + parking_fee

    ESP->>API: POST /api/rfid_scan
    API->>API: So sanh RFID voi the khi vao
    alt Sai the
        API->>MQTT: display="SAI THE"
        API-->>ESP: 403
    else Dung the
        API->>DB: Update exit_time, parking_fee, paid_amount, PAID
        API->>MQTT: status=open
        API->>MQTT: display="PHI ..."
        MQTT-->>ESP: Mở cổng va hien thi phi
        API-->>ESP: success exit
    end
```

## 9. Sơ đồ hoat dong xu ly biển số

```mermaid
flowchart TD
    A[Bat dau doc camera AI] --> B[Lay frame]
    B --> C{Den frame can detect?}
    C -- Khong --> D[Dung box detect gan nhat]
    C -- Co --> E[YOLO detect biển số]
    E --> F[Cat vung biển số]
    D --> F
    F --> G[Tao bien the anh: gray, otsu, adaptive, denoise]
    G --> H[EasyOCR doc ky tu]
    H --> I[Chuẩn hóa biển so]
    I --> J{Bien so hop le?}
    J -- Khong --> B
    J -- Co --> K[Them vao bo ung vien]
    K --> L{Du so frame xac nhan?}
    L -- Khong --> B
    L -- Co --> M[Chon biển số co diem tot nhat]
    M --> N{Trung biển số vua gui va chua het cooldown?}
    N -- Co --> B
    N -- Khong --> O[POST /api/receive_plate]
    O --> P[Cập nhật UI va lịch sử]
    P --> B
```

## 10. Sơ đồ hoat dong cập nhật ô đỗ

```mermaid
flowchart TD
    A[Camera giám sát toan canh] --> B[Lay frame]
    B --> C[Chuyen anh xam]
    C --> D[Blur + Canny/Dilate hoac Threshold]
    D --> E[Doc parking_slots.pkl]
    E --> F[Cat tung vung ô đỗ]
    F --> G[Dem pixel / canh noi bat]
    G --> H{Vuot nguong co xe?}
    H -- Co --> I[Trang thai Full]
    H -- Khong --> J[Trang thai Empty]
    I --> K[On dinh qua nhieu frame]
    J --> K
    K --> L[POST /api/update-parking]
    L --> M[Cập nhật parking_slot_status]
    M --> N[Web/Mobile doc /api/parking-slots]
```

## 11. Sơ đồ luong đăng nhập va phan quyen mobile

```mermaid
sequenceDiagram
    participant User as Nguoi dung
    participant App as Flutter App
    participant API as Flask Auth API
    participant DB as MySQL
    participant Storage as Secure Storage

    User->>App: Nhap so dien thoai va mat khau
    App->>API: POST /api/auth/login
    API->>DB: Tim app_customers theo phone_number
    DB-->>API: Thong tin tai khoan
    API->>API: Kiem tra password hash
    API-->>App: JWT + customer_id + is_admin
    App->>Storage: Luu access_token va thong tin user
    alt is_admin = true
        App->>App: Chuyen den man hinh admin
    else Khách hàng
        App->>App: Chuyển đến dashboard khách hàng
    end
```

## 12. Sơ đồ API backend

```mermaid
flowchart LR
    API[Flask API] --> Auth["/api/auth"]
    API --> History["/api/history"]
    API --> Sub["/api/sub"]
    API --> Profile["/api/profile"]
    API --> Parking["/api"]
    API --> WebRoutes[Web routes]

    Auth --> A1[POST /register]
    Auth --> A2[POST /login]
    Auth --> A3[POST /forgot-password]

    History --> H1[GET /get_members]
    History --> H2[GET /get_customers]
    History --> H3[CRUD /customers]
    History --> H4[CRUD /registered-vehicles]
    History --> H5[GET /get_all_logs]
    History --> H6[GET /my-vehicles/:id]
    History --> H7[POST /register-vehicle]
    History --> H8[DELETE /delete-vehicle/:plate]
    History --> H9[POST /renew-vehicle]
    History --> H10[GET /my-logs]

    Sub --> S1[GET/POST /plans]
    Sub --> S2[PUT/DELETE /plans/:id]
    Sub --> S3[POST /register-customer]
    Sub --> S4[POST /request-extend]

    Profile --> P1[GET /me]
    Profile --> P2[POST /change-password]

    Parking --> PK1[POST /receive_plate]
    Parking --> PK2[POST /rfid_scan]
    Parking --> PK3[POST /force-open]
    Parking --> PK4[POST /force-close]
    Parking --> PK5[GET /parking-slots + POST /update-parking]
    Parking --> PK6[GET/POST /guest-fee-settings]
    Parking --> PK7[GET/POST /camera-settings]
    Parking --> PK8[CRUD /rfid-cards]
    Parking --> PK9[RFID enroll endpoints]
    Parking --> PK10[GET /stats]

    WebRoutes --> W1["/dashboard"]
    WebRoutes --> W2["/dashboard/logs"]
    WebRoutes --> W3["/dashboard/accounts"]
    WebRoutes --> W4["/dashboard/plans"]
    WebRoutes --> W5["/dashboard/settings"]
```

## 13. Sơ đồ triển khai

```mermaid
flowchart TB
    subgraph PC["Máy tính chạy backend và AI"]
        Flask[Python Flask :5000]
        PyQt[PyQt AI App]
        MySQL[(MySQL Server)]
        Models[YOLO model + EasyOCR]
        WebStatic[Templates + Static assets]
    end

    subgraph Network["Mang LAN / Internet"]
        HiveMQ[HiveMQ Cloud MQTT :8883 TLS]
        Wifi[Wi-Fi/LAN]
    end

    subgraph Hardware["Thiet bi bai xe"]
        ESP[ESP32]
        Servo[Servo cong chan]
        RFID[MFRC522 RFID]
        LCD[LCD I2C]
        IR[Cam bien IR]
        Camera1[Camera biển số]
        Camera2[Camera giám sát]
    end

    subgraph UserDevices["Thiet bi người dùng"]
        Phone[Android/iOS Flutter App]
        Browser[Trình duyệt Web Admin]
    end

    Flask --> MySQL
    Flask --> WebStatic
    PyQt --> Models
    PyQt --> Camera1
    PyQt --> Camera2
    PyQt --> Flask

    Flask --> HiveMQ
    ESP --> HiveMQ
    ESP --> Flask
    ESP --> Servo
    ESP --> RFID
    ESP --> LCD
    ESP --> IR

    Phone --> Wifi --> Flask
    Browser --> Wifi --> Flask
```

## 14. Sơ đồ lop/mau module muc logic

```mermaid
classDiagram
    class Config {
        DB_HOST
        DB_USER
        DB_NAME
        MODEL_PATH
        CAM_DETECTION
        CAM_MONITOR
        MQTT_BROKER
        GUEST_FEE_POLICY
    }

    class Database {
        get_db_connection()
        init_db()
    }

    class AuthBlueprint {
        register_user()
        login()
        forgot_password()
    }

    class HistoryBlueprint {
        get_members()
        get_customers()
        create_customer()
        update_customer()
        get_all_logs()
        my_vehicles()
        my_logs()
    }

    class SubscriptionBlueprint {
        get_plans()
        create_plan()
        update_plan()
        delete_plan()
        register_customer_subscription()
        request_extend()
    }

    class ParkingBlueprint {
        receive_plate()
        rfid_scan()
        update_parking_slots()
        get_parking_slots()
        force_open_api()
        force_close_api()
        manage_rfid_cards()
    }

    class MQTTHandler {
        init_mqtt()
        open_barrier()
        close_barrier()
        show_led_message()
    }

    class AIThread {
        get_detection_boxes()
        read_best_plate_from_crop()
        choose_final_candidate()
        send_to_server()
    }

    class MonitorThread {
        load_parking_slots()
        send_slot_status()
        run()
    }

    Config --> Database
    AuthBlueprint --> Database
    HistoryBlueprint --> Database
    SubscriptionBlueprint --> Database
    ParkingBlueprint --> Database
    ParkingBlueprint --> MQTTHandler
    AIThread --> ParkingBlueprint
    MonitorThread --> ParkingBlueprint
```
