from flask import Blueprint, jsonify, request
from flask_jwt_extended import create_access_token
from werkzeug.security import check_password_hash, generate_password_hash

from config import Config
from database import get_db_connection

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/register', methods=['POST'])
def register_user():
    data = request.json or {}
    phone = (data.get('phone') or '').strip()
    password = (data.get('password') or '').strip()
    full_name = (data.get('full_name') or data.get('name') or '').strip()

    if not phone or not password or not full_name:
        return jsonify({"msg": "Vui long nhap day du thong tin"}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT id FROM app_customers WHERE phone_number = %s",
            (phone,),
        )
        if cursor.fetchone():
            return jsonify({"msg": "So dien thoai da duoc dang ky"}), 400

        cursor.execute(
            """
            INSERT INTO app_customers (phone_number, password_hash, full_name, is_admin)
            VALUES (%s, %s, %s, %s)
            """,
            (phone, generate_password_hash(password), full_name, False),
        )
        conn.commit()
        return jsonify({"status": "success", "msg": "Dang ky thanh cong"}), 201
    except Exception as exc:
        return jsonify({"status": "error", "msg": f"Loi he thong: {str(exc)}"}), 500
    finally:
        cursor.close()
        conn.close()


@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.json or {}
    phone = (data.get('phone') or '').strip()
    password = (data.get('password') or '').strip()
    admin_phone = (Config.ADMIN_PHONE or '').strip()
    admin_password = (Config.ADMIN_PASSWORD or '').strip()

    if phone == admin_phone and password == admin_password:
        access_token = create_access_token(identity="admin")
        return jsonify(
            access_token=access_token,
            customer_id=0,
            phone_number=phone,
            full_name='Administrator',
            is_admin=True,
        ), 200

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT * FROM app_customers WHERE phone_number = %s",
            (phone,),
        )
        user = cursor.fetchone()
        if not user:
            return jsonify({"msg": "Sai tai khoan hoac mat khau"}), 401

        stored_password = user.get('password_hash') or ''
        is_legacy_plaintext = stored_password == password
        is_valid = is_legacy_plaintext or (
            check_password_hash(stored_password, password)
            if '$' in stored_password else False
        )

        if not is_valid:
            return jsonify({"msg": "Sai tai khoan hoac mat khau"}), 401

        if is_legacy_plaintext:
            cursor.execute(
                "UPDATE app_customers SET password_hash = %s WHERE id = %s",
                (generate_password_hash(password), user['id']),
            )
            conn.commit()

        access_token = create_access_token(identity=str(user['id']))
        return jsonify(
            access_token=access_token,
            customer_id=user['id'],
            phone_number=user['phone_number'],
            full_name=user.get('full_name', 'User'),
            is_admin=bool(user.get('is_admin', False)),
        ), 200
    finally:
        cursor.close()
        conn.close()


@auth_bp.route('/forgot-password', methods=['POST'])
def forgot_password():
    return jsonify({
        "status": "info",
        "msg": "He thong da gui ma dat lai ve so dien thoai dang ky",
    })
