-- Users table
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    password VARCHAR(255) NOT NULL,
    phone VARCHAR(10),
    role VARCHAR(20) NOT NULL,  -- 'student' or 'staff'
    student_id VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Menu Items table
CREATE TABLE IF NOT EXISTS menu_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(100) NOT NULL,
    category VARCHAR(50),
    price DECIMAL(10,2) NOT NULL,
        calories INTEGER DEFAULT 0,
image_url VARCHAR(255) DEFAULT 'images/default.jpg',
    stock INTEGER DEFAULT 0,
    preparation_time INTEGER DEFAULT 10,  -- minutes
    is_available BOOLEAN DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Orders table
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    total_amount DECIMAL(10,2) NOT NULL,
    status VARCHAR(20) DEFAULT 'pending',  -- pending, preparing, ready, completed
    payment_method VARCHAR(20),  -- online, cash
    qr_code VARCHAR(20) UNIQUE,
    order_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    estimated_ready_time TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

-- Order Items table
CREATE TABLE IF NOT EXISTS order_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL,
    menu_item_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL,
    price DECIMAL(10,2) NOT NULL,
    FOREIGN KEY (order_id) REFERENCES orders(id),
    FOREIGN KEY (menu_item_id) REFERENCES menu_items(id)
);

-- Order History for AI (for predictions)
CREATE TABLE IF NOT EXISTS order_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date DATE NOT NULL,
    hour INTEGER NOT NULL,
    day_of_week INTEGER NOT NULL,
    order_count INTEGER DEFAULT 0,
    total_revenue DECIMAL(10,2),
    recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Notifications for in-app alerts
CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    role VARCHAR(20),
    title VARCHAR(255) NOT NULL,
    message TEXT NOT NULL,
    is_read INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    order_id INTEGER,
    message TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
-- Insert sample menu items
INSERT INTO menu_items 
(name, category, price, calories, image_url, stock, preparation_time, is_available) VALUES
('Veg Thali', 'Meals', 60.00, 450, 'images/veg-thali.jpg', 50, 15, 1),
('Paneer Sandwich', 'Snacks', 40.00, 300, 'images/paneer-sandwich.jpg', 30, 8, 1),
('Masala Dosa', 'South Indian', 50.00, 350, 'images/masala-dosa.jpg', 25, 12, 1),
('Tea', 'Beverages', 10.00, 30, 'images/tea.jpg', 100, 3, 1),
('Samosa (2pc)', 'Snacks', 20.00, 200, 'images/samosa.jpg', 40, 5, 1),
('Chole Bhature', 'Meals', 70.00, 500, 'images/chole-bhature.jpg', 20, 15, 1),
('Chicken Biryani', 'Meals', 120.00, 600, 'images/chicken-biryani.jpg', 35, 12, 1),
('Coffee', 'Beverages', 15.00, 70, 'images/coffee.jpg', 80, 3, 1),
('Idli Sambhar', 'South Indian', 45.00, 250, 'images/idli-sambar.jpg', 30, 10, 1),
('Vada Pav', 'Snacks', 25.00, 300, 'images/vada-pav.jpg', 50, 5, 1),
('Coke', 'Beverages', 20.00, 150, 'images/coke.jpg', 60, 2, 1),
('Lassi', 'Beverages', 30.00, 180, 'images/lassi.jpg', 60, 3, 1);


