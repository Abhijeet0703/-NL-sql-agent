"""
Create a sample e-commerce SQLite database for the NL-SQL Agent.

Schema:
  customers   – id, name, email, city, state, country, signup_date
  products    – id, name, category, price, stock_quantity
  orders      – id, customer_id, order_date, status, total_amount
  order_items – id, order_id, product_id, quantity, unit_price

Data is seeded (random.seed(42)) so every run produces the same database.
Customers 91-100 have zero orders (useful edge case for LEFT JOIN questions).
Two products have stock_quantity = 0 (out-of-stock edge case).
"""

import os
import random
import sqlite3
from datetime import datetime, timedelta

random.seed(42)

DB_DIR = "data"
DB_PATH = os.path.join(DB_DIR, "store.db")

os.makedirs(DB_DIR, exist_ok=True)

# Remove old DB so the script is idempotent
if os.path.exists(DB_PATH):
    os.remove(DB_PATH)

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

# ── Schema ────────────────────────────────────────────────────────────

cur.executescript(
    """
    CREATE TABLE customers (
        id           INTEGER PRIMARY KEY,
        name         TEXT    NOT NULL,
        email        TEXT    UNIQUE NOT NULL,
        city         TEXT,
        state        TEXT,
        country      TEXT    DEFAULT 'US',
        signup_date  TEXT    NOT NULL
    );

    CREATE TABLE products (
        id              INTEGER PRIMARY KEY,
        name            TEXT    NOT NULL,
        category        TEXT    NOT NULL,
        price           REAL    NOT NULL,
        stock_quantity  INTEGER NOT NULL DEFAULT 0
    );

    CREATE TABLE orders (
        id           INTEGER PRIMARY KEY,
        customer_id  INTEGER NOT NULL,
        order_date   TEXT    NOT NULL,
        status       TEXT    NOT NULL DEFAULT 'pending',
        total_amount REAL    NOT NULL,
        FOREIGN KEY (customer_id) REFERENCES customers(id)
    );

    CREATE TABLE order_items (
        id          INTEGER PRIMARY KEY,
        order_id    INTEGER NOT NULL,
        product_id  INTEGER NOT NULL,
        quantity    INTEGER NOT NULL,
        unit_price  REAL    NOT NULL,
        FOREIGN KEY (order_id)   REFERENCES orders(id),
        FOREIGN KEY (product_id) REFERENCES products(id)
    );
    """
)

# ── Seed data ─────────────────────────────────────────────────────────

FIRST_NAMES = [
    "James", "Mary", "Robert", "Patricia", "John", "Jennifer", "Michael",
    "Linda", "David", "Elizabeth", "William", "Barbara", "Richard", "Susan",
    "Joseph", "Jessica", "Thomas", "Sarah", "Christopher", "Karen",
    "Daniel", "Lisa", "Matthew", "Nancy", "Anthony", "Betty", "Mark",
    "Margaret", "Donald", "Sandra", "Steven", "Ashley", "Paul", "Dorothy",
    "Andrew", "Kimberly", "Joshua", "Emily", "Kenneth", "Donna", "Kevin",
    "Michelle", "Brian", "Carol", "George", "Amanda", "Timothy", "Melissa",
    "Ronald", "Deborah",
]

LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller",
    "Davis", "Rodriguez", "Martinez", "Hernandez", "Lopez", "Gonzalez",
    "Wilson", "Anderson", "Thomas", "Taylor", "Moore", "Jackson", "Martin",
    "Lee", "Perez", "Thompson", "White", "Harris", "Sanchez", "Clark",
    "Ramirez", "Lewis", "Robinson",
]

CITIES_STATES = [
    ("New York", "NY"),      ("Los Angeles", "CA"),  ("Chicago", "IL"),
    ("Houston", "TX"),       ("Phoenix", "AZ"),      ("Philadelphia", "PA"),
    ("San Antonio", "TX"),   ("San Diego", "CA"),    ("Dallas", "TX"),
    ("San Jose", "CA"),      ("Austin", "TX"),       ("Jacksonville", "FL"),
    ("Fort Worth", "TX"),    ("Columbus", "OH"),     ("Charlotte", "NC"),
    ("Indianapolis", "IN"),  ("San Francisco", "CA"),("Seattle", "WA"),
    ("Denver", "CO"),        ("Nashville", "TN"),
]

# -- Customers (100) --------------------------------------------------

base = datetime(2025, 1, 1)
for i in range(1, 101):
    first = random.choice(FIRST_NAMES)
    last = random.choice(LAST_NAMES)
    city, state = random.choice(CITIES_STATES)
    signup = base + timedelta(days=random.randint(0, 500))
    cur.execute(
        "INSERT INTO customers VALUES (?,?,?,?,?,?,?)",
        (
            i,
            f"{first} {last}",
            f"{first.lower()}.{last.lower()}{i}@email.com",
            city,
            state,
            "US",
            signup.strftime("%Y-%m-%d"),
        ),
    )

# -- Products (37) ----------------------------------------------------

PRODUCTS = [
    # (name, category, price, stock)
    # Electronics
    ("Wireless Headphones",  "Electronics", 79.99,  150),
    ("Bluetooth Speaker",    "Electronics", 49.99,  200),
    ("USB-C Hub",            "Electronics", 34.99,  300),
    ("Mechanical Keyboard",  "Electronics", 129.99, 100),
    ("Wireless Mouse",       "Electronics", 29.99,  250),
    ("Webcam HD",            "Electronics", 59.99,  180),
    ("Monitor Stand",        "Electronics", 44.99,  120),
    ("Power Bank",           "Electronics", 24.99,  400),
    ("Smart Watch",          "Electronics", 199.99, 80),
    ("Tablet Stand",         "Electronics", 19.99,  350),
    # Clothing
    ("Cotton T-Shirt",       "Clothing",    19.99,  500),
    ("Denim Jeans",          "Clothing",    49.99,  300),
    ("Running Shoes",        "Clothing",    89.99,  200),
    ("Winter Jacket",        "Clothing",    129.99, 100),
    ("Baseball Cap",         "Clothing",    14.99,  600),
    ("Wool Sweater",         "Clothing",    59.99,  150),
    ("Leather Belt",         "Clothing",    29.99,  400),
    ("Sunglasses",           "Clothing",    24.99,  350),
    # Books
    ("Python Programming",   "Books",       39.99,  250),
    ("Data Science Handbook", "Books",      44.99,  200),
    ("SQL Mastery",          "Books",       34.99,  300),
    ("Machine Learning Guide","Books",      49.99,  150),
    ("Web Development 101",  "Books",       29.99,  350),
    # Home
    ("Coffee Maker",         "Home",        69.99,  180),
    ("Desk Lamp",            "Home",        34.99,  250),
    ("Water Bottle",         "Home",        14.99,  500),
    ("Backpack",             "Home",        44.99,  300),
    ("Notebook Set",         "Home",        12.99,  600),
    ("Yoga Mat",             "Home",        24.99,  400),
    ("Plant Pot",            "Home",        9.99,   700),
    # Sports
    ("Tennis Racket",        "Sports",      89.99,  100),
    ("Basketball",           "Sports",      29.99,  250),
    ("Resistance Bands",     "Sports",      19.99,  400),
    ("Jump Rope",            "Sports",      12.99,  500),
    ("Foam Roller",          "Sports",      24.99,  300),
    # Out-of-stock items (edge case)
    ("VR Headset",           "Electronics", 299.99, 0),
    ("Silk Scarf",           "Clothing",    39.99,  0),
]

for pid, (name, cat, price, stock) in enumerate(PRODUCTS, start=1):
    cur.execute(
        "INSERT INTO products VALUES (?,?,?,?,?)",
        (pid, name, cat, price, stock),
    )

# -- Orders & Order Items ---------------------------------------------

STATUSES = [
    "delivered", "delivered", "delivered", "delivered",
    "shipped", "shipped",
    "pending",
    "cancelled",
    "returned",
]

# Customers 91-100 intentionally get no orders.
active_customers = list(range(1, 91))

oid = 1
iid = 1

for _ in range(500):
    cid = random.choice(active_customers)
    odate = base + timedelta(days=random.randint(30, 695))
    status = random.choice(STATUSES)

    # Build line items
    n_items = random.randint(1, 5)
    items = []
    total = 0.0
    for _ in range(n_items):
        pid = random.randint(1, len(PRODUCTS))
        qty = random.randint(1, 3)
        unit_price = PRODUCTS[pid - 1][2]
        total += qty * unit_price
        items.append((pid, qty, unit_price))

    cur.execute(
        "INSERT INTO orders VALUES (?,?,?,?,?)",
        (oid, cid, odate.strftime("%Y-%m-%d"), status, round(total, 2)),
    )

    for pid, qty, up in items:
        cur.execute(
            "INSERT INTO order_items VALUES (?,?,?,?,?)",
            (iid, oid, pid, qty, up),
        )
        iid += 1

    oid += 1

conn.commit()
conn.close()

print(f"✓ Database created at {DB_PATH}")
print(f"  Customers  : 100  (10 with zero orders)")
print(f"  Products   : {len(PRODUCTS)}  (2 out-of-stock)")
print(f"  Orders     : {oid - 1}")
print(f"  Order Items: {iid - 1}")
