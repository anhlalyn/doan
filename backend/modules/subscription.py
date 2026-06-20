import datetime

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from werkzeug.security import generate_password_hash

from database import get_db_connection
from modules.plate_utils import is_valid_plate, normalize_plate

sub_bp = Blueprint('sub', __name__)


def ensure_subscription_plan_schema(cursor):
    required_columns = {
        'months': "ALTER TABLE subscription_plans ADD COLUMN months INT NOT NULL DEFAULT 1",
        'description': "ALTER TABLE subscription_plans ADD COLUMN description VARCHAR(255) NULL",
        'is_active': "ALTER TABLE subscription_plans ADD COLUMN is_active BOOLEAN DEFAULT TRUE",
        'created_at': "ALTER TABLE subscription_plans ADD COLUMN created_at DATETIME DEFAULT CURRENT_TIMESTAMP",
    }

    for column_name, sql in required_columns.items():
        cursor.execute(f"SHOW COLUMNS FROM subscription_plans LIKE '{column_name}'")
        if not cursor.fetchone():
            cursor.execute(sql)


def ensure_registered_user_subscription_schema(cursor):
    required_columns = {
        'plan_id': "ALTER TABLE registered_users ADD COLUMN plan_id INT NULL",
        'plan_name': "ALTER TABLE registered_users ADD COLUMN plan_name VARCHAR(100) NULL",
        'subscription_amount': "ALTER TABLE registered_users ADD COLUMN subscription_amount DECIMAL(12, 2) DEFAULT 0",
        'subscription_payment_status': "ALTER TABLE registered_users ADD COLUMN subscription_payment_status VARCHAR(20) DEFAULT 'PAID'",
        'last_subscription_at': "ALTER TABLE registered_users ADD COLUMN last_subscription_at DATETIME NULL",
    }

    for column_name, sql in required_columns.items():
        cursor.execute(f"SHOW COLUMNS FROM registered_users LIKE '{column_name}'")
        if not cursor.fetchone():
            cursor.execute(sql)


@sub_bp.route('/plans', methods=['GET'])
def get_plans():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        ensure_subscription_plan_schema(cursor)
        ensure_registered_user_subscription_schema(cursor)
        conn.commit()
        cursor.execute(
            """
            SELECT id, plan_name, months, price, description, is_active, created_at
            FROM subscription_plans
            ORDER BY months ASC, id DESC
            """
        )
        plans = cursor.fetchall()
        return jsonify({'status': 'success', 'data': plans}), 200
    finally:
        cursor.close()
        conn.close()


@sub_bp.route('/plans', methods=['POST'])
def create_plan():
    data = request.json or {}
    plan_name = (data.get('plan_name') or '').strip()
    months = data.get('months')
    price = data.get('price', 0)
    description = (data.get('description') or '').strip() or None
    is_active = bool(data.get('is_active', True))

    if not plan_name or not isinstance(months, int) or months <= 0:
        return jsonify({'status': 'error', 'msg': 'Thông tin gói không hợp lệ'}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        ensure_subscription_plan_schema(cursor)
        ensure_registered_user_subscription_schema(cursor)
        conn.commit()
        cursor.execute(
            """
            INSERT INTO subscription_plans (plan_name, months, price, description, is_active)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (plan_name, months, price, description, is_active),
        )
        conn.commit()
        return jsonify({
            'status': 'success',
            'msg': 'Đã tạo gói đăng ký',
            'plan_id': cursor.lastrowid,
        }), 201
    except Exception as exc:
        conn.rollback()
        return jsonify({'status': 'error', 'msg': str(exc)}), 400
    finally:
        cursor.close()
        conn.close()


@sub_bp.route('/plans/<int:plan_id>', methods=['PUT'])
def update_plan(plan_id):
    data = request.json or {}
    plan_name = (data.get('plan_name') or '').strip()
    months = data.get('months')
    price = data.get('price', 0)
    description = (data.get('description') or '').strip() or None
    is_active = bool(data.get('is_active', True))

    if not plan_name or not isinstance(months, int) or months <= 0:
        return jsonify({'status': 'error', 'msg': 'Thong tin goi khong hop le'}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        ensure_subscription_plan_schema(cursor)
        conn.commit()
        cursor.execute("SELECT id FROM subscription_plans WHERE id = %s", (plan_id,))
        if not cursor.fetchone():
            return jsonify({'status': 'error', 'msg': 'Goi khong ton tai'}), 404

        cursor.execute(
            """
            UPDATE subscription_plans
            SET plan_name = %s,
                months = %s,
                price = %s,
                description = %s,
                is_active = %s
            WHERE id = %s
            """,
            (plan_name, months, price, description, is_active, plan_id),
        )
        conn.commit()
        return jsonify({'status': 'success', 'msg': 'Da cap nhat goi'}), 200
    except Exception as exc:
        conn.rollback()
        return jsonify({'status': 'error', 'msg': str(exc)}), 400
    finally:
        cursor.close()
        conn.close()


@sub_bp.route('/plans/<int:plan_id>', methods=['DELETE'])
def delete_plan(plan_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        ensure_subscription_plan_schema(cursor)
        ensure_registered_user_subscription_schema(cursor)
        conn.commit()
        cursor.execute("SELECT id FROM subscription_plans WHERE id = %s", (plan_id,))
        if not cursor.fetchone():
            return jsonify({'status': 'error', 'msg': 'Goi khong ton tai'}), 404

        cursor.execute("SELECT COUNT(*) AS total FROM registered_users WHERE plan_id = %s", (plan_id,))
        used_count = (cursor.fetchone() or {}).get('total', 0)

        if used_count:
            cursor.execute(
                "UPDATE subscription_plans SET is_active = FALSE WHERE id = %s",
                (plan_id,),
            )
        else:
            cursor.execute("DELETE FROM subscription_plans WHERE id = %s", (plan_id,))

        conn.commit()
        return jsonify({
            'status': 'success',
            'msg': 'Da khoa goi dang duoc su dung' if used_count else 'Da xoa goi',
            'soft_deleted': bool(used_count),
        }), 200
    except Exception as exc:
        conn.rollback()
        return jsonify({'status': 'error', 'msg': str(exc)}), 400
    finally:
        cursor.close()
        conn.close()


@sub_bp.route('/register-customer', methods=['POST'])
def register_customer_subscription():
    data = request.json or {}
    full_name = (data.get('full_name') or '').strip()
    phone_number = (data.get('phone_number') or '').strip()
    plate_number = normalize_plate(data.get('plate_number'))
    owner_name = (data.get('owner_name') or full_name or '').strip()
    password = (data.get('password') or phone_number[-6:] or '123456').strip()
    plan_id = data.get('plan_id')

    if not full_name or not phone_number or not plate_number or not plan_id:
        return jsonify({'status': 'error', 'msg': 'Thiếu thông tin đăng ký'}), 400
    if not is_valid_plate(plate_number):
        return jsonify({'status': 'error', 'msg': 'Bien so khong hop le'}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        ensure_subscription_plan_schema(cursor)
        ensure_registered_user_subscription_schema(cursor)
        conn.commit()
        cursor.execute(
            """
            SELECT id, plan_name, months, price
            FROM subscription_plans
            WHERE id = %s AND is_active = TRUE
            """,
            (plan_id,),
        )
        plan = cursor.fetchone()
        if not plan:
            return jsonify({'status': 'error', 'msg': 'Gói đăng ký không tồn tại'}), 404

        cursor.execute(
            "SELECT id, full_name FROM app_customers WHERE phone_number = %s",
            (phone_number,),
        )
        customer = cursor.fetchone()

        if customer:
            customer_id = customer['id']
            if full_name and full_name != (customer.get('full_name') or ''):
                cursor.execute(
                    "UPDATE app_customers SET full_name = %s WHERE id = %s",
                    (full_name, customer_id),
                )
        else:
            cursor.execute(
                """
                INSERT INTO app_customers (phone_number, password_hash, full_name)
                VALUES (%s, %s, %s)
                """,
                (phone_number, generate_password_hash(password), full_name),
            )
            customer_id = cursor.lastrowid

        today = datetime.date.today()
        cursor.execute(
            """
            SELECT id, expiry_date
            FROM registered_users
            WHERE plate_number = %s
            """,
            (plate_number,),
        )
        registered_vehicle = cursor.fetchone()

        current_expiry = registered_vehicle.get('expiry_date') if registered_vehicle else None
        start_date = current_expiry if current_expiry and current_expiry > today else today
        new_expiry = start_date + datetime.timedelta(days=30 * int(plan['months']))

        if registered_vehicle:
            cursor.execute(
                """
                UPDATE registered_users
                SET customer_id = %s,
                    owner_name = %s,
                    expiry_date = %s,
                    plan_id = %s,
                    plan_name = %s,
                    subscription_amount = %s,
                    subscription_payment_status = %s,
                    last_subscription_at = %s
                WHERE id = %s
                """,
                (
                    customer_id,
                    owner_name or full_name,
                    new_expiry,
                    plan['id'],
                    plan['plan_name'],
                    plan['price'] or 0,
                    'PAID',
                    datetime.datetime.now(),
                    registered_vehicle['id'],
                ),
            )
        else:
            cursor.execute(
                """
                INSERT INTO registered_users (
                    plate_number,
                    customer_id,
                    owner_name,
                    expiry_date,
                    plan_id,
                    plan_name,
                    subscription_amount,
                    subscription_payment_status,
                    last_subscription_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    plate_number,
                    customer_id,
                    owner_name or full_name,
                    new_expiry,
                    plan['id'],
                    plan['plan_name'],
                    plan['price'] or 0,
                    'PAID',
                    datetime.datetime.now(),
                ),
            )

        conn.commit()
        return jsonify({
            'status': 'success',
            'msg': 'Đã đăng ký gói cho khách hàng',
            'customer_id': customer_id,
            'plate_number': plate_number,
            'plan_name': plan['plan_name'],
            'months': int(plan['months']),
            'price': float(plan['price'] or 0),
            'expiry_date': str(new_expiry),
            'default_password': None if customer else password,
        }), 200
    except Exception as exc:
        conn.rollback()
        return jsonify({'status': 'error', 'msg': str(exc)}), 500
    finally:
        cursor.close()
        conn.close()


@sub_bp.route('/request-extend', methods=['POST'])
@jwt_required()
def request_extend():
    user_id = get_jwt_identity()
    data = request.json or {}
    months = data.get('months')

    if not isinstance(months, int) or months <= 0:
        return jsonify({'msg': 'Số tháng không hợp lệ'}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        ensure_registered_user_subscription_schema(cursor)
        conn.commit()
        cursor.execute(
            "SELECT MAX(expiry_date) AS expiry_date FROM registered_users WHERE customer_id = %s",
            (user_id,),
        )
        result = cursor.fetchone() or {}
        now = datetime.date.today()
        current_expiry = result.get('expiry_date')
        start_date = current_expiry if current_expiry and current_expiry > now else now
        new_expiry = start_date + datetime.timedelta(days=months * 30)

        cursor.execute(
            """
            UPDATE registered_users
            SET expiry_date = %s,
                plan_name = %s,
                subscription_amount = COALESCE(subscription_amount, 0),
                subscription_payment_status = %s,
                last_subscription_at = %s
            WHERE customer_id = %s
            """,
            (
                new_expiry,
                f'Goi gia han {months} thang',
                'PAID',
                datetime.datetime.now(),
                user_id,
            ),
        )
        conn.commit()
        return jsonify({'msg': 'Gia hạn thành công', 'new_expiry': str(new_expiry)}), 200
    finally:
        cursor.close()
        conn.close()
