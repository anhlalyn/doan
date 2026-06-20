import datetime

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from werkzeug.security import generate_password_hash

from database import get_db_connection
from modules.plate_utils import is_valid_plate, normalize_plate

history_bp = Blueprint('history', __name__)


def build_image_url(image_path):
    if not image_path:
        return None
    clean_path = image_path.replace('\\', '/').replace('static/', '', 1).lstrip('/')
    return f"{request.host_url.rstrip('/')}/static/{clean_path}"


def format_duration_minutes(entry_time, exit_time):
    if not entry_time:
        return None
    effective_exit = exit_time or datetime.datetime.now()
    total_minutes = max(int((effective_exit - entry_time).total_seconds() // 60), 0)
    hours, minutes = divmod(total_minutes, 60)
    if hours and minutes:
        return f"{hours}h {minutes}p"
    if hours:
        return f"{hours}h"
    return f"{minutes}p"


def get_parking_log_pk(cursor):
    cursor.execute("SHOW COLUMNS FROM parking_logs LIKE 'log_id'")
    if cursor.fetchone():
        return "log_id"
    return "id"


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


def append_vehicle_status(vehicle):
    expiry = vehicle.get('expiry_date')
    today = datetime.date.today()
    if not expiry or expiry < today:
        status = 'EXPIRED'
    elif (expiry - today).days <= 7:
        status = 'EXPIRING'
    else:
        status = 'ACTIVE'

    vehicle['status'] = status
    vehicle['expiry_date_str'] = expiry.strftime('%d/%m/%Y') if expiry else 'N/A'
    vehicle['subscription_amount'] = float(vehicle.get('subscription_amount') or 0)
    vehicle['last_subscription_at_str'] = (
        vehicle['last_subscription_at'].strftime('%d/%m/%Y %H:%M')
        if vehicle.get('last_subscription_at') else 'N/A'
    )
    return vehicle


@history_bp.route('/get_members', methods=['GET'])
def get_members():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        ensure_registered_user_subscription_schema(cursor)
        conn.commit()
        cursor.execute(
            """
            SELECT
                r.id,
                r.customer_id,
                r.owner_name,
                r.plate_number,
                r.expiry_date,
                r.plan_name,
                r.subscription_amount,
                r.subscription_payment_status,
                r.last_subscription_at,
                c.phone_number AS account_phone
            FROM registered_users r
            LEFT JOIN app_customers c ON r.customer_id = c.id
            ORDER BY r.expiry_date ASC, r.id DESC
            """
        )
        return jsonify([append_vehicle_status(member) for member in cursor.fetchall()])
    finally:
        cursor.close()
        conn.close()


@history_bp.route('/get_customers', methods=['GET'])
def get_customers():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        ensure_registered_user_subscription_schema(cursor)
        conn.commit()
        cursor.execute(
            """
            SELECT
                c.id,
                c.full_name,
                c.phone_number,
                c.is_admin,
                COUNT(r.id) AS vehicle_count,
                MAX(r.expiry_date) AS latest_expiry
            FROM app_customers c
            LEFT JOIN registered_users r ON r.customer_id = c.id
            GROUP BY c.id, c.full_name, c.phone_number, c.is_admin
            ORDER BY c.created_at DESC, c.id DESC
            """
        )
        customers = cursor.fetchall()
        customer_map = {customer['id']: customer for customer in customers}
        for customer in customers:
            latest_expiry = customer.get('latest_expiry')
            customer['latest_expiry_str'] = latest_expiry.strftime('%d/%m/%Y') if latest_expiry else 'Chua co'
            customer['vehicles'] = []

        if customer_map:
            placeholders = ','.join(['%s'] * len(customer_map))
            cursor.execute(
                f"""
                SELECT
                    r.id,
                    r.customer_id,
                    r.owner_name,
                    r.plate_number,
                    r.expiry_date,
                    r.plan_id,
                    r.plan_name,
                    r.subscription_amount,
                    r.subscription_payment_status,
                    r.last_subscription_at
                FROM registered_users r
                WHERE r.customer_id IN ({placeholders})
                ORDER BY r.expiry_date DESC, r.plate_number ASC
                """,
                tuple(customer_map.keys()),
            )
            for vehicle in cursor.fetchall():
                append_vehicle_status(vehicle)
                customer_map[vehicle['customer_id']]['vehicles'].append(vehicle)

        return jsonify(customers)
    finally:
        cursor.close()
        conn.close()


@history_bp.route('/customers', methods=['POST'])
def create_customer():
    data = request.json or {}
    full_name = (data.get('full_name') or '').strip()
    phone_number = (data.get('phone_number') or '').strip()
    password = (data.get('password') or phone_number[-6:] or '123456').strip()
    is_admin = bool(data.get('is_admin', False))

    if not full_name or not phone_number:
        return jsonify({'status': 'error', 'msg': 'Thieu thong tin tai khoan'}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            INSERT INTO app_customers (phone_number, password_hash, full_name, is_admin)
            VALUES (%s, %s, %s, %s)
            """,
            (phone_number, generate_password_hash(password), full_name, is_admin),
        )
        conn.commit()
        return jsonify({
            'status': 'success',
            'msg': 'Da tao tai khoan',
            'customer_id': cursor.lastrowid,
            'default_password': password,
        }), 201
    except Exception as exc:
        conn.rollback()
        return jsonify({'status': 'error', 'msg': str(exc)}), 400
    finally:
        cursor.close()
        conn.close()


@history_bp.route('/customers/<int:customer_id>', methods=['PUT'])
def update_customer(customer_id):
    data = request.json or {}
    full_name = (data.get('full_name') or '').strip()
    phone_number = (data.get('phone_number') or '').strip()
    password = (data.get('password') or '').strip()
    is_admin = bool(data.get('is_admin', False))

    if not full_name or not phone_number:
        return jsonify({'status': 'error', 'msg': 'Thieu thong tin tai khoan'}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        if password:
            cursor.execute(
                """
                UPDATE app_customers
                SET full_name = %s,
                    phone_number = %s,
                    password_hash = %s,
                    is_admin = %s
                WHERE id = %s
                """,
                (full_name, phone_number, generate_password_hash(password), is_admin, customer_id),
            )
        else:
            cursor.execute(
                """
                UPDATE app_customers
                SET full_name = %s,
                    phone_number = %s,
                    is_admin = %s
                WHERE id = %s
                """,
                (full_name, phone_number, is_admin, customer_id),
            )

        if cursor.rowcount == 0:
            conn.rollback()
            return jsonify({'status': 'error', 'msg': 'Tai khoan khong ton tai'}), 404

        conn.commit()
        return jsonify({'status': 'success', 'msg': 'Da cap nhat tai khoan'}), 200
    except Exception as exc:
        conn.rollback()
        return jsonify({'status': 'error', 'msg': str(exc)}), 400
    finally:
        cursor.close()
        conn.close()


@history_bp.route('/customers/<int:customer_id>', methods=['DELETE'])
def delete_customer(customer_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM registered_users WHERE customer_id = %s", (customer_id,))
        cursor.execute("DELETE FROM app_customers WHERE id = %s", (customer_id,))
        if cursor.rowcount == 0:
            conn.rollback()
            return jsonify({'status': 'error', 'msg': 'Tai khoan khong ton tai'}), 404
        conn.commit()
        return jsonify({'status': 'success', 'msg': 'Da xoa tai khoan'}), 200
    except Exception as exc:
        conn.rollback()
        return jsonify({'status': 'error', 'msg': str(exc)}), 400
    finally:
        cursor.close()
        conn.close()


@history_bp.route('/registered-vehicles/<int:vehicle_id>', methods=['PUT'])
def update_registered_vehicle(vehicle_id):
    data = request.json or {}
    owner_name = (data.get('owner_name') or '').strip() or 'Chua cap nhat'
    plate_number = normalize_plate(data.get('plate_number'))
    expiry_date = (data.get('expiry_date') or '').strip()
    plan_id = data.get('plan_id')

    if not plate_number or not is_valid_plate(plate_number):
        return jsonify({'status': 'error', 'msg': 'Bien so khong hop le'}), 400

    try:
        parsed_expiry = datetime.datetime.strptime(expiry_date, '%Y-%m-%d').date()
    except (TypeError, ValueError):
        return jsonify({'status': 'error', 'msg': 'Han goi khong hop le'}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        ensure_registered_user_subscription_schema(cursor)
        plan = None
        if plan_id:
            cursor.execute(
                "SELECT id, plan_name, price FROM subscription_plans WHERE id = %s",
                (plan_id,),
            )
            plan = cursor.fetchone()
            if not plan:
                return jsonify({'status': 'error', 'msg': 'Goi khong ton tai'}), 404

        cursor.execute(
            """
            UPDATE registered_users
            SET plate_number = %s,
                owner_name = %s,
                expiry_date = %s,
                plan_id = %s,
                plan_name = %s,
                subscription_amount = %s,
                last_subscription_at = %s
            WHERE id = %s
            """,
            (
                plate_number,
                owner_name,
                parsed_expiry,
                plan['id'] if plan else None,
                plan['plan_name'] if plan else None,
                plan['price'] if plan else 0,
                datetime.datetime.now(),
                vehicle_id,
            ),
        )
        if cursor.rowcount == 0:
            conn.rollback()
            return jsonify({'status': 'error', 'msg': 'Xe khong ton tai'}), 404
        conn.commit()
        return jsonify({'status': 'success', 'msg': 'Da cap nhat xe'}), 200
    except Exception as exc:
        conn.rollback()
        return jsonify({'status': 'error', 'msg': str(exc)}), 400
    finally:
        cursor.close()
        conn.close()


@history_bp.route('/registered-vehicles/<int:vehicle_id>', methods=['DELETE'])
def delete_registered_vehicle(vehicle_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM registered_users WHERE id = %s", (vehicle_id,))
        if cursor.rowcount == 0:
            conn.rollback()
            return jsonify({'status': 'error', 'msg': 'Xe khong ton tai'}), 404
        conn.commit()
        return jsonify({'status': 'success', 'msg': 'Da xoa xe'}), 200
    except Exception as exc:
        conn.rollback()
        return jsonify({'status': 'error', 'msg': str(exc)}), 400
    finally:
        cursor.close()
        conn.close()


@history_bp.route('/get_all_logs', methods=['GET'])
def get_all_logs():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM parking_logs ORDER BY entry_time DESC LIMIT 50")
        logs = cursor.fetchall()

        for log in logs:
            entry_time_raw = log.get('entry_time')
            exit_time_raw = log.get('exit_time')
            log['duration_text'] = format_duration_minutes(entry_time_raw, exit_time_raw)
            log['entry_time'] = entry_time_raw.strftime('%H:%M:%S %d/%m/%Y') if entry_time_raw else None
            log['exit_time'] = exit_time_raw.strftime('%H:%M:%S %d/%m/%Y') if exit_time_raw else None
            log['image_url'] = build_image_url(log.get('image_path'))
            log['parking_fee'] = float(log.get('parking_fee') or 0)
            log['paid_amount'] = float(log.get('paid_amount') or 0)
        return jsonify(logs)
    finally:
        cursor.close()
        conn.close()


@history_bp.route('/my-vehicles/<int:customer_id>', methods=['GET'])
@jwt_required()
def get_my_vehicles(customer_id):
    conn = None
    cursor = None
    try:
        user_id = get_jwt_identity()
        if user_id != "admin" and str(user_id) != str(customer_id):
            return jsonify({'status': 'error', 'message': 'Khong co quyen xem danh sach xe nay'}), 403

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        ensure_registered_user_subscription_schema(cursor)
        conn.commit()
        cursor.execute(
            """
            SELECT
                plate_number,
                owner_name,
                expiry_date,
                plan_name,
                subscription_amount,
                subscription_payment_status,
                last_subscription_at
            FROM registered_users
            WHERE customer_id = %s
            ORDER BY expiry_date ASC, plate_number ASC
            """,
            (customer_id,),
        )
        vehicles = []
        for row in cursor.fetchall():
            append_vehicle_status(row)
            vehicles.append({
                'plate_number': row['plate_number'],
                'owner_name': row['owner_name'] or 'Chua cap nhat',
                'expiry_date': str(row['expiry_date']) if row['expiry_date'] else 'N/A',
                'expiry_date_str': row['expiry_date_str'],
                'status': row['status'],
                'plan_name': row.get('plan_name'),
                'subscription_amount': row.get('subscription_amount'),
                'subscription_payment_status': row.get('subscription_payment_status'),
                'last_subscription_at_str': row.get('last_subscription_at_str'),
            })
        return jsonify({'status': 'success', 'data': vehicles}), 200
    except Exception as exc:
        return jsonify({'status': 'error', 'message': str(exc)}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@history_bp.route('/register-vehicle', methods=['POST'])
@jwt_required()
def register_vehicle():
    conn = None
    cursor = None
    try:
        user_id = get_jwt_identity()
        data = request.json or {}
        plate_number = normalize_plate(data.get('plate_number'))
        owner_name = (data.get('owner_name') or '').strip()

        if not plate_number:
            return jsonify({'msg': 'Thieu bien so'}), 400
        if not is_valid_plate(plate_number):
            return jsonify({'msg': 'Bien so khong hop le'}), 400

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        if not owner_name:
            cursor.execute('SELECT full_name FROM app_customers WHERE id = %s', (user_id,))
            user = cursor.fetchone() or {}
            owner_name = user.get('full_name') or 'Chua cap nhat'

        expiry = datetime.date.today() + datetime.timedelta(days=30)
        cursor.execute(
            """
            INSERT INTO registered_users (plate_number, customer_id, expiry_date, owner_name)
            VALUES (%s, %s, %s, %s)
            """,
            (plate_number, user_id, expiry, owner_name),
        )
        conn.commit()
        return jsonify({'msg': 'Dang ky thanh cong', 'expiry_date': str(expiry)}), 201
    except Exception as exc:
        if conn:
            conn.rollback()
        return jsonify({'msg': f'Loi: {str(exc)}'}), 400
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@history_bp.route('/delete-vehicle/<string:plate_number>', methods=['DELETE'])
@jwt_required()
def delete_vehicle(plate_number):
    user_id = get_jwt_identity()
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            'DELETE FROM registered_users WHERE plate_number = %s AND customer_id = %s',
            (normalize_plate(plate_number), user_id),
        )
        conn.commit()
        return jsonify({'status': 'success', 'msg': 'Da xoa xe'}), 200
    finally:
        cursor.close()
        conn.close()


@history_bp.route('/renew-vehicle', methods=['POST'])
@jwt_required()
def renew_vehicle():
    user_id = get_jwt_identity()
    data = request.json or {}
    plate_number = normalize_plate(data.get('plate_number'))
    months = data.get('months', 1)

    if not plate_number or not isinstance(months, int) or months <= 0:
        return jsonify({'msg': 'Du lieu khong hop le'}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT expiry_date
            FROM registered_users
            WHERE plate_number = %s AND customer_id = %s
            """,
            (plate_number, user_id),
        )
        vehicle = cursor.fetchone()
        if not vehicle:
            return jsonify({'msg': 'Xe khong ton tai'}), 404

        today = datetime.date.today()
        current_expiry = vehicle.get('expiry_date')
        start_date = current_expiry if current_expiry and current_expiry > today else today
        new_expiry = start_date + datetime.timedelta(days=30 * months)

        cursor.execute(
            """
            UPDATE registered_users
            SET expiry_date = %s,
                plan_name = %s,
                subscription_amount = COALESCE(subscription_amount, 0),
                subscription_payment_status = %s,
                last_subscription_at = %s
            WHERE plate_number = %s AND customer_id = %s
            """,
            (
                new_expiry,
                f'Goi gia han {months} thang',
                'PAID',
                datetime.datetime.now(),
                plate_number,
                user_id,
            ),
        )
        conn.commit()

        return jsonify({
            'status': 'success',
            'msg': 'Gia han thanh cong',
            'new_expiry_date': str(new_expiry),
            'months': months,
        }), 200
    except Exception as exc:
        conn.rollback()
        return jsonify({'msg': f'Loi: {str(exc)}'}), 500
    finally:
        cursor.close()
        conn.close()


@history_bp.route('/my-logs', methods=['GET'])
@jwt_required()
def get_my_logs():
    conn = None
    cursor = None
    try:
        user_id = get_jwt_identity()
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        log_pk = get_parking_log_pk(cursor)
        cursor.execute(
            f"""
            SELECT
                l.{log_pk} AS id,
                l.plate_number,
                l.entry_time,
                l.exit_time,
                l.vehicle_type,
                l.image_path
            FROM parking_logs l
            INNER JOIN registered_users r
                ON REPLACE(REPLACE(REPLACE(UPPER(l.plate_number), '-', ''), '.', ''), ' ', '') =
                   REPLACE(REPLACE(REPLACE(UPPER(r.plate_number), '-', ''), '.', ''), ' ', '')
            WHERE r.customer_id = %s
            ORDER BY l.entry_time DESC
            LIMIT 100
            """,
            (user_id,),
        )
        logs = cursor.fetchall()

        result = []
        for log in logs:
            is_inside = not log.get('exit_time')
            result.append({
                'id': log['id'],
                'plate_number': log['plate_number'],
                'entry_time': log['entry_time'].strftime('%H:%M %d/%m/%Y') if log.get('entry_time') else None,
                'exit_time': log['exit_time'].strftime('%H:%M %d/%m/%Y') if log.get('exit_time') else None,
                'status': 'Dang o trong bai' if is_inside else 'Da ra',
                'is_inside': is_inside,
                'vehicle_type': log.get('vehicle_type'),
                'image_url': build_image_url(log.get('image_path')),
            })

        return jsonify({
            'status': 'success',
            'count': len(result),
            'data': result,
            'server_time': datetime.datetime.now().isoformat(),
        }), 200
    except Exception as exc:
        return jsonify({'status': 'error', 'message': str(exc)}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
