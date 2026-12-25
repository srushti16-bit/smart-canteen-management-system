# Main Flask Application
# File: backend/app.py
from flask import Flask, request, jsonify
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import hashlib
import jwt
import datetime
import random
import string
import sys
import os
import time
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))

from ml.prediction import CrowdPredictor


app = Flask(__name__)
CORS(app, resources={r"/api/*": {"origins": "*"}}) # Enable CORS for frontend to connect
# Configuration
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')
app.config['DATABASE'] = os.path.join(os.path.dirname(__file__), '..', 'database', 'canteen.db')

RAZORPAY_KEY_ID = os.getenv('RAZORPAY_KEY_ID', '')
RAZORPAY_KEY_SECRET = os.getenv('RAZORPAY_KEY_SECRET', '')
RAZORPAY_WEBHOOK_SECRET = os.getenv('RAZORPAY_WEBHOOK_SECRET', '')
try:
    import razorpay  # type: ignore[import-not-found]
    razorpay_client = razorpay.Client(auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET)) if (RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET) else None
except Exception:
    razorpay_client = None

# Database helper functions
def get_db():
    """Create database connection"""
    # SQLite default is serialized. We set a higher timeout, WAL mode, and busy timeout to avoid locked errors.
    conn = sqlite3.connect(app.config['DATABASE'], timeout=60, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA journal_mode=WAL;')
    conn.execute('PRAGMA synchronous=NORMAL;')
    conn.execute('PRAGMA busy_timeout = 60000;')
    return conn

def init_db():
    """Initialize database with schema"""
    with app.app_context():
        db = get_db()
        with open(os.path.join(os.path.dirname(__file__), '..', 'database', 'schema.sql'), 'r') as f:
            db.executescript(f.read())
        db.commit()


def migrate_db():
    """Run lightweight migrations (safe ALTERs) to add new columns if missing."""
    conn = get_db()
    cursor = conn.cursor()
    # Add payment_status, transaction_id, qr_verified, verified_by, verified_at to orders table if not exists
    try:
        cursor.execute("ALTER TABLE orders ADD COLUMN payment_status VARCHAR(20) DEFAULT 'pending'")
    except Exception:
        pass
    try:
        cursor.execute("ALTER TABLE orders ADD COLUMN transaction_id VARCHAR(100)")
    except Exception:
        pass
    try:
        cursor.execute("ALTER TABLE orders ADD COLUMN qr_verified INTEGER DEFAULT 0")
    except Exception:
        pass
    try:
        cursor.execute("ALTER TABLE orders ADD COLUMN verified_by INTEGER")
    except Exception:
        pass
    try:
        cursor.execute("ALTER TABLE orders ADD COLUMN verified_at TIMESTAMP")
    except Exception:
        pass

    # Notifications table (new feature)
    try:
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                role VARCHAR(20),
                title VARCHAR(255) NOT NULL,
                message TEXT NOT NULL,
                is_read INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
    except Exception:
        pass
    try:
        cursor.execute("ALTER TABLE orders ADD COLUMN qr_verified INTEGER DEFAULT 0")
    except Exception:
        pass
    try:
        cursor.execute("ALTER TABLE orders ADD COLUMN verified_by INTEGER")
    except Exception:
        pass
    try:
        cursor.execute("ALTER TABLE orders ADD COLUMN verified_at TIMESTAMP")
    except Exception:
        pass

    # Add nutrition and loyalty fields
    try:
        cursor.execute("ALTER TABLE menu_items ADD COLUMN calories INTEGER DEFAULT 0")
    except Exception:
        pass
    try:
        cursor.execute("ALTER TABLE menu_items ADD COLUMN is_available INTEGER DEFAULT 1")
    except Exception:
        pass
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN loyalty_points INTEGER DEFAULT 0")
    except Exception:
        pass
    try:
        cursor.execute("ALTER TABLE orders ADD COLUMN points_earned INTEGER DEFAULT 0")
    except Exception:
        pass
    try:
        cursor.execute("ALTER TABLE orders ADD COLUMN points_redeemed INTEGER DEFAULT 0")
    except Exception:
        pass

    # Phase 1: Real-time crowd observations & prediction history
    try:
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS crowd_observations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                observed_at TIMESTAMP NOT NULL,
                active_orders INTEGER DEFAULT 0,
                active_items INTEGER DEFAULT 0,
                total_prep_minutes INTEGER DEFAULT 0,
                orders_last_15m INTEGER DEFAULT 0,
                orders_last_30m INTEGER DEFAULT 0,
                orders_last_60m INTEGER DEFAULT 0,
                hour INTEGER NOT NULL,
                day_of_week INTEGER NOT NULL,
                is_weekend INTEGER DEFAULT 0
            )
        ''')
    except Exception:
        pass
    try:
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS prediction_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                predicted_at TIMESTAMP NOT NULL,
                model_type VARCHAR(50),
                crowd_level VARCHAR(20),
                predicted_15m REAL,
                predicted_30m REAL,
                predicted_60m REAL,
                estimated_wait_mins INTEGER,
                active_orders INTEGER,
                mae REAL,
                rmse REAL,
                r2_score REAL
            )
        ''')
    except Exception:
        pass

    # Phase 3: Student Digital Wallet (Demo-Credit Ledger)
    try:
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS wallet_accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER UNIQUE NOT NULL,
                balance REAL DEFAULT 0.0,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        ''')
    except Exception:
        pass
    try:
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS wallet_transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                amount REAL NOT NULL,
                tx_type VARCHAR(20) NOT NULL,
                status VARCHAR(20) DEFAULT 'success',
                description VARCHAR(255),
                reference_id VARCHAR(100) UNIQUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        ''')
    except Exception:
        pass

    # Phase 4: Razorpay Payment Transactions
    try:
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS payment_transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER,
                user_id INTEGER,
                razorpay_order_id VARCHAR(100) UNIQUE,
                razorpay_payment_id VARCHAR(100) UNIQUE,
                razorpay_signature VARCHAR(255),
                amount REAL NOT NULL,
                currency VARCHAR(10) DEFAULT 'INR',
                status VARCHAR(30) DEFAULT 'created',
                method VARCHAR(50),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (order_id) REFERENCES orders(id),
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        ''')
    except Exception:
        pass

    # Task 4: Inventory change logs
    try:
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS inventory_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_id INTEGER NOT NULL,
                change_amount INTEGER NOT NULL,
                new_stock INTEGER NOT NULL,
                reason VARCHAR(50) NOT NULL,
                order_id INTEGER,
                staff_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (item_id) REFERENCES menu_items(id)
            )
        ''')
    except Exception:
        pass

    conn.commit()
    conn.close()


def record_order_history(order_id):
    """Record a completed order into order_history for prediction training."""
    conn = get_db()
    cursor = conn.cursor()

    # Get order details
    cursor.execute("SELECT id, total_amount, order_time FROM orders WHERE id = ?", (order_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return

    # Parse time components
    order_time = row['order_time']
    try:
        dt = datetime.datetime.fromisoformat(order_time)
    except Exception:
        # fallback: use now
        dt = datetime.datetime.now()

    date = dt.date().isoformat()
    hour = dt.hour
    day_of_week = dt.weekday()

    # Insert a simple record with order_count=1 (one order event)
    cursor.execute("""
        INSERT INTO order_history (date, hour, day_of_week, order_count, total_revenue)
        VALUES (?, ?, ?, ?, ?)
    """, (date, hour, day_of_week, 1, row['total_amount']))

    conn.commit()
    conn.close()


def create_notification(user_id, role, title, message):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO notifications (user_id, role, title, message, is_read)
        VALUES (?, ?, ?, ?, 0)
    """, (user_id, role, title, message))
    conn.commit()
    conn.close()

# Loyalty helpers

def get_user_loyalty(user_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT loyalty_points FROM users WHERE id = ?", (user_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return row['loyalty_points'] if 'loyalty_points' in row.keys() else 0
    return 0


def change_user_loyalty(user_id, points_delta):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET loyalty_points = COALESCE(loyalty_points,0) + ? WHERE id = ?", (points_delta, user_id))
    conn.commit()
    conn.close()

# Helper functions
def hash_password(password):
    """Hash password using Werkzeug (PBKDF2/scrypt)"""
    return generate_password_hash(password)

def verify_password(stored_hash, password):
    """Verify password against Werkzeug hash or legacy MD5 hash"""
    if stored_hash and (stored_hash.startswith('pbkdf2:') or stored_hash.startswith('scrypt:')):
        return check_password_hash(stored_hash, password)
    return stored_hash == hashlib.md5(password.encode()).hexdigest()

def generate_qr_code():
    """Generate unique QR code for orders"""
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))

def create_token(user_id, role):
    """Create JWT token"""
    payload = {
        'user_id': user_id,
        'role': role,
        'exp': datetime.datetime.utcnow() + datetime.timedelta(days=7)
    }
    return jwt.encode(payload, app.config['SECRET_KEY'], algorithm='HS256')

def verify_token(token):
    """Verify JWT token"""
    try:
        payload = jwt.decode(token, app.config['SECRET_KEY'], algorithms=['HS256'])
        return payload
    except:
        return None

# ==================== AUTHENTICATION ROUTES ====================

@app.route('/api/register', methods=['POST'])
def register():
    """Register new user"""
    try:
        data = request.json
        conn = get_db()
        cursor = conn.cursor()
        
        # Check if email already exists
        cursor.execute("SELECT * FROM users WHERE email = ?", (data['email'],))
        if cursor.fetchone():
            return jsonify({'message': 'Email already registered'}), 400
        
        # Hash password
        hashed_password = hash_password(data['password'])
        
        # Insert user
        cursor.execute("""
            INSERT INTO users (name, email, password, phone, role, student_id)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (data['name'], data['email'], hashed_password, 
              data['phone'], data['role'], data.get('studentId', '')))
        
        conn.commit()
        conn.close()
        
        return jsonify({'message': 'Registration successful'}), 201
        
    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}'}), 500

@app.route('/api/login', methods=['POST'])
def login():
    """User login"""
    try:
        data = request.json
        conn = get_db()
        cursor = conn.cursor()
        
        # Find user
        cursor.execute("SELECT * FROM users WHERE email = ?", (data['email'],))
        user = cursor.fetchone()
        conn.close()

        if not user or not verify_password(user['password'], data['password']):
            return jsonify({'message': 'Invalid credentials'}), 401
        
        # Create JWT token
        token = create_token(user['id'], user['role'])
        
        return jsonify({
            'token': token,
            'user': {
                'id': user['id'],
                'name': user['name'],
                'email': user['email'],
                'role': user['role'],
                'student_id': user['student_id']
            }
        }), 200
        
    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}'}), 500

# ==================== MENU ROUTES ====================

@app.route('/api/menu', methods=['GET'])
def get_menu():
    """Get all menu items"""
    try:
        conn = get_db()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT * FROM menu_items 
            WHERE is_available = 1 
            ORDER BY category, name
        """)
        
        items = [dict(row) for row in cursor.fetchall()]
        conn.close()
        
        return jsonify(items), 200
        
    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}'}), 500

@app.route('/api/menu/<int:item_id>', methods=['GET'])
def get_menu_item(item_id):
    """Get single menu item"""
    try:
        conn = get_db()
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM menu_items WHERE id = ?", (item_id,))
        item = cursor.fetchone()
        conn.close()
        
        if not item:
            return jsonify({'message': 'Item not found'}), 404
            
        return jsonify(dict(item)), 200
        
    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}'}), 500


# ==================== STAFF MENU MANAGEMENT ROUTES ====================

@app.route('/api/staff/menu-items', methods=['GET'])
def staff_get_menu_items():
    try:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM menu_items ORDER BY category, name")
        items = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return jsonify(items), 200
    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}'}), 500


@app.route('/api/staff/menu-items', methods=['POST'])
def staff_add_menu_item():
    try:
        data = request.json or {}
        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO menu_items (name, category, price, image_url, stock, preparation_time, is_available, calories)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            data.get('name'),
            data.get('category'),
            float(data.get('price', 0)),
            data.get('image') or data.get('image_url') or 'images/default-food.jpg',
            int(data.get('stock', 0)),
            int(data.get('preparation_time', 10)),
            1 if data.get('is_available', True) else 0,
            int(data.get('calories', 0))
        ))
        conn.commit()
        item_id = cursor.lastrowid
        conn.close()

        return jsonify({'message': 'Item added', 'id': item_id}), 201
    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}'}), 500


@app.route('/api/staff/menu-items/<int:item_id>', methods=['PUT'])
def staff_update_menu_item(item_id):
    try:
        data = request.json or {}
        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE menu_items
            SET name = ?, category = ?, price = ?, image_url = ?, stock = ?, preparation_time = ?, is_available = ?, calories = ?
            WHERE id = ?
        """, (
            data.get('name'),
            data.get('category'),
            float(data.get('price', 0)),
            data.get('image') or data.get('image_url') or 'images/default-food.jpg',
            int(data.get('stock', 0)),
            int(data.get('preparation_time', 10)),
            1 if data.get('is_available', True) else 0,
            int(data.get('calories', 0)),
            item_id
        ))

        conn.commit()
        conn.close()

        return jsonify({'message': 'Item updated'}), 200
    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}'}), 500


@app.route('/api/staff/menu-items/<int:item_id>', methods=['DELETE'])
def staff_delete_menu_item(item_id):
    try:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM menu_items WHERE id = ?", (item_id,))
        conn.commit()
        conn.close()
        return jsonify({'message': 'Item deleted'}), 200
    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}'}), 500


@app.route('/api/staff/menu-items/<int:item_id>/stock', methods=['PUT'])
def staff_update_menu_item_stock(item_id):
    try:
        data = request.json or {}
        new_stock = int(data.get('stock', 0))
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("UPDATE menu_items SET stock = ? WHERE id = ?", (new_stock, item_id))
        conn.commit()
        conn.close()
        return jsonify({'message': 'Stock updated', 'stock': new_stock}), 200
    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}'}), 500


@app.route('/api/staff/menu-items/<int:item_id>/availability', methods=['PUT'])
def staff_update_menu_item_availability(item_id):
    try:
        data = request.json or {}
        available = data.get('is_available')
        available_flag = 1 if available in [True, 'true', '1', 1] else 0
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("UPDATE menu_items SET is_available = ? WHERE id = ?", (available_flag, item_id))
        conn.commit()
        conn.close()
        return jsonify({'message': 'Availability updated', 'is_available': bool(available_flag)}), 200
    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}'}), 500


@app.route('/api/staff/menu-items/<int:item_id>/upload-image', methods=['POST'])
def staff_upload_menu_item_image(item_id):
    try:
        data = request.json or {}
        image_data = data.get('base64_image')
        if not image_data:
            return jsonify({'message': 'Image data required'}), 400

        # Save file under uploads or store URI as data URI
        image_url = image_data
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("UPDATE menu_items SET image_url = ? WHERE id = ?", (image_url, item_id))
        conn.commit()
        conn.close()

        return jsonify({'message': 'Image stored', 'image_url': image_url}), 200
    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}'}), 500


# ==================== ORDER ROUTES ====================
@app.route('/api/orders', methods=['POST'])
def place_order():
    """Place new order with loyalty and optional payment status"""
    data = request.json or {}
    conn = get_db()
    cursor = conn.cursor()

    user_id = data.get('userId') or data.get('user_id')
    total_amount = float(data.get('totalAmount') or data.get('total_amount') or 0)
    payment_method = data.get('paymentMethod') or data.get('payment_method') or 'cash'
    demo_outcome = data.get('demoOutcome', 'success')
    items = data.get('items', [])
    redeem_points = int(data.get('redeemPoints') or data.get('redeem_points') or 0)

    if not user_id or total_amount <= 0 or not items:
        conn.close()
        return jsonify({'message': 'Invalid order payload'}), 400

    try:
        # Handle simulated failed Demo Online Payment without deducting inventory
        if payment_method == 'demo_online' and demo_outcome == 'failed':
            qr_code = generate_qr_code()
            tx_id = f"DEMO_SIM_FAILED_{int(time.time() * 1000)}"
            cursor.execute("""
                INSERT INTO orders (user_id, total_amount, payment_method, payment_status, transaction_id, qr_code, status)
                VALUES (?, ?, 'demo_online', 'FAILED', ?, ?, 'payment_failed')
            """, (user_id, total_amount, tx_id, qr_code))
            order_id = cursor.lastrowid
            conn.commit()
            return jsonify({
                'message': 'Demo payment failed (simulated). Inventory was not deducted.',
                'orderId': order_id,
                'paymentStatus': 'FAILED',
                'transactionId': tx_id
            }), 402
        # Check and reduce stock first
        for item in items:
            qty = int(item.get('quantity', 1))
            cursor.execute("""
                UPDATE menu_items
                SET stock = stock - ?
                WHERE id = ? AND stock >= ?
            """, (qty, item['id'], qty))

            if cursor.rowcount == 0:
                conn.rollback()
                return jsonify({'message': f"Item {item.get('name','')} out of stock"}), 400

        # Loyalty: Buy 5 get 1 free
        total_quantity = sum(int(item.get('quantity', 1)) for item in items)
        free_item_sets = total_quantity // 5
        min_price = min((float(item.get('price', 0)) for item in items), default=0)
        loyalty_discount = free_item_sets * min_price

        # Redeem loyalty points as currency using the same transaction
        cursor.execute("SELECT COALESCE(loyalty_points, 0) AS loyalty_points FROM users WHERE id = ?", (user_id,))
        user_row = cursor.fetchone()
        user_points = user_row['loyalty_points'] if user_row else 0
        if redeem_points > user_points:
            redeem_points = user_points
        redeem_discount = float(redeem_points)

        final_total = max(0.0, total_amount - loyalty_discount - redeem_discount)

        # Earn points: 1 point per â‚¹20, plus 1 bonus for each 5 items
        earned_points = int(final_total // 20) + free_item_sets

        # Update user points in the same transaction to avoid SQLite locking
        cursor.execute(
            "UPDATE users SET loyalty_points = COALESCE(loyalty_points,0) + ? WHERE id = ?",
            (earned_points - redeem_points, user_id)
        )

        if payment_method == 'demo_online':
            payment_status = 'PAID_DEMO'
        elif payment_method in ['upi', 'card', 'wallet']:
            payment_status = 'success'
        else:
            payment_status = 'pending'
        qr_code = generate_qr_code()

        if payment_method == 'wallet':
            cursor.execute("INSERT OR IGNORE INTO wallet_accounts (user_id, balance) VALUES (?, 0.0)", (user_id,))
            cursor.execute("SELECT balance FROM wallet_accounts WHERE user_id = ?", (user_id,))
            w_row = cursor.fetchone()
            current_bal = float(w_row['balance']) if w_row else 0.0
            if current_bal < final_total:
                conn.rollback()
                return jsonify({'message': f'Insufficient wallet balance (â‚¹{current_bal:.2f} available, â‚¹{final_total:.2f} required)'}), 400
            cursor.execute(
                "UPDATE wallet_accounts SET balance = balance - ?, updated_at = CURRENT_TIMESTAMP WHERE user_id = ? AND balance >= ?",
                (final_total, user_id, final_total)
            )
            if cursor.rowcount == 0:
                conn.rollback()
                return jsonify({'message': 'Wallet deduction failed due to insufficient balance'}), 400

        cursor.execute("""
            INSERT INTO orders (user_id, total_amount, payment_method, payment_status, qr_code, status, points_earned, points_redeemed)
            VALUES (?, ?, ?, ?, ?, 'preparing', ?, ?)
        """, (user_id, final_total, payment_method, payment_status, qr_code, earned_points, redeem_points))

        order_id = cursor.lastrowid

        if payment_method == 'wallet':
            cursor.execute("""
                INSERT INTO wallet_transactions (user_id, amount, tx_type, status, description, reference_id)
                VALUES (?, ?, 'debit', 'success', ?, ?)
            """, (user_id, final_total, f'Order #{order_id} payment (Demo Credits)', f'order_debit_{order_id}'))

        for item in items:
            cursor.execute("""
                INSERT INTO order_items (order_id, menu_item_id, quantity, price)
                VALUES (?, ?, ?, ?)
            """, (order_id, item['id'], item['quantity'], item['price']))
            try:
                cur_s = cursor.execute("SELECT stock FROM menu_items WHERE id = ?", (item['id'],)).fetchone()
                new_s = int(cur_s['stock']) if cur_s else 0
                cursor.execute("""
                    INSERT INTO inventory_logs (item_id, change_amount, new_stock, reason, order_id)
                    VALUES (?, ?, ?, 'order_deduction', ?)
                """, (item['id'], -int(item.get('quantity', 1)), new_s, order_id))
            except Exception:
                pass

        conn.commit()

        create_notification(user_id, 'student', 'Order Placed', f'Your order #{order_id} has been placed.')
        create_notification(None, 'staff', 'New Order', f'New order #{order_id} placed by user {user_id}.')

        # Low-stock alert for staff if any ordered item dropped to <= 5 (avoid duplicate unread alerts)
        try:
            conn_chk = get_db()
            low_items = conn_chk.execute(
                "SELECT name, stock FROM menu_items WHERE id IN ({}) AND stock <= 5".format(
                    ','.join('?' for _ in items)
                ),
                [item['id'] for item in items]
            ).fetchall()
            for li in low_items:
                msg_text = f"{li['name']}: {li['stock']} remaining – Low Stock Alert!"
                existing_alert = conn_chk.execute(
                    "SELECT id FROM notifications WHERE role = 'staff' AND title = 'Low Stock Alert' AND message LIKE ? AND is_read = 0",
                    (f"{li['name']}:%",)
                ).fetchone()
                if not existing_alert:
                    create_notification(None, 'staff', 'Low Stock Alert', msg_text)
            conn_chk.close()
        except Exception:
            pass

        return jsonify({
            'message': 'Order placed successfully',
            'orderId': order_id,
            'qrCode': qr_code,
            'totalAmount': final_total,
            'pointsEarned': earned_points,
            'pointsRedeemed': redeem_points,
            'loyaltyDiscount': loyalty_discount,
            'redeemDiscount': redeem_discount
        }), 201

    except Exception as e:
        conn.rollback()
        return jsonify({'message': str(e)}), 500

    finally:
        conn.close()

@app.route('/api/orders/my-orders', methods=['GET'])
def get_my_orders():
    try:
        user_id = request.args.get('userId')

        if not user_id:
            return jsonify([])

        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT o.id, o.total_amount, o.status, o.order_time, o.qr_code,
                   GROUP_CONCAT(m.name || ' x' || oi.quantity) AS items_list
            FROM orders o
            LEFT JOIN order_items oi ON o.id = oi.order_id
            LEFT JOIN menu_items m ON oi.menu_item_id = m.id
            WHERE o.user_id = ?
            GROUP BY o.id
            ORDER BY o.id DESC, o.order_time DESC
        """, (user_id,))

        orders = [dict(row) for row in cursor.fetchall()]
        conn.close()

        return jsonify(orders)

    except Exception as e:
        print("ORDER FETCH ERROR:", e)
        return jsonify([])

@app.route('/api/orders/<int:order_id>', methods=['GET'])
def get_order(order_id):
    """Get order details"""
    try:
        conn = get_db()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT o.*, u.name as customer_name,
                   GROUP_CONCAT(m.name || ' x' || oi.quantity, ', ') as items_list
            FROM orders o
            JOIN users u ON o.user_id = u.id
            LEFT JOIN order_items oi ON o.id = oi.order_id
            LEFT JOIN menu_items m ON oi.menu_item_id = m.id
            WHERE o.id = ?
            GROUP BY o.id
        """, (order_id,))
        
        order = cursor.fetchone()
        conn.close()
        
        if not order:
            return jsonify({'message': 'Order not found'}), 404
            
        return jsonify(dict(order)), 200
        
    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}'}), 500

# ==================== STAFF ROUTES ====================

@app.route('/api/staff/orders', methods=['GET'])
def get_all_orders():
    """Get all orders (staff only)"""
    try:
        status_filter = request.args.get('status', 'all')
        
        conn = get_db()
        cursor = conn.cursor()
        
        if status_filter == 'all':
            cursor.execute("""
                SELECT o.*, u.name as customer_name,
                       GROUP_CONCAT(m.name || ' x' || oi.quantity, ', ') as items_list
                FROM orders o
                JOIN users u ON o.user_id = u.id
                LEFT JOIN order_items oi ON o.id = oi.order_id
                LEFT JOIN menu_items m ON oi.menu_item_id = m.id
                WHERE DATE(o.order_time) = DATE('now')
                GROUP BY o.id
                ORDER BY o.order_time DESC
            """)
        else:
            cursor.execute("""
                SELECT o.*, u.name as customer_name,
                       GROUP_CONCAT(m.name || ' x' || oi.quantity, ', ') as items_list
                FROM orders o
                JOIN users u ON o.user_id = u.id
                LEFT JOIN order_items oi ON o.id = oi.order_id
                LEFT JOIN menu_items m ON oi.menu_item_id = m.id
                WHERE DATE(o.order_time) = DATE('now') AND o.status = ?
                GROUP BY o.id
                ORDER BY o.order_time DESC
            """, (status_filter,))
        
        orders = [dict(row) for row in cursor.fetchall()]
        conn.close()
        
        return jsonify(orders), 200
        
    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}'}), 500

@app.route('/api/staff/orders/<int:order_id>', methods=['PUT'])
def update_order_status(order_id):

    try:
        data = request.get_json()

        print("Order ID:", order_id)
        print("Received Status:", data)

        conn = get_db()
        cursor = conn.cursor()
    
        # ðŸ”¥ FIXED UPDATE QUERY
        cursor.execute("""
            UPDATE orders 
            SET status = ?
            WHERE id = ?
        """, (data.get("status"), order_id))

        conn.commit()

        # ðŸ”¥ Check if update worked
        if cursor.rowcount == 0:
            print("âš ï¸ No rows updated!")
        else:
            print("âœ… Order updated successfully!")
            if data.get("status") == "ready":
                ord_row = cursor.execute("SELECT user_id FROM orders WHERE id = ?", (order_id,)).fetchone()
                if ord_row:
                    create_notification(ord_row['user_id'], 'student', 'Order Ready!', f'Your order #{order_id} is ready for pickup!')

        conn.close()

        return jsonify({
            "success": True
        })

    except Exception as e:
        print("âŒ ERROR:", e)
        return jsonify({
            "success": False,
            "error": str(e)
        })
    
@app.route("/api/staff/popular-items")
def popular_items():

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT 
            mi.name AS item_name,
            COALESCE(SUM(oi.quantity),0) AS sold
        FROM order_items oi
        JOIN menu_items mi 
        ON oi.menu_item_id = mi.id
        GROUP BY mi.id
        ORDER BY sold DESC
        LIMIT 5
    """)

    data = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return jsonify(data)

@app.route("/api/staff/sales-by-category")
def sales_by_category():

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT 
            mi.category,
            COALESCE(SUM(oi.quantity),0) AS sold,
            COALESCE(SUM(oi.quantity * oi.price),0) AS revenue
        FROM order_items oi
        JOIN menu_items mi 
        ON oi.menu_item_id = mi.id
        GROUP BY mi.category
    """)

    data = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return jsonify(data)

@app.route("/api/staff/peak-hours")
def peak_hours():

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT 
            strftime('%H', order_time) AS hour,
            COUNT(*) AS orders
        FROM orders
        GROUP BY hour
        ORDER BY orders DESC
        LIMIT 5
    """)

    data = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return jsonify(data)

@app.route("/api/staff/inventory")
def inventory():

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT 
            mi.id,
            mi.name,
            mi.category,
            mi.stock,
            mi.image_url AS image,
            COALESCE(SUM(oi.quantity),0) AS sold_today
        FROM menu_items mi
        LEFT JOIN order_items oi
        ON mi.id = oi.menu_item_id
                   
        LEFT JOIN orders o
        ON oi.order_id = o.id
        AND DATE(o.order_time) = DATE('now')
                   
        GROUP BY mi.id
    """)

    
    rows = cursor.fetchall()

    inventory_data = [
        dict(row) for row in rows
    ]

    conn.close()

    return jsonify(inventory_data)

@app.route('/api/staff/inventory/<int:item_id>', methods=['PUT'])
def update_inventory(item_id):
    """Update or restock inventory (staff-only, JWT-protected)"""
    try:
        auth_header = request.headers.get('Authorization', '')
        if not auth_header.startswith('Bearer '):
            return jsonify({'message': 'Unauthorized: Staff token required'}), 401
        payload = verify_token(auth_header.split(' ', 1)[1].strip())
        if not payload or payload.get('role') != 'staff':
            return jsonify({'message': 'Forbidden: Staff authorization required'}), 403

        data = request.json or {}
        conn = get_db()
        cursor = conn.cursor()

        row = cursor.execute("SELECT stock FROM menu_items WHERE id = ?", (item_id,)).fetchone()
        if not row:
            conn.close()
            return jsonify({'message': 'Item not found'}), 404
        old_stock = int(row['stock'] or 0)

        if 'addStock' in data:
            add_qty = int(data['addStock'])
            if add_qty < 0:
                conn.close()
                return jsonify({'message': 'addStock must be non-negative'}), 400
            new_stock = old_stock + add_qty
            reason = 'restock'
        else:
            new_stock = max(0, int(data.get('stock', old_stock)))
            reason = 'manual_update'

        cursor.execute("UPDATE menu_items SET stock = ? WHERE id = ?", (new_stock, item_id))
        cursor.execute("""
            INSERT INTO inventory_logs (item_id, change_amount, new_stock, reason, staff_id)
            VALUES (?, ?, ?, ?, ?)
        """, (item_id, new_stock - old_stock, new_stock, reason, payload.get('user_id')))

        conn.commit()
        conn.close()

        return jsonify({'message': 'Inventory updated successfully', 'stock': new_stock}), 200

    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}'}), 500


@app.route('/api/orders/<int:order_id>/payment', methods=['POST'])
def update_payment_status(order_id):
    """Update payment status and transaction id for an order"""
    try:
        data = request.json
        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE orders
            SET payment_status = ?, transaction_id = ?
            WHERE id = ?
        """, (data.get('paymentStatus', 'pending'), data.get('transactionId', None), order_id))

        conn.commit()
        conn.close()

        return jsonify({'message': 'Payment updated successfully'}), 200
    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}'}), 500


@app.route('/api/orders/<int:order_id>/payment', methods=['GET'])
def get_payment_status(order_id):
    """Get payment details for an order"""
    try:
        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("SELECT payment_method, payment_status, transaction_id FROM orders WHERE id = ?", (order_id,))
        row = cursor.fetchone()
        conn.close()

        if not row:
            return jsonify({'message': 'Order not found'}), 404

        return jsonify(dict(row)), 200
    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}'}), 500


@app.route('/api/users/<int:user_id>/loyalty', methods=['GET'])
def get_loyalty(user_id):
    try:
        points = get_user_loyalty(user_id)
        return jsonify({'userId': user_id, 'loyaltyPoints': points}), 200
    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}'}), 500


@app.route('/api/users/<int:user_id>/loyalty/redeem', methods=['POST'])
def redeem_loyalty(user_id):
    try:
        data = request.json or {}
        redeem_points = int(data.get('points', 0))
        current_points = get_user_loyalty(user_id)

        if redeem_points <= 0:
            return jsonify({'message': 'Redeem points must be greater than 0'}), 400
        if redeem_points > current_points:
            return jsonify({'message': 'Not enough loyalty points'}), 400

        change_user_loyalty(user_id, -redeem_points)

        return jsonify({'message': 'Points redeemed', 'remainingPoints': current_points - redeem_points}), 200
    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}'}), 500


# ==================== WALLET ROUTES (DEMO-CREDIT LEDGER) ====================

@app.route('/api/wallet/<int:user_id>', methods=['GET'])
def get_wallet(user_id):
    """Get student demo-credit wallet balance and transaction ledger"""
    try:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("INSERT OR IGNORE INTO wallet_accounts (user_id, balance) VALUES (?, 0.0)", (user_id,))
        conn.commit()

        cursor.execute("SELECT balance, updated_at FROM wallet_accounts WHERE user_id = ?", (user_id,))
        account = cursor.fetchone()

        cursor.execute("""
            SELECT id, amount, tx_type, status, description, reference_id, created_at
            FROM wallet_transactions
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT 50
        """, (user_id,))
        transactions = [dict(row) for row in cursor.fetchall()]
        conn.close()

        return jsonify({
            'userId': user_id,
            'balance': float(account['balance']) if account else 0.0,
            'isDemoCredit': True,
            'transactions': transactions
        }), 200
    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}'}), 500


@app.route('/api/wallet/topup', methods=['POST'])
def wallet_topup():
    """Add demo credits to wallet with duplicate-transaction protection"""
    data = request.json or {}
    user_id = data.get('userId') or data.get('user_id')
    amount = float(data.get('amount') or 0)
    reference_id = (data.get('referenceId') or data.get('transactionId') or f'topup_{user_id}_{int(time.time() * 1000)}').strip()

    if not user_id or amount <= 0:
        return jsonify({'message': 'Valid userId and positive amount required'}), 400

    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT id FROM wallet_transactions WHERE reference_id = ?", (reference_id,))
        if cursor.fetchone():
            conn.close()
            return jsonify({'message': 'Duplicate top-up transaction ignored'}), 409

        cursor.execute("INSERT OR IGNORE INTO wallet_accounts (user_id, balance) VALUES (?, 0.0)", (user_id,))
        cursor.execute(
            "UPDATE wallet_accounts SET balance = balance + ?, updated_at = CURRENT_TIMESTAMP WHERE user_id = ?",
            (amount, user_id)
        )
        cursor.execute("""
            INSERT INTO wallet_transactions (user_id, amount, tx_type, status, description, reference_id)
            VALUES (?, ?, 'credit', 'success', ?, ?)
        """, (user_id, amount, 'Added demo credits to wallet', reference_id))
        conn.commit()

        cursor.execute("SELECT balance FROM wallet_accounts WHERE user_id = ?", (user_id,))
        new_balance = float(cursor.fetchone()['balance'])
        conn.close()
        return jsonify({'message': 'Demo credits added successfully', 'balance': new_balance, 'referenceId': reference_id}), 200
    except Exception as e:
        conn.rollback()
        conn.close()
        return jsonify({'message': f'Error: {str(e)}'}), 500


@app.route('/api/wallet/refund', methods=['POST'])
def wallet_refund():
    """Safely refund an amount to student wallet (idempotent by reference_id)"""
    data = request.json or {}
    user_id = data.get('userId') or data.get('user_id')
    amount = float(data.get('amount') or 0)
    order_id = data.get('orderId') or data.get('order_id')
    reference_id = (data.get('referenceId') or f'refund_order_{order_id}').strip()

    if not user_id or amount <= 0:
        return jsonify({'message': 'Valid userId and positive amount required'}), 400

    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT id FROM wallet_transactions WHERE reference_id = ?", (reference_id,))
        if cursor.fetchone():
            conn.close()
            return jsonify({'message': 'Refund already processed'}), 409

        cursor.execute("INSERT OR IGNORE INTO wallet_accounts (user_id, balance) VALUES (?, 0.0)", (user_id,))
        cursor.execute(
            "UPDATE wallet_accounts SET balance = balance + ?, updated_at = CURRENT_TIMESTAMP WHERE user_id = ?",
            (amount, user_id)
        )
        cursor.execute("""
            INSERT INTO wallet_transactions (user_id, amount, tx_type, status, description, reference_id)
            VALUES (?, ?, 'refund', 'success', ?, ?)
        """, (user_id, amount, f'Refund for Order #{order_id}' if order_id else 'Wallet refund', reference_id))
        conn.commit()

        cursor.execute("SELECT balance FROM wallet_accounts WHERE user_id = ?", (user_id,))
        new_balance = float(cursor.fetchone()['balance'])
        conn.close()
        return jsonify({'message': 'Refund processed', 'balance': new_balance}), 200
    except Exception as e:
        conn.rollback()
        conn.close()
        return jsonify({'message': f'Error: {str(e)}'}), 500


@app.route('/api/razorpay/order', methods=['POST'])
def create_razorpay_order():
    """Create a Razorpay order on the backend and record it in payment_transactions"""
    data = request.json or {}
    amount = float(data.get('amount', 0))
    canteen_order_id = data.get('orderId')
    user_id = data.get('userId')

    if amount <= 0:
        return jsonify({'message': 'Invalid amount'}), 400

    if not razorpay_client:
        return jsonify({
            'message': 'Razorpay Test Mode keys not configured. Set RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET environment variables.'
        }), 503

    try:
        razorpay_order = razorpay_client.order.create({
            'amount': int(round(amount * 100)),
            'currency': 'INR',
            'receipt': f'order_{canteen_order_id or random.randint(1000, 9999)}',
            'payment_capture': 1
        })

        conn = get_db()
        conn.execute("""
            INSERT OR IGNORE INTO payment_transactions (
                order_id, user_id, razorpay_order_id, amount, currency, status, method
            ) VALUES (?, ?, ?, ?, ?, 'created', 'razorpay')
        """, (canteen_order_id, user_id, razorpay_order['id'], amount, razorpay_order.get('currency', 'INR')))
        conn.commit()
        conn.close()

        return jsonify({
            'id': razorpay_order['id'],
            'amount': razorpay_order['amount'],
            'currency': razorpay_order['currency'],
            'status': razorpay_order['status'],
            'key_id': RAZORPAY_KEY_ID
        }), 200
    except Exception as e:
        return jsonify({'message': f'Razorpay error: {e}'}), 500


@app.route('/api/razorpay/verify', methods=['POST'])
def verify_razorpay_payment():
    """Verify Razorpay payment signature on the backend and update order status"""
    import hmac

    data = request.json or {}
    rp_order_id = data.get('razorpay_order_id')
    rp_payment_id = data.get('razorpay_payment_id')
    rp_signature = data.get('razorpay_signature')
    canteen_order_id = data.get('orderId')

    if not (rp_order_id and rp_payment_id and rp_signature):
        return jsonify({'message': 'Missing Razorpay payment verification fields'}), 400

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, status FROM payment_transactions WHERE razorpay_payment_id = ?", (rp_payment_id,))
    existing = cursor.fetchone()
    if existing and existing['status'] == 'paid':
        conn.close()
        return jsonify({'message': 'Payment already verified', 'duplicate': True}), 200

    # Verify signature
    try:
        if razorpay_client:
            razorpay_client.utility.verify_payment_signature({
                'razorpay_order_id': rp_order_id,
                'razorpay_payment_id': rp_payment_id,
                'razorpay_signature': rp_signature
            })
        else:
            generated = hmac.new(
                RAZORPAY_KEY_SECRET.encode(),
                f"{rp_order_id}|{rp_payment_id}".encode(),
                hashlib.sha256
            ).hexdigest()
            if not hmac.compare_digest(generated, rp_signature):
                raise ValueError("Invalid signature")
    except Exception as e:
        cursor.execute("""
            UPDATE payment_transactions
            SET status = 'failed', updated_at = CURRENT_TIMESTAMP
            WHERE razorpay_order_id = ?
        """, (rp_order_id,))
        conn.commit()
        conn.close()
        return jsonify({'message': f'Signature verification failed: {e}'}), 400

    cursor.execute("""
        UPDATE payment_transactions
        SET razorpay_payment_id = ?, razorpay_signature = ?, status = 'paid', updated_at = CURRENT_TIMESTAMP
        WHERE razorpay_order_id = ?
    """, (rp_payment_id, rp_signature, rp_order_id))

    if canteen_order_id:
        cursor.execute("""
            UPDATE orders
            SET payment_status = 'success', transaction_id = ?
            WHERE id = ?
        """, (rp_payment_id, canteen_order_id))

    conn.commit()
    conn.close()
    return jsonify({'message': 'Payment verified successfully', 'payment_id': rp_payment_id}), 200


@app.route('/api/razorpay/webhook', methods=['POST'])
def razorpay_webhook():
    """Verify Razorpay webhook signature and handle payment.captured / payment.failed"""
    import hmac

    webhook_secret = RAZORPAY_WEBHOOK_SECRET or RAZORPAY_KEY_SECRET
    signature = request.headers.get('X-Razorpay-Signature', '')
    raw_body = request.get_data()

    if not webhook_secret or not signature:
        return jsonify({'message': 'Webhook secret or signature missing'}), 400

    expected = hmac.new(webhook_secret.encode(), raw_body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        return jsonify({'message': 'Invalid webhook signature'}), 400

    payload = request.get_json(silent=True) or {}
    event = payload.get('event')
    payment_entity = payload.get('payload', {}).get('payment', {}).get('entity', {})
    rp_order_id = payment_entity.get('order_id')
    rp_payment_id = payment_entity.get('id')

    if rp_order_id:
        conn = get_db()
        cursor = conn.cursor()
        new_status = 'paid' if event == 'payment.captured' else ('failed' if event == 'payment.failed' else 'pending')
        cursor.execute("""
            UPDATE payment_transactions
            SET razorpay_payment_id = COALESCE(razorpay_payment_id, ?), status = ?, updated_at = CURRENT_TIMESTAMP
            WHERE razorpay_order_id = ? AND status != 'paid'
        """, (rp_payment_id, new_status, rp_order_id))
        conn.commit()
        conn.close()

    return jsonify({'status': 'ok'}), 200


@app.route('/api/staff/verify-qr', methods=['POST'])
def verify_qr():
    """Verify order by QR code or Order ID (staff-only, JWT-protected, single-use)"""
    try:
        auth_header = request.headers.get('Authorization', '')
        if not auth_header.startswith('Bearer '):
            return jsonify({'message': 'Unauthorized: Missing or invalid token'}), 401

        token = auth_header.split(' ', 1)[1].strip()
        payload = verify_token(token)
        if not payload or payload.get('role') != 'staff':
            return jsonify({'message': 'Forbidden: Staff authorization required'}), 403

        staff_id = payload.get('user_id')
        data = request.json or {}
        raw_input = (data.get('qr_code') or data.get('qr') or '').strip()

        if not raw_input:
            return jsonify({'message': 'QR code or Order ID is required'}), 400

        conn = get_db()
        cursor = conn.cursor()

        # Support both QR code string and manual Order ID (e.g., "12" or "#12")
        clean_id = raw_input.lstrip('#')
        if clean_id.isdigit():
            cursor.execute("SELECT * FROM orders WHERE qr_code = ? OR id = ?", (raw_input, int(clean_id)))
        else:
            cursor.execute("SELECT * FROM orders WHERE qr_code = ?", (raw_input,))

        order = cursor.fetchone()
        if not order:
            conn.close()
            return jsonify({'message': 'Invalid QR code or Order ID: Order not found'}), 404

        if order['qr_verified'] == 1 or order['status'] == 'completed':
            conn.close()
            return jsonify({'message': f'QR code already used (Order #{order["id"]} already completed)'}), 409

        cursor.execute("""
            UPDATE orders
            SET qr_verified = 1, verified_by = ?, verified_at = CURRENT_TIMESTAMP, status = 'completed'
            WHERE id = ?
        """, (staff_id, order['id']))

        conn.commit()

        cursor.execute("SELECT o.*, u.name as customer_name FROM orders o JOIN users u ON o.user_id = u.id WHERE o.id = ?", (order['id'],))
        updated = dict(cursor.fetchone())
        conn.close()

        try:
            record_order_history(updated['id'])
        except Exception:
            pass

        create_notification(updated['user_id'], 'student', 'Order Completed', f'Order #{updated["id"]} was completed via QR scan.')
        create_notification(None, 'staff', 'Order Completed', f'Order #{updated["id"]} was completed by staff.')

        return jsonify({'message': 'QR verified', 'order': updated}), 200
    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}'}), 500

@app.route('/api/staff/analytics', methods=['GET'])
def get_analytics():
    """Get analytics data (staff only)"""
    try:
        conn = get_db()
        cursor = conn.cursor()
        
        # Today's stats
        cursor.execute("""
            SELECT 
                COUNT(*) as total_orders,
                SUM(total_amount) as total_revenue,
                COUNT(CASE WHEN status IN ('pending', 'preparing') THEN 1 END) as pending_orders
            FROM orders
            WHERE DATE(order_time) = DATE('now')
        """)
        stats = dict(cursor.fetchone())
        
        # Low stock items
        cursor.execute("""
            SELECT COUNT(*) as low_stock_count
            FROM menu_items
            WHERE stock < 20
        """)
        stats['low_stock_count'] = cursor.fetchone()['low_stock_count']
        
        # Popular items - top 5 most ordered items
        cursor.execute("""
            SELECT m.id, m.name, COUNT(oi.id) as order_count, SUM(oi.quantity) as total_qty
            FROM menu_items m
            LEFT JOIN order_items oi ON m.id = oi.menu_item_id
            GROUP BY m.id, m.name
            ORDER BY total_qty DESC
            LIMIT 5
        """)
        popular = [dict(row) for row in cursor.fetchall()]
        
        conn.close()
        
        return jsonify({
            'stats': stats,
            'popular_items': popular
        }), 200
        
    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}'}), 500

@app.route('/api/staff/daily-sales', methods=['GET'])
def get_daily_sales():
    """Get daily sales report"""
    try:
        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT 
                m.category,
                COALESCE(SUM(oi.quantity),0) as total_sold,
                COALESCE(SUM(oi.quantity * oi.price),0) as revenue
            FROM order_items oi
            JOIN menu_items m 
                ON oi.menu_item_id = m.id
            JOIN orders o 
                ON oi.order_id = o.id
            WHERE DATE(o.order_time) = DATE('now')
            GROUP BY m.category
            ORDER BY revenue DESC
        """)

        rows = cursor.fetchall()
        conn.close()

        sales = []

        for row in rows:
            sales.append({
                "category": row["category"],
                "sold": row["total_sold"] or 0,
                "revenue": row["revenue"] or 0
            })

        return jsonify(sales), 200

    except Exception as e:
        return jsonify({'message': str(e)}), 500


# ==================== NOTIFICATIONS ROUTES ====================

@app.route('/api/notifications', methods=['GET'])
def get_notifications():
    user_id = request.args.get('userId')
    role = request.args.get('role')

    try:
        conn = get_db()
        cursor = conn.cursor()

        if user_id:
            cursor.execute("SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC", (user_id,))
        elif role:
            cursor.execute("SELECT * FROM notifications WHERE role = ? ORDER BY created_at DESC", (role,))
        else:
            cursor.execute("SELECT * FROM notifications ORDER BY created_at DESC")

        notifications = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return jsonify(notifications), 200

    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}'}), 500


@app.route('/api/notifications', methods=['POST'])
def add_notification():
    data = request.json
    try:
        user_id = data.get('userId')
        role = data.get('role')
        title = data.get('title')
        message = data.get('message')

        if not title or not message:
            return jsonify({'message': 'Title and message are required'}), 400

        create_notification(user_id, role, title, message)
        return jsonify({'message': 'Notification created'}), 201

    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}'}), 500


@app.route('/api/notifications/<int:notification_id>/read', methods=['PUT'])
def mark_notification_read(notification_id):
    try:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("UPDATE notifications SET is_read = 1 WHERE id = ?", (notification_id,))
        conn.commit()
        conn.close()
        return jsonify({'message': 'Notification marked read'}), 200

    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}'}), 500


# ==================== PREDICTION ROUTES ====================

_predictor = None

def get_predictor():
    global _predictor
    if _predictor is None:
        _predictor = CrowdPredictor(app.config['DATABASE'])
    return _predictor

@app.route('/api/prediction', methods=['GET'])
def get_prediction():
    """Get real-time crowd monitoring and ML workload prediction"""
    try:
        return jsonify(get_predictor().predict()), 200
    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}'}), 500

@app.route('/api/ml/retrain', methods=['POST'])
def retrain_ml_model():
    """Retrain RandomForestRegressor on real database order history"""
    try:
        result = get_predictor().train_model()
        return jsonify(result), 200
    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}'}), 500

@app.route('/api/staff/crowd-analytics', methods=['GET'])
def get_staff_crowd_analytics():
    """Detailed crowd analytics for staff dashboard"""
    try:
        prediction = get_predictor().predict()
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT predicted_at, model_type, crowd_level, predicted_15m, predicted_30m, predicted_60m, estimated_wait_mins, active_orders
            FROM prediction_history
            ORDER BY id DESC
            LIMIT 10
        """)
        recent_predictions = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return jsonify({
            'live': prediction,
            'recent_predictions': recent_predictions
        }), 200
    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}'}), 500


@app.route('/add-ready-time-column')
def add_ready_time_column():

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
    ALTER TABLE orders 
    ADD COLUMN ready_time DATETIME
    """)

    conn.commit()
    conn.close()

    return "ready_time column added!"

# ==================== HEALTH CHECK ====================

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'message': 'Smart Canteen API is running',
        'timestamp': datetime.datetime.now().isoformat()
    }), 200

@app.route('/', methods=['GET'])
def home():
    """Home route"""
    return jsonify({
        'message': 'Smart Canteen API',
        'version': '1.0.0',
        'endpoints': {
            'auth': ['/api/register', '/api/login'],
            'menu': ['/api/menu'],
            'orders': ['/api/orders', '/api/orders/my-orders'],
            'staff': ['/api/staff/orders', '/api/staff/inventory', '/api/staff/analytics'],
            'prediction': ['/api/prediction']
        }
    }), 200

# Error handlers
@app.errorhandler(404)
def not_found(error):
    return jsonify({'message': 'Endpoint not found'}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({'message': 'Internal server error'}), 500

@app.route('/api/crowd-prediction', methods=['GET'])
def crowd_prediction():
    """Get crowd prediction data (alias for /api/prediction)"""
    try:
        return jsonify(get_predictor().predict()), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    # Initialize database if not exists
    if not os.path.exists(app.config['DATABASE']):
        print("Initializing database...")
        init_db()
        print("Database initialized!")
    # Run migrations to ensure new columns exist (safe ALTERs)
    try:
        migrate_db()
        print("Database migrations applied (if any).")
    except Exception:
        print("Database migration check failed, continuing...")
    
    print("\n" + "="*50)
    print("ðŸ½ï¸  Smart Canteen API Server")
    print("="*50)
    print(f"Server running on: http://localhost:5000")
    print(f"Database: {app.config['DATABASE']}")
    print("Press Ctrl+C to stop the server")
    print("="*50 + "\n")
    
app.run(
    debug=False,
    host='0.0.0.0',
    port=int(os.environ.get("PORT", 5000))
)