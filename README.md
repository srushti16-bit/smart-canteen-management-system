# Smart Canteen - Tokenless Food Ordering System

A full-stack web application for college canteen management with AI-powered crowd prediction, real-time order tracking, and inventory management.

## 📋 Project Overview

**Smart Canteen** enables students to:
- Browse menu items with live stock status
- Place orders and track status in real-time
- View AI-based crowd predictions and wait times

**Staff can:**
- View all orders and update status
- Manage inventory and stock levels
- Access analytics dashboard with revenue and popular items

## 🏗️ Architecture

```
Backend:        Flask REST API (Python)
Frontend:       Vanilla JavaScript + HTML/CSS
Database:       SQLite3
Authentication: JWT (7-day expiry)
```

### Directory Structure
```
tokenless_canteen/
├── backend/
│   ├── app.py              # Main Flask application (all routes)
│   ├── requirements.txt    # Python dependencies
│   ├── routes/             # (Future: modularized endpoints)
│   ├── ml/                 # (Future: ML prediction models)
│   └── scripts/
│       └── auto_login.py   # Helper to auto-register/login
├── frontend/
│   ├── index.html          # Landing page
│   ├── login.html          # Login page (with demo mode)
│   ├── register.html       # Registration page
│   ├── student-dashboard.html
│   ├── staff-dashboard.html
│   ├── student.js          # Student UI logic
│   ├── staff.js            # Staff UI logic
│   ├── style.css           # Global styles
│   └── css/                # Component-specific styles
├── database/
│   ├── schema.sql          # Database schema & seed data
│   └── canteen.db          # SQLite database (auto-created)
└── .github/
    └── copilot-instructions.md  # AI agent guidelines
```

---

## 🚀 Quick Start

### Prerequisites
- **Python 3.8+** (with pip)
- **Any modern browser** (Chrome, Firefox, Edge)

### Installation & Running

#### 1. Install Backend Dependencies
```bash
cd backend
pip install -r requirements.txt
```

#### 2. Start the Backend Server
```bash
python app.py
```

**Expected output:**
```
==================================================
🍽️  Smart Canteen API Server
==================================================
Server running on: http://localhost:5000
Database: .../database/canteen.db
Press Ctrl+C to stop the server
==================================================
```

The database auto-initializes on first run from `database/schema.sql`.

#### 3. Open Frontend in Browser
- Navigate to: `c:\Users\patil\tokenless_canteen\frontend\`
- Open `index.html` directly in your browser
- Or use: `file:///c:/Users/patil/tokenless_canteen/frontend/index.html`

#### 4. Login with Demo Credentials
**Student:**
- Email: `student@test.com`
- Password: `123456`

**Staff:**
- Email: `staff@test.com`
- Password: `123456`

---

## 🧪 Testing

### Option A: Register & Login via Frontend
1. Open `register.html` → Fill form and register
2. Open `login.html` → Login with registered credentials
3. You'll be taken to the dashboard (student or staff based on role)

### Option B: Quick Demo Login (if backend not running)
- The frontend includes fallback **demo mode**
- Use the credentials above to instant-login without backend
- Perfect for quick testing!

### Option C: API Testing via PowerShell
```powershell
# Health check
Invoke-RestMethod -Uri http://localhost:5000/api/health

# Get menu
Invoke-RestMethod -Uri http://localhost:5000/api/menu

# Register user
$body = @{
    name='Test'
    email='test@example.com'
    password='pass'
    phone='1234567890'
    role='student'
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://localhost:5000/api/register `
  -ContentType 'application/json' -Body $body
```

### Demo: Place order, simulate payment, verify QR (PowerShell)
Run these steps to exercise the full flow (register/login, place order, simulate payment, verify QR):

```powershell
# Login (or register then login)
# $student = Invoke-RestMethod -Method Post -Uri "http://localhost:5000/api/login" -Body (@{ email='student_demo@example.com'; password='demo123' } | ConvertTo-Json) -ContentType 'application/json'

# Place order (replace token with actual login token)
# $order = Invoke-RestMethod -Method Post -Uri "http://localhost:5000/api/orders" -Headers @{ Authorization = "Bearer $($student.token)" } -Body (@{ userId=$student.user.id; items=@(@{ id=1; quantity=1; price=60 }); totalAmount=60; paymentMethod='card' } | ConvertTo-Json) -ContentType 'application/json'

# Simulate payment success
# Invoke-RestMethod -Method Post -Uri "http://localhost:5000/api/orders/$($order.id)/payment" -Body (@{ paymentStatus='success'; transactionId='TX-DEMO-001' } | ConvertTo-Json) -ContentType 'application/json' -Headers @{ Authorization = "Bearer $($student.token)" }

# Staff: login and verify QR (replace staff token and order QR)
# $staff = Invoke-RestMethod -Method Post -Uri "http://localhost:5000/api/login" -Body (@{ email='staff_demo@example.com'; password='demo123' } | ConvertTo-Json) -ContentType 'application/json'
# Invoke-RestMethod -Method Post -Uri "http://localhost:5000/api/staff/verify-qr" -Headers @{ Authorization = "Bearer $($staff.token)" } -Body (@{ qr_code = $order.qr_code; staffId = $staff.user.id } | ConvertTo-Json) -ContentType 'application/json'
```

### Automated E2E Test Script (PowerShell)

A complete end-to-end test is provided in `scripts/e2e.ps1` that automates:
1. Register/login student
2. Place order with payment method
3. Simulate payment transaction
4. Register/login staff
5. Verify QR code and complete order

**Run the E2E test:**
```powershell
# From the project root (or backend directory)
& '.\scripts\e2e.ps1'

# Expected output: JSON with student_id, order_id, qr_code, payment_message, verify_message
```

**Sample output:**
```json
{
    "student_id":  21,
    "order_id":  4,
    "qr_code":  "DOB7ZLIM",
    "payment_message":  "Payment updated successfully",
    "verify_message":  "QR verified"
}
```

This script validates the complete order lifecycle including payments and QR verification.

---

## 📊 Features

### ✅ Implemented & Working

**Authentication:**
- JWT-based login/register
- Role-based access (student/staff)
- localStorage persistence
- Demo mode fallback

**Student Dashboard:**
- Browse menu with emoji icons
- Stock status indicators (In Stock / Limited / Low Stock)
- Add items to cart
- View order history with status tracking
- AI crowd prediction widget
- Order tracking by QR code

**Staff Dashboard:**
- View all orders from today
- Filter by status (pending, preparing, ready, completed)
- Update order status
- Manage inventory stock levels
- Analytics: total orders, revenue, low stock alerts, popular items

**API Endpoints:**
- `POST /api/register` — User registration
- `POST /api/login` — User login (returns JWT token)
- `GET /api/menu` — Browse menu items
- `POST /api/orders` — Place order (decrements stock)
- `GET /api/orders/my-orders` — View user's orders
- `GET /api/staff/orders` — View all orders (staff only)
- `PUT /api/staff/orders/<id>` — Update order status
- `PUT /api/staff/inventory/<id>` — Restock items
- `GET /api/staff/analytics` — Analytics dashboard
- `GET /api/prediction` — AI crowd prediction
- `GET /api/health` — Health check

**Database:**
- 6 pre-seeded menu items (Thali, Sandwich, Dosa, Tea, Samosa, Chole Bhature)
- Auto-initialized from `schema.sql`
- Support for users, menu items, orders, order history

---

## 🎯 Pre-Submission Checklist

- ✅ Backend server starts without errors
- ✅ Database auto-initializes
- ✅ Frontend loads without JavaScript errors
- ✅ Login works (both real + demo mode)
- ✅ Student can browse menu and add to cart
- ✅ Orders can be placed and stock is decremented
- ✅ Staff can view/update orders
- ✅ Inventory management works
- ✅ Analytics dashboard shows correct data
- ✅ AI prediction endpoint returns crowd level
- ✅ All API endpoints tested and working

---

## 🔧 Troubleshooting

### Backend Issues

**Port 5000 already in use:**
```powershell
Get-Process python | Stop-Process -Force
python app.py
```

**Database locked error:**
- Ensure only one backend instance is running
- Delete `database/canteen.db` and restart (will auto-recreate)

**Missing dependencies:**
```powershell
pip install --upgrade pip
pip install -r backend/requirements.txt
```

### Frontend Issues

**CORS errors:**
- Backend has `CORS(app)` enabled on line 16 of `app.py`
- Ensure backend is running

**Login redirects to login page:**
- Check DevTools → Application → Local Storage for `token` and `user`
- Verify backend returns correct JWT token

**404 on menu items:**
- Confirm backend server is running on `http://localhost:5000`
- Check Network tab in DevTools for API response status

---

## 📝 API Response Examples

### Login Success
```json
{
  "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "user": {
    "id": 1,
    "name": "Test User",
    "email": "test@example.com",
    "role": "student",
    "student_id": "STU001"
  }
}
```

### Get Menu
```json
[
  {
    "id": 1,
    "name": "Veg Thali",
    "category": "Meals",
    "price": 60.00,
    "stock": 45,
    "is_available": 1
  }
]
```

### AI Prediction
```json
{
  "currentCrowd": "High",
  "waitTime": "8-12 mins",
  "recommendedTime": "Lunch rush! Order now or wait till 2 PM",
  "nextRushHour": "12:30 PM - 1:30 PM"
}
```

---

## 🎓 Technology Stack

- **Backend:** Flask 2.3.3, PyJWT 2.8.0, Flask-CORS 4.0.0
- **Frontend:** Vanilla JavaScript (no frameworks)
- **Database:** SQLite3
- **Authentication:** JWT (JSON Web Tokens)
- **MD5 Hashing:** Client-side password hashing (demo purposes only)

---

## 📋 Known Limitations & TODOs

⚠️ **Current Version (v1.0):**
- No authentication middleware enforcement (routes accept all requests)
- MD5 password hashing (not bcrypt) — use bcrypt in production
- Hardcoded `SECRET_KEY` in code
- No input validation/sanitization
- No email verification
- No real-time order updates (requires WebSockets)

✨ **Future Enhancements:**
- Implement ML crowd prediction with scikit-learn
- Add WebSocket support for real-time order updates
- Bcrypt password hashing
- Email notifications
- Payment gateway integration
- Order history analytics with ML insights

---

## 👨‍💼 Submission Files

**Required to submit:**
- `backend/` → Full Flask application
- `frontend/` → All HTML, CSS, JS files
- `database/schema.sql` → Database schema
- `README.md` → This file
- `.github/copilot-instructions.md` → AI agent guidelines

**Optional:**
- `backend/scripts/auto_login.py` → Helper script (for demo purposes)
- `.github/` folder → AI coding instructions

---

## 🚢 Deployment Notes

**For local testing:** Backend and frontend work together on `localhost:5000`

**For production:**
- Use a production WSGI server (Gunicorn, uWSGI) instead of Flask dev server
- Replace MD5 with bcrypt
- Use environment variables for `SECRET_KEY` and database path
- Add input validation and rate limiting
- Enable HTTPS/SSL
- Add proper error logging

---

## 📞 Support

For issues during submission or testing:
1. Ensure backend is running: `python app.py`
2. Check DevTools Console (F12) for JavaScript errors
3. Check Network tab for API response statuses
4. Verify database exists: `database/canteen.db`

---

## 📄 License

This project is for educational purposes as a college project submission.

**Project Submitted:** January 31, 2026

---

**Happy ordering!** 🍽️✨
