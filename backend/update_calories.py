import sqlite3
import os

# Correct database path
db_path = os.path.join(
    os.path.dirname(__file__),
    '..',
    'database',
    'canteen.db'
)

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

updates = [
    ('Veg Thali', 450),
    ('Paneer Sandwich', 300),
    ('Masala Dosa', 350),
    ('Tea', 30),
    ('Samosa (2pc)', 200),
    ('Chole Bhature', 500),
    ('Chicken Biryani', 600),
    ('Coffee', 70),
    ('Idli Sambhar', 250),
    ('Vada Pav', 300),
    ('Coke', 150),
    ('Lassi', 180)
]

for name, cal in updates:
    cursor.execute(
        "UPDATE menu_items SET calories=? WHERE name=?",
        (cal, name)
    )

conn.commit()
conn.close()

print("✅ Calories updated successfully!")