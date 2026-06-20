from flask import Flask, render_template, jsonify
from flask_jwt_extended import JWTManager
from flask_cors import CORS
from config import Config
from database import init_db, get_db_connection
from modules.auth import auth_bp
from modules.subscription import sub_bp
from modules.history import history_bp
from modules.parking import parking_bp, get_guest_fee_policy # Import parking_bp sau khi đã sửa ở trên
from modules.profile import profile_bp
from modules.mqtt_handler import init_mqtt

app = Flask(__name__)
CORS(app)
app.config.from_object(Config)
app.config["JWT_SECRET_KEY"] = Config.JWT_SECRET_KEY
jwt = JWTManager(app)

init_db()

# ĐĂNG KÝ BLUEPRINT ĐÚNG CHUẨN
app.register_blueprint(auth_bp, url_prefix='/api/auth')
app.register_blueprint(sub_bp, url_prefix='/api/sub')
app.register_blueprint(history_bp, url_prefix='/api/history')
app.register_blueprint(profile_bp, url_prefix='/api/profile')
app.register_blueprint(parking_bp, url_prefix='/api') # /api/receive_plate, /api/force-open...

@app.route('/api/stats', methods=['GET'])
def get_stats():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT COUNT(*) AS c FROM registered_users")
        reg = cursor.fetchone()['c']
        cursor.execute("SELECT COUNT(*) AS c FROM parking_logs WHERE exit_time IS NULL")
        lot = cursor.fetchone()['c']
        cursor.execute("SELECT COUNT(*) AS c FROM parking_logs WHERE DATE(entry_time) = CURDATE()")
        today_logs = cursor.fetchone()['c']
        cursor.execute("SELECT COUNT(*) AS c FROM app_customers")
        total_users = cursor.fetchone()['c']
        cursor.execute("SELECT COUNT(*) AS c FROM parking_slot_status WHERE is_occupied = TRUE")
        occupied_slots = cursor.fetchone()['c']
        cursor.execute(
            """
            SELECT COALESCE(SUM(paid_amount), 0) AS total
            FROM parking_logs
            WHERE vehicle_type = 'GUEST' AND DATE(exit_time) = CURDATE()
            """
        )
        today_guest_revenue = float(cursor.fetchone()['total'] or 0)
        fee_policy = get_guest_fee_policy(cursor)
        return jsonify({
            "registered_vehicles": reg,
            "cars_in_lot": lot,
            "today_logs": today_logs,
            "total_users": total_users,
            "occupied_slots": occupied_slots,
            "today_guest_revenue": today_guest_revenue,
            "guest_fee_policy": fee_policy,
        })
    finally:
        cursor.close()
        conn.close()

@app.route('/')
def index():
    return render_template('dashboard_overview.html')

@app.route('/dashboard')
def dashboard_overview():
    return render_template('dashboard_overview.html')

@app.route('/dashboard/logs')
def dashboard_logs():
    return render_template('dashboard_logs.html')

@app.route('/dashboard/accounts')
def dashboard_accounts():
    return render_template('dashboard_accounts.html')

@app.route('/dashboard/plans')
def dashboard_plans():
    return render_template('dashboard_plans.html')

@app.route('/dashboard/settings')
def dashboard_settings():
    return render_template('dashboard_settings.html')

if __name__ == '__main__':
    init_mqtt()
    app.run(host='0.0.0.0', port=5000, debug=Config.DEBUG, use_reloader=False)
