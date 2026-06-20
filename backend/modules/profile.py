from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from werkzeug.security import check_password_hash, generate_password_hash

from database import get_db_connection

profile_bp = Blueprint('profile', __name__)


@profile_bp.route('/me', methods=['GET'])
@jwt_required()
def get_profile():
    user_id = get_jwt_identity()

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT
                c.id,
                c.full_name,
                c.phone_number,
                MAX(r.expiry_date) AS subscription_expiry,
                COUNT(r.id) AS vehicle_count,
                (
                    SELECT rr.plan_name
                    FROM registered_users rr
                    WHERE rr.customer_id = c.id
                      AND rr.plan_name IS NOT NULL
                      AND rr.plan_name != ''
                    ORDER BY rr.expiry_date DESC, rr.last_subscription_at DESC, rr.id DESC
                    LIMIT 1
                ) AS registered_package
            FROM app_customers c
            LEFT JOIN registered_users r ON r.customer_id = c.id
            WHERE c.id = %s
            GROUP BY c.id, c.full_name, c.phone_number
            """,
            (user_id,),
        )
        profile = cursor.fetchone()

        if not profile:
            return jsonify({"msg": "Không tìm thấy tài khoản"}), 404

        return jsonify({
            "customer_id": profile["id"],
            "full_name": profile["full_name"] or "",
            "phone_number": profile["phone_number"] or "",
            "registered_package": (
                profile.get("registered_package") or "Chưa đăng ký gói"
            ),
            "subscription_expiry": (
                str(profile["subscription_expiry"])
                if profile["subscription_expiry"]
                else None
            ),
            "vehicle_count": int(profile["vehicle_count"] or 0),
        }), 200
    finally:
        cursor.close()
        conn.close()


@profile_bp.route('/change-password', methods=['POST'])
@jwt_required()
def change_password():
    user_id = get_jwt_identity()
    data = request.json or {}
    current_password = (data.get('current_password') or '').strip()
    new_password = (data.get('new_password') or '').strip()

    if not current_password or not new_password:
        return jsonify({"msg": "Vui lòng nhập đầy đủ thông tin"}), 400

    if len(new_password) < 6:
        return jsonify({"msg": "Mật khẩu mới phải có ít nhất 6 ký tự"}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT password_hash FROM app_customers WHERE id = %s",
            (user_id,),
        )
        user = cursor.fetchone()

        if not user:
            return jsonify({"msg": "Không tìm thấy tài khoản"}), 404

        stored_password = user["password_hash"] or ""
        is_valid = (stored_password == current_password) or (
            check_password_hash(stored_password, current_password)
            if '$' in stored_password else False
        )

        if not is_valid:
            return jsonify({"msg": "Mật khẩu hiện tại không đúng"}), 400

        cursor.execute(
            "UPDATE app_customers SET password_hash = %s WHERE id = %s",
            (generate_password_hash(new_password), user_id),
        )
        conn.commit()
        return jsonify({"msg": "Đổi mật khẩu thành công"}), 200
    finally:
        cursor.close()
        conn.close()
