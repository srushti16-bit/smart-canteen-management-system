# Smart Canteen - AI Coding Instructions

## Project Overview

**Smart Canteen** is a full-stack college canteen ordering system with AI-powered crowd prediction. It enables students to browse menus, place orders, and receive predictions about wait times and order status updates.

**Architecture:**
- **Backend:** Flask API (`backend/app.py`) - monolithic design with SQLite database
- **Frontend:** Vanilla JavaScript + HTML/CSS (`frontend/`) - student and staff dashboards
- **Data:** SQLite database (`database/canteen.db`) initialized from `schema.sql`
- **ML:** Crowd prediction using historical order data patterns (hour + day_of_week)

## Getting Started

### Setup & Running

```bash
# Install dependencies
cd backend
pip install -r requirements.txt

# Run server (auto-initializes database on first run)
python app.py
# Server runs on http://localhost:5000 with CORS enabled

# Frontend is static - open frontend/index.html or student-dashboard.html directly
```

### Database

- SQLite database auto-initializes from `database/schema.sql` on first server startup
- Pre-seeded with 6 menu items (see schema.sql INSERT statements)
- Key tables: `users`, `menu_items`, `orders`, `order_items`, `order_history` (for ML predictions)

## Architecture Patterns

### Authentication & Authorization

- **Method:** JWT tokens (7-day expiry) created in `create_token()`, verified in `verify_token()`
- **Password:** MD5 hashed (NOT bcrypt - security note for production)
- **Roles:** `student` or `staff` - included in JWT payload for access control
- **No middleware:** Routes currently do NOT enforce token validation - add `@require_auth` decorator if implementing
- **Example:** `/api/staff/` routes should check `role == 'staff'` (not yet implemented)

### Database Patterns

- **Connection pattern:** Each route calls `get_db()` → obtains cursor → executes query → closes conn
- **Row factory:** `sqlite3.Row` enables dict-like access: `row['column_name']`
- **Foreign keys:** Relationships in schema but NOT enforced in code - manual joins required
- **Example:** Order details join users + order_items + menu_items (see `get_order()`)

### API Response Structure

All endpoints return JSON:
```python
# Success: Status code + data
jsonify(data), 200

# Error: Status code + message dict
jsonify({'message': 'Error details'}), 500
```

## Key Components

### Routes by Domain

| Route | Handler | Purpose |
|-------|---------|---------|
| `/api/register`, `/api/login` | Auth routes | User account management |
| `/api/menu`, `/api/menu/<id>` | Menu routes | List available items |
| `/api/orders` (POST) | `place_order()` | Create new order + deduct stock |
| `/api/orders/my-orders` (GET) | `get_my_orders()` | User's order history |
| `/api/staff/orders` (GET/PUT) | Staff routes | View all orders, update status |
| `/api/staff/inventory/<id>` (PUT) | `update_inventory()` | Restock items |
| `/api/staff/analytics` (GET) | `get_analytics()` | Dashboard stats |
| `/api/prediction` (GET) | `get_prediction()` | Crowd level + wait time |

### Order Lifecycle

1. Student places order → `place_order()` creates order + order_items, **decrements stock**
2. Order starts in `status='preparing'`
3. Staff updates status → `pending` → `preparing` → `ready` → `completed`
4. QR code generated (8-char alphanumeric) for reference

### Crowd Prediction Logic

Location: `get_prediction()` endpoint

**Algorithm:** Looks up `order_history` table for avg order count at current hour + day of week
```python
# Inputs: current hour + day_of_week
# If avg_orders > 40 → High crowd (10-15 min wait)
# If avg_orders > 20 → Medium crowd (5-8 min wait)
# Else → Low crowd (2-4 min wait)

# Hardcoded peak times: 12-2 PM (lunch), 5-7 PM (evening)
```

**Note:** `order_history` table is populated manually - NO automatic recording of orders to order_history yet (implement via order completion webhook)

## Development Conventions

### File Organization

- **Single file backend:** All routes in `backend/app.py` - consider splitting into `routes/*.py` if scaling
- **Route modules skeleton:** `routes/{auth,menu,orders,staff}.py` exist but are EMPTY - intended for refactoring
- **Frontend:** Separate dashboards for students (`student-dashboard.html` + `student.js`) and staff (`staff-dashboard.html` + `staff.js`)
- **ML module:** `backend/ml/prediction.py` is empty - future ML model implementation

### Common Tasks

**Adding a new endpoint:**
1. Create route function in `app.py` with `@app.route()` decorator
2. Return `jsonify(data), status_code`
3. Wrap in try/except → return error message on failure
4. Test via `/api/health` first to verify server running

**Querying orders with items:**
```python
# Pattern: Use GROUP_CONCAT for related items
cursor.execute("""
    SELECT o.*, u.name as customer_name,
           GROUP_CONCAT(m.name || ' x' || oi.quantity, ', ') as items_list
    FROM orders o
    JOIN users u ON o.user_id = u.id
    LEFT JOIN order_items oi ON o.id = oi.order_id
    LEFT JOIN menu_items m ON oi.menu_item_id = m.id
    WHERE <condition>
    GROUP BY o.id
""")
```

**Filtering by date:**
```python
# SQLite date functions
WHERE DATE(o.order_time) = DATE('now')  # Today only
WHERE DATE(o.order_time) >= DATE('now', '-7 days')  # Past 7 days
```

### Current Limitations & TODOs

- ⚠️ **No authentication enforcement:** Routes don't validate JWT tokens from frontend
- ⚠️ **No role-based access control:** Staff endpoints accessible without role check
- ⚠️ **MD5 password hashing:** Replace with bcrypt in production
- ⚠️ **Missing completed_at column:** Schema references it but not created (line 347 in app.py)
- ⚠️ **Hardcoded SECRET_KEY:** Change for production
- ⚠️ **No input validation:** Requests not sanitized - add validation before production
- ⚠️ **No email verification:** Users can register with fake emails
- ⚠️ **Prediction logic incomplete:** `order_history` table not auto-populated
- ⚠️ **Popular items query broken:** `/api/staff/analytics` queries `popular_items` view that doesn't exist

## Dependencies & Versions

- Flask 2.3.3, Flask-CORS 4.0.0 (Web framework)
- PyJWT 2.8.0 (Authentication)
- scikit-learn, pandas, numpy (Future ML predictions)
- SQLite3 (Built-in, no separate installation)

## Testing Tips

- Start server: `python backend/app.py` (creates `database/canteen.db` automatically)
- Health check: `GET http://localhost:5000/api/health`
- Register user: `POST /api/register` with JSON: `{"name":"Test","email":"test@example.com","password":"pass","phone":"1234567890","role":"student"}`
- Get menu: `GET /api/menu`
- Place order: `POST /api/orders` with user_id, items array, total_amount

## Frontend Architecture

### File Structure

- **Entry point:** `index.html` - landing page with auth links
- **Auth pages:** `login.html`, `register.html` - form-based authentication with MD5 client-side hashing
- **Student UI:** `student-dashboard.html` + `student.js` - menu browsing, order placement, order tracking
- **Staff UI:** `staff-dashboard.html` + `staff.js` - order management, inventory control, analytics view
- **API wrapper:** `frontend/api.js` (currently **empty** - should contain centralized fetch functions)
- **Styling:** `style.css` (shared styles), `css/` folder (component-specific styles)
- **Assets:** `images/` folder for menu item and UI graphics

### Frontend State Management Pattern

Frontend uses **localStorage for persistence**:
```javascript
// Store after login
localStorage.setItem('token', response.token);
localStorage.setItem('user', JSON.stringify(response.user));

// Retrieve on page load
const user = JSON.parse(localStorage.getItem('user'));
const token = localStorage.getItem('token');

// Clear on logout
localStorage.clear();
```

**Note:** Token is included in requests as `Authorization: Bearer <token>` header, but backend doesn't validate it currently.

### Common API Call Pattern (Vanilla JS)

```javascript
// With error handling - use this template
async function fetchAPI(endpoint, options = {}) {
    const token = localStorage.getItem('token');
    const headers = {
        'Content-Type': 'application/json',
        ...(token && { 'Authorization': `Bearer ${token}` })
    };
    
    try {
        const response = await fetch(`http://localhost:5000/api${endpoint}`, {
            ...options,
            headers: { ...headers, ...options.headers }
        });
        
        if (!response.ok) {
            throw new Error(`API error: ${response.status}`);
        }
        
        return await response.json();
    } catch (error) {
        console.error('API call failed:', error);
        throw error;
    }
}

// Usage in student.js
const menu = await fetchAPI('/menu');
const orders = await fetchAPI('/orders/my-orders?userId=' + userId);
```

### Authentication Flow

1. **Register:** `register.html` → POST `/api/register` → redirects to `login.html`
2. **Login:** `login.html` → POST `/api/login` → receives JWT token + user object
3. **Storage:** Token & user stored in localStorage
4. **Dashboard:** Student/staff page loads, checks localStorage for token
5. **Logout:** Clear localStorage, redirect to login

**Important:** Frontend hashes passwords with MD5 before sending (matches backend):
```javascript
function md5Hash(str) {
    // MD5 implementation in frontend JS
    return CryptoJS.MD5(str).toString();
}
```

### UI Components & Selectors

Common patterns in HTML files:
- **Menu display:** `.menu-grid` container with `.menu-item` cards
- **Order tracking:** `.order-list` with order status badges (`.badge-pending`, `.badge-ready`)
- **Modal forms:** `.modal` overlay with form inside
- **Prediction widget:** `.prediction-card` showing crowd level + wait time
- **Alerts:** `.alert`, `.alert-success`, `.alert-error` for notifications

### Frontend Limitations

- ⚠️ **No API wrapper module:** `api.js` is empty - creates duplicate fetch code in student.js, staff.js
- ⚠️ **Token not validated:** Backend accepts all requests even without valid JWT
- ⚠️ **No auto-token refresh:** 7-day token expiry not handled gracefully
- ⚠️ **MD5 in browser:** Password hashed client-side (insecure over HTTP, use HTTPS in production)
- ⚠️ **No real-time updates:** Order status updates require manual page refresh
- ⚠️ **Hardcoded API URL:** `http://localhost:5000` in JS files - not configurable

## Common Development Tasks

### Adding a New Endpoint

**Backend (`app.py`):**
```python
@app.route('/api/new-endpoint', methods=['GET'])
def new_endpoint():
    try:
        data = request.json  # or request.args for GET params
        conn = get_db()
        cursor = conn.cursor()
        
        # Query logic here
        cursor.execute("SELECT * FROM table WHERE condition = ?", (data['param'],))
        result = [dict(row) for row in cursor.fetchall()]
        
        conn.close()
        return jsonify(result), 200
    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}'}), 500
```

**Frontend (`student.js` or similar):**
```javascript
// Add to your JS file
const data = await fetch('http://localhost:5000/api/new-endpoint', {
    method: 'GET',
    headers: {
        'Authorization': `Bearer ${localStorage.getItem('token')}`
    }
}).then(r => r.json());
```

### Implementing Authentication Middleware

Current routes don't enforce auth. Add this decorator to `app.py`:
```python
from functools import wraps

def require_auth(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        token = request.headers.get('Authorization', '').replace('Bearer ', '')
        if not token or not verify_token(token):
            return jsonify({'message': 'Unauthorized'}), 401
        return f(*args, **kwargs)
    return decorated_function

# Usage
@app.route('/api/staff/orders', methods=['GET'])
@require_auth
def get_all_orders():
    # Now protected
    ...
```

### Debugging & Testing Workflow

1. **Start backend:** `cd backend && python app.py`
   - Check server runs on `http://localhost:5000`
   - Verify database created: `ls database/canteen.db`

2. **Test API:** Use curl or Postman
   ```bash
   # Health check
   curl http://localhost:5000/api/health
   
   # Register user
   curl -X POST http://localhost:5000/api/register \
     -H "Content-Type: application/json" \
     -d '{"name":"Test","email":"test@example.com","password":"pass","phone":"1234567890","role":"student"}'
   
   # Get menu
   curl http://localhost:5000/api/menu
   ```

3. **Frontend testing:** Open `frontend/index.html` or `frontend/login.html` directly in browser
   - Check browser console for errors (F12 → Console tab)
   - Verify localStorage has token after login (F12 → Application → Storage → Local Storage)
   - Check Network tab for failed API calls

### Fixing Common Issues

**Issue: CORS errors when frontend calls backend**
- ✅ **Cause:** Backend has `CORS(app)` enabled in `app.py` line 16
- ✅ **Already fixed** - just ensure server is running

**Issue: "Database locked" error**
- ✅ **Cause:** Multiple Python processes accessing database
- ✅ **Fix:** Kill existing `python app.py` process, restart server
- Terminal: `Get-Process python | Stop-Process`

**Issue: Login works but dashboard shows "not authenticated"**
- ✅ **Cause:** Frontend checks `localStorage.getItem('token')` which might be null
- ✅ **Fix:** Verify login response includes `token` field from backend
- ✅ **Check:** Browser console → Network tab → login request response

**Issue: Order stock goes negative**
- ✅ **Cause:** Multiple orders placed simultaneously without stock check
- ✅ **Fix:** Add stock validation in `place_order()` before decrementing:
```python
cursor.execute("SELECT stock FROM menu_items WHERE id = ?", (item_id,))
if cursor.fetchone()['stock'] < quantity:
    return jsonify({'message': 'Insufficient stock'}), 400
```

**Issue: `/api/staff/analytics` returns 500 error**
- ✅ **Cause:** Queries `popular_items` VIEW that doesn't exist in schema
- ✅ **Fix:** Replace query with direct SELECT or create the view in schema.sql

## Refactoring Roadmap

### Phase 1: Modularize Backend (In Progress)

Route skeleton files exist but are empty:
- `backend/routes/auth.py` - move auth endpoints here
- `backend/routes/menu.py` - move menu endpoints here
- `backend/routes/orders.py` - move order endpoints here
- `backend/routes/staff.py` - move staff endpoints here

Example refactoring:
```python
# In backend/routes/auth.py
from flask import Blueprint, request, jsonify

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/register', methods=['POST'])
def register():
    # Move /api/register logic here
    ...

# In backend/app.py
from routes.auth import auth_bp
app.register_blueprint(auth_bp, url_prefix='/api')
```

### Phase 2: Centralize Frontend API Calls

Populate `frontend/api.js`:
```javascript
// frontend/api.js
const API_URL = 'http://localhost:5000/api';

export async function registerUser(userData) {
    return fetch(`${API_URL}/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(userData)
    }).then(r => r.json());
}

// Export all API functions - import in student.js, staff.js
```

### Phase 3: Implement ML Predictions

Populate `backend/ml/prediction.py` with actual ML model:
```python
# backend/ml/prediction.py
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

class CrowdPredictor:
    def __init__(self):
        self.model = RandomForestRegressor()
    
    def predict(self, hour, day_of_week):
        # Train on order_history, predict wait time
        ...
```

## Dependencies & Versions

- Flask 2.3.3, Flask-CORS 4.0.0 (Web framework)
- PyJWT 2.8.0 (Authentication)
- scikit-learn, pandas, numpy (Future ML predictions)
- SQLite3 (Built-in, no separate installation)
