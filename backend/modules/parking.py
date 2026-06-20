import datetime
import math
import traceback

from flask import Blueprint, jsonify, request

from config import Config
from database import get_db_connection
from modules.helpers import (
    clear_pending_rfid_enrollment,
    clear_pending_rfid_session,
    get_pending_rfid_enrollment,
    get_pending_rfid_session,
    save_base64_image,
    set_pending_rfid_enrollment,
    set_pending_guest,
    set_pending_rfid_session,
)
from modules.mqtt_handler import close_barrier, open_barrier, show_led_message
from modules.plate_utils import is_valid_plate, normalize_plate

parking_bp = Blueprint('parking', __name__)
MAX_PARKING_SLOTS = 2


def get_guest_fee_policy(cursor):
    defaults = {
        "grace_minutes": int(Config.GUEST_FEE_GRACE_MINUTES),
        "first_hour_fee": int(Config.GUEST_FEE_FIRST_HOUR),
        "next_hour_fee": int(Config.GUEST_FEE_NEXT_HOUR),
    }
    key_mapping = {
        "guest_fee_grace_minutes": "grace_minutes",
        "guest_fee_first_hour": "first_hour_fee",
        "guest_fee_next_hour": "next_hour_fee",
    }

    try:
        cursor.execute(
            """
            SELECT setting_key, setting_value
            FROM system_settings
            WHERE setting_key IN (%s, %s, %s)
            """,
            (
                "guest_fee_grace_minutes",
                "guest_fee_first_hour",
                "guest_fee_next_hour",
            ),
        )
        for row in cursor.fetchall():
            mapped_key = key_mapping.get(row["setting_key"])
            if not mapped_key:
                continue
            try:
                defaults[mapped_key] = int(float(row["setting_value"]))
            except (TypeError, ValueError):
                continue
    except Exception:
        pass

    return defaults


def parse_camera_source(value):
    source = str(value or "").strip()
    if source.isdigit():
        return int(source)
    return source


def get_camera_settings_payload(cursor):
    defaults = {
        "camera_detection": str(Config.CAM_DETECTION),
        "camera_monitor": str(Config.CAM_MONITOR),
    }
    try:
        cursor.execute(
            """
            SELECT setting_key, setting_value
            FROM system_settings
            WHERE setting_key IN (%s, %s)
            """,
            ("camera_detection", "camera_monitor"),
        )
        for row in cursor.fetchall():
            if row["setting_key"] in defaults:
                defaults[row["setting_key"]] = row["setting_value"]
    except Exception:
        pass
    return defaults


def calculate_guest_fee(entry_time, exit_time, fee_policy):
    if not entry_time or not exit_time or exit_time <= entry_time:
        return 0, 0

    total_minutes = math.ceil((exit_time - entry_time).total_seconds() / 60)
    if total_minutes <= fee_policy["grace_minutes"]:
        return 0, max(total_minutes, 0)

    extra_minutes = max(total_minutes - 60, 0)
    extra_hours = math.ceil(extra_minutes / 60) if extra_minutes > 0 else 0
    total_fee = fee_policy["first_hour_fee"] + (extra_hours * fee_policy["next_hour_fee"])
    return total_fee, total_minutes


def format_duration_text(total_minutes):
    if not total_minutes:
        return "0 phút"
    hours, minutes = divmod(int(total_minutes), 60)
    if hours and minutes:
        return f"{hours}h {minutes}p"
    if hours:
        return f"{hours}h"
    return f"{minutes}p"


def normalize_slot_payload(slots):
    normalized = []
    for slot in slots or []:
        try:
            slot_id = int(slot.get("id"))
        except (TypeError, ValueError, AttributeError):
            continue

        raw_status = str(slot.get("status", "")).strip().lower()
        is_occupied = raw_status in {"full", "occupied", "1", "true", "co_xe"}
        normalized.append({
            "slot_id": slot_id,
            "is_occupied": is_occupied,
        })
    return normalized


def normalize_rfid_tag(value):
    return "".join(ch for ch in str(value or "").upper() if ch in "0123456789ABCDEF")


def get_rfid_tag_candidates(value):
    normalized = normalize_rfid_tag(value)
    if not normalized:
        return []

    candidates = [normalized]
    if len(normalized) % 2 == 0:
        reversed_bytes = "".join(
            reversed([normalized[index:index + 2] for index in range(0, len(normalized), 2)])
        )
        if reversed_bytes and reversed_bytes not in candidates:
            candidates.append(reversed_bytes)
    return candidates


def get_parking_log_pk(cursor):
    cursor.execute("SHOW COLUMNS FROM parking_logs LIKE 'log_id'")
    if cursor.fetchone():
        return "log_id"
    return "id"


def describe_pending_session(session):
    if not session:
        return None
    return {
        "action": session.get("action"),
        "plate": session.get("plate"),
        "log_id": session.get("log_id"),
        "expected_rfid_tag": session.get("expected_rfid_tag"),
        "image_path": session.get("image_path"),
        "detected_at": (
            session.get("detected_at").isoformat()
            if session.get("detected_at") else None
        ),
    }


def describe_rfid_enrollment(enrollment):
    if not enrollment:
        return None
    return {
        "status": enrollment.get("status"),
        "owner_name": enrollment.get("owner_name"),
        "is_active": enrollment.get("is_active", True),
        "rfid_tag": enrollment.get("rfid_tag"),
        "msg": enrollment.get("msg"),
        "started_at": (
            enrollment.get("started_at").isoformat()
            if enrollment.get("started_at") else None
        ),
        "finished_at": (
            enrollment.get("finished_at").isoformat()
            if enrollment.get("finished_at") else None
        ),
    }


def get_active_guest_log(cursor, log_pk, plate_number):
    cursor.execute(
        f"""
        SELECT {log_pk} AS parking_log_id, entry_time, rfid_tag
        FROM parking_logs
        WHERE plate_number = %s AND vehicle_type = 'GUEST' AND exit_time IS NULL
        ORDER BY entry_time DESC
        LIMIT 1
        """,
        (plate_number,),
    )
    return cursor.fetchone()


@parking_bp.route('/receive_plate', methods=['POST'])
def receive_plate():
    conn = None
    cursor = None
    try:
        data = request.json or {}
        plate_raw = (data.get('plate') or '').strip().upper()
        image_b64 = data.get('image')

        if not plate_raw:
            return jsonify({"status": "fail"}), 400

        clean_plate = normalize_plate(plate_raw)
        if not is_valid_plate(clean_plate):
            return jsonify({"status": "fail", "msg": "Bien so khong hop le"}), 400

        now = datetime.datetime.now()
        today = datetime.date.today()
        print(f"[RECEIVE_PLATE] plate={clean_plate} at={now.isoformat()}")

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        log_pk = get_parking_log_pk(cursor)
        fee_policy = get_guest_fee_policy(cursor)

        # 1. Kiểm tra xe ra
        cursor.execute(
            f"""
            SELECT {log_pk} AS parking_log_id, vehicle_type, rfid_tag
            FROM parking_logs
            WHERE plate_number = %s AND exit_time IS NULL
            ORDER BY entry_time DESC
            LIMIT 1
            """,
            (clean_plate,),
        )
        active = cursor.fetchone()
        if active:
            print(f"[RECEIVE_PLATE] active_log={active}")
            if active['vehicle_type'] == 'GUEST':
                guest_log = get_active_guest_log(cursor, log_pk, clean_plate)
                guest_fee, parked_minutes = calculate_guest_fee(
                    guest_log.get('entry_time') if guest_log else None,
                    now,
                    fee_policy,
                )
                set_pending_rfid_session({
                    "action": "exit",
                    "plate": clean_plate,
                    "log_id": active['parking_log_id'],
                    "expected_rfid_tag": (active.get('rfid_tag') or '').strip().upper(),
                    "detected_at": now,
                    "parking_fee": float(guest_fee),
                    "parked_minutes": parked_minutes,
                })
                print(f"[RECEIVE_PLATE] pending_exit={describe_pending_session(get_pending_rfid_session())}")
                show_led_message("QUET THE RA")
                return jsonify({
                    "type": "pending_rfid_exit",
                    "parking_fee": float(guest_fee),
                    "parked_minutes": parked_minutes,
                    "duration_text": format_duration_text(parked_minutes),
                    "fee_policy": fee_policy,
                }), 200

            cursor.execute(
                f"UPDATE parking_logs SET exit_time = %s WHERE {log_pk} = %s",
                (now, active['parking_log_id']),
            )
            conn.commit()
            open_barrier(plate_raw)
            show_led_message("TAM BIET")
            return jsonify({"type": "exit"}), 200

        # 2. Kiểm tra thành viên
        cursor.execute(
            "SELECT owner_name, expiry_date FROM registered_users WHERE plate_number = %s",
            (clean_plate,),
        )
        member = cursor.fetchone()
        if member and member['expiry_date'] >= today:
            print(f"[RECEIVE_PLATE] member_entry plate={clean_plate}")
            cursor.execute(
                """
                INSERT INTO parking_logs (plate_number, vehicle_type, entry_time, payment_status)
                VALUES (%s, 'MEMBER', %s, 'PAID')
                """,
                (clean_plate, now),
            )
            conn.commit()
            open_barrier(plate_raw)
            show_led_message(f"CHAO {member['owner_name']}")
            return jsonify({"type": "entry_member"}), 200

        # 3. Kiểm tra bãi đầy
        cursor.execute("SELECT COUNT(*) AS total FROM parking_logs WHERE exit_time IS NULL")
        if cursor.fetchone()['total'] >= MAX_PARKING_SLOTS:
            show_led_message("BAI DAY")
            return jsonify({"status": "full"}), 409

        # 4. Xe khách chờ RFID
        img_path = save_base64_image(plate_raw, image_b64, now)
        set_pending_guest(clean_plate, img_path, now)
        print(f"[RECEIVE_PLATE] pending_entry={describe_pending_session(get_pending_rfid_session())}")
        show_led_message("QUET THE")
        return jsonify({"type": "pending_rfid"}), 200

    except Exception:
        print("[RECEIVE_PLATE] exception")
        traceback.print_exc()
        return jsonify({"status": "error"}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@parking_bp.route('/force-open', methods=['POST'])
def force_open_api():
    open_barrier("ADMIN")
    show_led_message("MO CONG")
    return jsonify({"status": "success"}), 200


@parking_bp.route('/force-close', methods=['POST'])
def force_close_api():
    close_barrier()
    show_led_message("DONG CONG")
    return jsonify({"status": "success"}), 200


@parking_bp.route('/rfid_scan', methods=['POST'])
def rfid_scan():
    conn = None
    cursor = None
    try:
        data = request.json or {}
        rfid_tag = normalize_rfid_tag(data.get('rfid_tag'))
        print(f"[RFID_SCAN] received tag={rfid_tag or '<empty>'}")
        if not rfid_tag:
            return jsonify({"status": "error", "msg": "Thiếu rfid_tag"}), 400

        active_enrollment = get_pending_rfid_enrollment()
        if active_enrollment and active_enrollment.get("status") == "waiting":
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            now = datetime.datetime.now()
            owner_name = (active_enrollment.get("owner_name") or "").strip()
            is_active = bool(active_enrollment.get("is_active", True))
            try:
                cursor.execute(
                    """
                    INSERT INTO allowed_rfid_cards (rfid_tag, owner_name, is_active)
                    VALUES (%s, %s, %s)
                    """,
                    (rfid_tag, owner_name, is_active),
                )
                conn.commit()
                set_pending_rfid_enrollment({
                    **active_enrollment,
                    "status": "done",
                    "rfid_tag": rfid_tag,
                    "msg": "Đã thêm thẻ RFID",
                    "finished_at": now,
                })
                show_led_message("ĐÃ THÊM THẺ")
                return jsonify({
                    "status": "success",
                    "type": "rfid_enrollment",
                    "rfid_tag": rfid_tag,
                    "owner_name": owner_name,
                }), 201
            except Exception:
                conn.rollback()
                set_pending_rfid_enrollment({
                    **active_enrollment,
                    "status": "error",
                    "rfid_tag": rfid_tag,
                    "msg": "Mã thẻ RFID đã tồn tại hoặc không hợp lệ",
                    "finished_at": now,
                })
                show_led_message("THẺ ĐÃ TỒN TẠI")
                return jsonify({
                    "status": "error",
                    "type": "rfid_enrollment",
                    "msg": "Mã thẻ RFID đã tồn tại hoặc không hợp lệ",
                }), 400

        pending_session = get_pending_rfid_session()
        print(f"[RFID_SCAN] pending={describe_pending_session(pending_session)}")
        if not pending_session:
            return jsonify({"status": "no_pending", "msg": "Không có xe đang chờ quét thẻ"}), 404

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        now = datetime.datetime.now()
        log_pk = get_parking_log_pk(cursor)
        if pending_session.get("action") == "exit":
            expected_rfid_tag = normalize_rfid_tag(pending_session.get("expected_rfid_tag"))
            rfid_candidates = get_rfid_tag_candidates(rfid_tag)
            if expected_rfid_tag and expected_rfid_tag not in rfid_candidates:
                print(f"[RFID_SCAN] wrong_exit_tag expected={expected_rfid_tag} actual={rfid_tag}")
                show_led_message("SAI THE")
                return jsonify({"status": "error", "msg": "Thẻ RFID không đúng với xe vào"}), 403

            parking_fee = float(pending_session.get("parking_fee") or 0)
            cursor.execute(
                f"""
                UPDATE parking_logs
                SET exit_time = %s,
                    parking_fee = %s,
                    paid_amount = %s,
                    payment_status = %s
                WHERE {log_pk} = %s
                """,
                (
                    now,
                    parking_fee,
                    parking_fee,
                    'PAID',
                    pending_session["log_id"],
                ),
            )
            conn.commit()
            clear_pending_rfid_session()
            print(f"[RFID_SCAN] exit_success plate={pending_session['plate']} tag={rfid_tag}")

            open_barrier(pending_session['plate'])
            show_led_message(f"PHI {int(parking_fee)}")
            return jsonify({
                "status": "success",
                "type": "exit",
                "plate_number": pending_session['plate'],
                "rfid_tag": rfid_tag,
                "exit_time": now.isoformat(),
                "parking_fee": parking_fee,
                "parked_minutes": pending_session.get("parked_minutes", 0),
                "duration_text": format_duration_text(pending_session.get("parked_minutes", 0)),
            }), 200

        rfid_candidates = get_rfid_tag_candidates(rfid_tag)
        placeholders = ", ".join(["%s"] * len(rfid_candidates))
        cursor.execute(
            f"""
            SELECT rfid_tag, owner_name
            FROM allowed_rfid_cards
            WHERE rfid_tag IN ({placeholders}) AND is_active = TRUE
            """,
            rfid_candidates,
        )
        allowed_card = cursor.fetchone()
        if not allowed_card:
            print(f"[RFID_SCAN] invalid_card tag={rfid_tag}")
            show_led_message("THE KHONG HOP LE")
            return jsonify({"status": "error", "msg": "Thẻ RFID không hợp lệ"}), 403

        cursor.execute(
            """
            INSERT INTO parking_logs (plate_number, rfid_tag, image_path, vehicle_type, entry_time, payment_status)
            VALUES (%s, %s, %s, 'GUEST', %s, 'UNPAID')
            """,
            (pending_session['plate'], rfid_tag, pending_session.get('image_path'), now),
        )
        conn.commit()
        clear_pending_rfid_session()
        print(
            f"[RFID_SCAN] entry_success plate={pending_session['plate']} "
            f"tag={rfid_tag} owner={allowed_card.get('owner_name')}"
        )

        open_barrier(pending_session['plate'])
        show_led_message("WELCOME")
        return jsonify({
            "status": "success",
            "type": "entry",
            "plate_number": pending_session['plate'],
            "rfid_tag": rfid_tag,
            "rfid_owner": allowed_card.get('owner_name'),
            "entry_time": now.isoformat(),
        }), 200
    except Exception:
        print("[RFID_SCAN] exception")
        traceback.print_exc()
        return jsonify({"status": "error", "msg": "Lỗi xử lý quét thẻ RFID"}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@parking_bp.route('/rfid_status', methods=['GET'])
def rfid_status():
    pending_session = get_pending_rfid_session()
    if not pending_session:
        return jsonify({
            "status": "idle",
            "pending": None,
        }), 200

    return jsonify({
        "status": "waiting_rfid",
        "pending": describe_pending_session(pending_session),
    }), 200


@parking_bp.route('/rfid_status', methods=['DELETE'])
def clear_rfid_status():
    pending_session = get_pending_rfid_session()
    clear_pending_rfid_session()
    show_led_message("HUY QUET THE")
    return jsonify({
        "status": "success",
        "msg": "Da huy xe dang cho quet the RFID",
        "cleared": describe_pending_session(pending_session),
    }), 200


@parking_bp.route('/rfid-cards/enroll', methods=['POST'])
def start_rfid_card_enrollment():
    if get_pending_rfid_session():
        return jsonify({
            "status": "error",
            "msg": "Đang có xe cho quẹt thẻ, vui long xử lý xong trước khi thêm thẻ mới",
        }), 409

    data = request.json or {}
    set_pending_rfid_enrollment({
        "status": "waiting",
        "owner_name": (data.get("owner_name") or "").strip(),
        "is_active": bool(data.get("is_active", True)),
        "started_at": datetime.datetime.now(),
    })
    show_led_message("QUET THE MOI")
    return jsonify({
        "status": "waiting",
        "msg": "Vui long quet the RFID moi tren dau doc",
    }), 202


@parking_bp.route('/rfid-cards/enroll-status', methods=['GET'])
def get_rfid_card_enrollment_status():
    enrollment = get_pending_rfid_enrollment()
    if not enrollment:
        return jsonify({"status": "idle", "data": None}), 200
    return jsonify({
        "status": enrollment.get("status"),
        "data": describe_rfid_enrollment(enrollment),
    }), 200


@parking_bp.route('/rfid-cards/enroll', methods=['DELETE'])
def cancel_rfid_card_enrollment():
    clear_pending_rfid_enrollment()
    return jsonify({"status": "success", "msg": "Da huy cho quet the RFID"}), 200


@parking_bp.route('/update-parking', methods=['POST'])
def update_parking_slots():
    data = request.json or {}
    slots = normalize_slot_payload(data.get("slots"))
    if not slots:
        return jsonify({"status": "error", "msg": "Không có dữ liệu ô đỗ hợp lệ"}), 400

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        for slot in slots:
            cursor.execute(
                """
                INSERT INTO parking_slot_status (slot_id, is_occupied, updated_at)
                VALUES (%s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    is_occupied = VALUES(is_occupied),
                    updated_at = VALUES(updated_at)
                """,
                (slot["slot_id"], slot["is_occupied"], datetime.datetime.now()),
            )

        slot_ids = [slot["slot_id"] for slot in slots]
        placeholders = ", ".join(["%s"] * len(slot_ids))
        cursor.execute(
            f"DELETE FROM parking_slot_status WHERE slot_id NOT IN ({placeholders})",
            slot_ids,
        )

        conn.commit()
        return jsonify({
            "status": "success",
            "updated": len(slots),
        }), 200
    except Exception:
        traceback.print_exc()
        if conn:
            conn.rollback()
        return jsonify({"status": "error", "msg": "Không thể cập nhật trạng thái ô đỗ"}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@parking_bp.route('/parking-slots', methods=['GET'])
def get_parking_slots():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT slot_id, is_occupied, updated_at
            FROM parking_slot_status
            ORDER BY slot_id ASC
            """
        )
        slots = cursor.fetchall()
        occupied_count = sum(1 for slot in slots if slot.get("is_occupied"))
        return jsonify({
            "status": "success",
            "occupied_count": occupied_count,
            "total_slots": len(slots),
            "slots": [
                {
                    "slot_id": slot["slot_id"],
                    "is_occupied": bool(slot["is_occupied"]),
                    "updated_at": slot["updated_at"].isoformat() if slot.get("updated_at") else None,
                }
                for slot in slots
            ],
        }), 200
    finally:
        cursor.close()
        conn.close()


@parking_bp.route('/guest-fee-settings', methods=['GET'])
def get_guest_fee_settings():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        return jsonify({
            "status": "success",
            "data": get_guest_fee_policy(cursor),
        }), 200
    finally:
        cursor.close()
        conn.close()


@parking_bp.route('/guest-fee-settings', methods=['POST'])
def update_guest_fee_settings():
    data = request.json or {}
    try:
        grace_minutes = int(data.get("grace_minutes"))
        first_hour_fee = int(data.get("first_hour_fee"))
        next_hour_fee = int(data.get("next_hour_fee"))
    except (TypeError, ValueError):
        return jsonify({"status": "error", "msg": "Bảng giá không hợp lệ"}), 400

    if grace_minutes < 0 or first_hour_fee < 0 or next_hour_fee < 0:
        return jsonify({"status": "error", "msg": "Bảng giá không được âm"}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        updates = {
            "guest_fee_grace_minutes": str(grace_minutes),
            "guest_fee_first_hour": str(first_hour_fee),
            "guest_fee_next_hour": str(next_hour_fee),
        }
        for setting_key, setting_value in updates.items():
            cursor.execute(
                """
                INSERT INTO system_settings (setting_key, setting_value)
                VALUES (%s, %s)
                ON DUPLICATE KEY UPDATE setting_value = VALUES(setting_value)
                """,
                (setting_key, setting_value),
            )
        conn.commit()
        return jsonify({
            "status": "success",
            "msg": "Đã cập nhật bảng giá gửi xe",
            "data": {
                "grace_minutes": grace_minutes,
                "first_hour_fee": first_hour_fee,
                "next_hour_fee": next_hour_fee,
            },
        }), 200
    except Exception as exc:
        conn.rollback()
        return jsonify({"status": "error", "msg": str(exc)}), 500
    finally:
        cursor.close()
        conn.close()


@parking_bp.route('/camera-settings', methods=['GET'])
def get_camera_settings():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        return jsonify({
            "status": "success",
            "data": get_camera_settings_payload(cursor),
        }), 200
    finally:
        cursor.close()
        conn.close()


@parking_bp.route('/camera-settings', methods=['POST'])
def update_camera_settings():
    data = request.json or {}
    camera_detection = str(data.get("camera_detection") or "").strip()
    camera_monitor = str(data.get("camera_monitor") or "").strip()

    if not camera_detection or not camera_monitor:
        return jsonify({"status": "error", "msg": "Link camera không được để trống"}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        updates = {
            "camera_detection": camera_detection,
            "camera_monitor": camera_monitor,
        }
        for setting_key, setting_value in updates.items():
            cursor.execute(
                """
                INSERT INTO system_settings (setting_key, setting_value)
                VALUES (%s, %s)
                ON DUPLICATE KEY UPDATE setting_value = VALUES(setting_value)
                """,
                (setting_key, setting_value),
            )
        conn.commit()
        return jsonify({
            "status": "success",
            "msg": "Đã cập nhật cấu hình camera. Khởi động lại phần mềm AI để áp dụng.",
            "data": updates,
        }), 200
    except Exception as exc:
        conn.rollback()
        return jsonify({"status": "error", "msg": str(exc)}), 500
    finally:
        cursor.close()
        conn.close()


@parking_bp.route('/rfid-cards', methods=['GET'])
def get_rfid_cards():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT id, rfid_tag, owner_name, is_active, created_at
            FROM allowed_rfid_cards
            ORDER BY created_at DESC, id DESC
            """
        )
        cards = cursor.fetchall()
        return jsonify({
            "status": "success",
            "data": [
                {
                    "id": card["id"],
                    "rfid_tag": card["rfid_tag"],
                    "owner_name": card.get("owner_name") or "",
                    "is_active": bool(card.get("is_active")),
                    "created_at": card["created_at"].isoformat() if card.get("created_at") else None,
                }
                for card in cards
            ],
        }), 200
    finally:
        cursor.close()
        conn.close()


@parking_bp.route('/rfid-cards', methods=['POST'])
def create_rfid_card():
    data = request.json or {}
    rfid_tag = normalize_rfid_tag(data.get("rfid_tag"))
    owner_name = (data.get("owner_name") or "").strip()
    is_active = bool(data.get("is_active", True))

    if not rfid_tag:
        return jsonify({"status": "error", "msg": "Mã thẻ RFID không được để trống"}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO allowed_rfid_cards (rfid_tag, owner_name, is_active)
            VALUES (%s, %s, %s)
            """,
            (rfid_tag, owner_name, is_active),
        )
        conn.commit()
        return jsonify({"status": "success", "msg": "Đã thêm thẻ RFID"}), 201
    except Exception as exc:
        conn.rollback()
        return jsonify({"status": "error", "msg": "Mã thẻ RFID đã tồn tại hoặc không hợp lệ"}), 400
    finally:
        cursor.close()
        conn.close()


@parking_bp.route('/rfid-cards/<int:card_id>', methods=['PUT'])
def update_rfid_card(card_id):
    data = request.json or {}
    rfid_tag = normalize_rfid_tag(data.get("rfid_tag"))
    owner_name = (data.get("owner_name") or "").strip()
    is_active = bool(data.get("is_active", True))

    if not rfid_tag:
        return jsonify({"status": "error", "msg": "Mã thẻ RFID không được để trống"}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT id FROM allowed_rfid_cards WHERE id = %s", (card_id,))
        if not cursor.fetchone():
            return jsonify({"status": "error", "msg": "Không tìm thấy thẻ RFID"}), 404

        cursor.execute(
            """
            UPDATE allowed_rfid_cards
            SET rfid_tag = %s, owner_name = %s, is_active = %s
            WHERE id = %s
            """,
            (rfid_tag, owner_name, is_active, card_id),
        )
        conn.commit()
        return jsonify({"status": "success", "msg": "Đã cập nhật thẻ RFID"}), 200
    except Exception:
        conn.rollback()
        return jsonify({"status": "error", "msg": "Mã thẻ RFID đã tồn tại hoặc không hợp lệ"}), 400
    finally:
        cursor.close()
        conn.close()


@parking_bp.route('/rfid-cards/<int:card_id>', methods=['DELETE'])
def delete_rfid_card(card_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM allowed_rfid_cards WHERE id = %s", (card_id,))
        conn.commit()
        if cursor.rowcount == 0:
            return jsonify({"status": "error", "msg": "Không tìm thấy thẻ RFID"}), 404
        return jsonify({"status": "success", "msg": "Đã xóa thẻ RFID"}), 200
    finally:
        cursor.close()
        conn.close()
