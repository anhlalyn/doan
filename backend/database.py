import mysql.connector
from config import Config


def get_db_connection():
    return mysql.connector.connect(
        host=Config.DB_HOST,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        database=Config.DB_NAME,
    )


def init_db():
    conn = mysql.connector.connect(
        host=Config.DB_HOST,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
    )
    cursor = conn.cursor()
    cursor.execute(f"CREATE DATABASE IF NOT EXISTS {Config.DB_NAME}")
    conn.commit()
    cursor.close()
    conn.close()

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        '''
        CREATE TABLE IF NOT EXISTS app_customers (
            id INT AUTO_INCREMENT PRIMARY KEY,
            phone_number VARCHAR(20) UNIQUE,
            password_hash VARCHAR(255),
            full_name VARCHAR(100),
            is_admin BOOLEAN DEFAULT FALSE,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        '''
    )

    cursor.execute(
        '''
        CREATE TABLE IF NOT EXISTS registered_users (
            id INT AUTO_INCREMENT PRIMARY KEY,
            plate_number VARCHAR(20) UNIQUE,
            customer_id INT NULL,
            owner_name VARCHAR(100),
            expiry_date DATE,
            plan_id INT NULL,
            plan_name VARCHAR(100) NULL,
            subscription_amount DECIMAL(12, 2) DEFAULT 0,
            subscription_payment_status VARCHAR(20) DEFAULT 'PAID',
            last_subscription_at DATETIME NULL
        )
        '''
    )

    cursor.execute(
        '''
        CREATE TABLE IF NOT EXISTS parking_logs (
            id INT AUTO_INCREMENT PRIMARY KEY,
            plate_number VARCHAR(20),
            rfid_tag VARCHAR(50),
            image_path VARCHAR(255),
            vehicle_type ENUM('MEMBER', 'GUEST'),
            entry_time DATETIME,
            exit_time DATETIME NULL,
            parking_fee DECIMAL(12, 2) DEFAULT 0,
            paid_amount DECIMAL(12, 2) DEFAULT 0,
            payment_status VARCHAR(20) DEFAULT 'UNPAID'
        )
        '''
    )

    cursor.execute(
        '''
        CREATE TABLE IF NOT EXISTS subscription_plans (
            id INT AUTO_INCREMENT PRIMARY KEY,
            plan_name VARCHAR(100) UNIQUE,
            months INT NOT NULL,
            price DECIMAL(12, 2) DEFAULT 0,
            description VARCHAR(255) NULL,
            is_active BOOLEAN DEFAULT TRUE,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        '''
    )

    cursor.execute(
        '''
        CREATE TABLE IF NOT EXISTS allowed_rfid_cards (
            id INT AUTO_INCREMENT PRIMARY KEY,
            rfid_tag VARCHAR(50) UNIQUE,
            owner_name VARCHAR(100),
            is_active BOOLEAN DEFAULT TRUE,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        '''
    )

    cursor.execute(
        '''
        CREATE TABLE IF NOT EXISTS parking_slot_status (
            slot_id INT PRIMARY KEY,
            is_occupied BOOLEAN DEFAULT FALSE,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        '''
    )

    cursor.execute(
        '''
        CREATE TABLE IF NOT EXISTS system_settings (
            setting_key VARCHAR(100) PRIMARY KEY,
            setting_value VARCHAR(255) NOT NULL,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
        )
        '''
    )

    try:
        cursor.execute("ALTER TABLE registered_users ADD COLUMN customer_id INT NULL")
    except mysql.connector.Error:
        pass

    try:
        cursor.execute("ALTER TABLE registered_users ADD COLUMN plan_id INT NULL")
    except mysql.connector.Error:
        pass

    try:
        cursor.execute("ALTER TABLE registered_users ADD COLUMN plan_name VARCHAR(100) NULL")
    except mysql.connector.Error:
        pass

    try:
        cursor.execute("ALTER TABLE registered_users ADD COLUMN subscription_amount DECIMAL(12, 2) DEFAULT 0")
    except mysql.connector.Error:
        pass

    try:
        cursor.execute("ALTER TABLE registered_users ADD COLUMN subscription_payment_status VARCHAR(20) DEFAULT 'PAID'")
    except mysql.connector.Error:
        pass

    try:
        cursor.execute("ALTER TABLE registered_users ADD COLUMN last_subscription_at DATETIME NULL")
    except mysql.connector.Error:
        pass

    try:
        cursor.execute("ALTER TABLE parking_logs ADD COLUMN exit_time DATETIME NULL")
    except mysql.connector.Error:
        pass

    try:
        cursor.execute("ALTER TABLE parking_logs ADD COLUMN parking_fee DECIMAL(12, 2) DEFAULT 0")
    except mysql.connector.Error:
        pass

    try:
        cursor.execute("ALTER TABLE parking_logs ADD COLUMN paid_amount DECIMAL(12, 2) DEFAULT 0")
    except mysql.connector.Error:
        pass

    try:
        cursor.execute("ALTER TABLE parking_logs ADD COLUMN payment_status VARCHAR(20) DEFAULT 'UNPAID'")
    except mysql.connector.Error:
        pass

    try:
        cursor.execute("ALTER TABLE app_customers ADD COLUMN full_name VARCHAR(100)")
    except mysql.connector.Error:
        pass

    try:
        cursor.execute("ALTER TABLE app_customers ADD COLUMN created_at DATETIME DEFAULT CURRENT_TIMESTAMP")
    except mysql.connector.Error:
        pass

    try:
        cursor.execute("ALTER TABLE app_customers ADD COLUMN is_admin BOOLEAN DEFAULT FALSE")
    except mysql.connector.Error:
        pass

    try:
        cursor.execute("ALTER TABLE subscription_plans ADD COLUMN months INT NOT NULL DEFAULT 1")
    except mysql.connector.Error:
        pass

    try:
        cursor.execute("ALTER TABLE subscription_plans ADD COLUMN description VARCHAR(255) NULL")
    except mysql.connector.Error:
        pass

    try:
        cursor.execute("ALTER TABLE subscription_plans ADD COLUMN is_active BOOLEAN DEFAULT TRUE")
    except mysql.connector.Error:
        pass

    try:
        cursor.execute("ALTER TABLE subscription_plans ADD COLUMN created_at DATETIME DEFAULT CURRENT_TIMESTAMP")
    except mysql.connector.Error:
        pass

    try:
        cursor.execute("SHOW COLUMNS FROM subscription_plans LIKE 'duration_days'")
        if cursor.fetchone():
            cursor.execute(
                """
                UPDATE subscription_plans
                SET months = GREATEST(1, CEIL(COALESCE(duration_days, 30) / 30))
                WHERE duration_days IS NOT NULL
                """
            )
    except mysql.connector.Error:
        pass

    default_settings = {
        'guest_fee_grace_minutes': str(Config.GUEST_FEE_GRACE_MINUTES),
        'guest_fee_first_hour': str(Config.GUEST_FEE_FIRST_HOUR),
        'guest_fee_next_hour': str(Config.GUEST_FEE_NEXT_HOUR),
        'camera_detection': str(Config.CAM_DETECTION),
        'camera_monitor': str(Config.CAM_MONITOR),
    }
    for setting_key, setting_value in default_settings.items():
        cursor.execute(
            """
            INSERT INTO system_settings (setting_key, setting_value)
            VALUES (%s, %s)
            ON DUPLICATE KEY UPDATE setting_value = setting_value
            """,
            (setting_key, setting_value),
        )

    # default_plans = [
    #     ('Goi 1 thang', 1, 100000, 'Goi gui xe thanh vien 1 thang'),
    #     ('Goi 3 thang', 3, 270000, 'Goi gui xe thanh vien 3 thang'),
    #     ('Goi 6 thang', 6, 500000, 'Goi gui xe thanh vien 6 thang'),
    # ]
    # for plan_name, months, price, description in default_plans:
    #     cursor.execute(
    #         """
    #         INSERT INTO subscription_plans (plan_name, months, price, description)
    #         VALUES (%s, %s, %s, %s)
    #         ON DUPLICATE KEY UPDATE plan_name = plan_name
    #         """,
    #         (plan_name, months, price, description),
    #     )

    for slot_id in range(1, 3):
        cursor.execute(
            """
            INSERT INTO parking_slot_status (slot_id, is_occupied)
            VALUES (%s, FALSE)
            ON DUPLICATE KEY UPDATE slot_id = slot_id
            """,
            (slot_id,),
        )

    conn.commit()
    cursor.close()
    conn.close()
    print("Database & Tables initialized successfully!")
