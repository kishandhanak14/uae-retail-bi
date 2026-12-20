"""
UAE Retail - synthetic dataset generator for the BI Command Centre project.

Run:   pip install pandas numpy
       python generate_data.py

Output (in ./data):
  customers.csv, stores.csv, products.csv, orders.csv, order_items.csv
  retail.db  (SQLite with primary/foreign keys)

Currency: AED. Period: 2024-01-01 to 2025-12-31.
Built-in patterns to discover in your analysis:
  - Ramadan / Eid / DSF / White Friday sales spikes
  - Electronics: deep discounts (25%+) lose money
  - Premium customers buy more often; ~20% of customers churn
  - Dubai and Abu Dhabi dominate revenue
"""
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
N_CUSTOMERS = 5000
START, END = pd.Timestamp("2024-01-01"), pd.Timestamp("2025-12-31")
BASE_ORDERS_PER_DAY = 45

rng = np.random.default_rng(SEED)
OUT = Path("data")
OUT.mkdir(exist_ok=True)

# ---------------------------------------------------------------- stores
stores = pd.DataFrame(
    [
        (1, "Dubai Mall", "Dubai", 1.6),
        (2, "Mall of the Emirates", "Dubai", 1.4),
        (3, "Deira City Centre", "Dubai", 1.1),
        (4, "Dubai Marina Mall", "Dubai", 0.9),
        (5, "Yas Mall", "Abu Dhabi", 1.3),
        (6, "Marina Mall AD", "Abu Dhabi", 1.0),
        (7, "Al Wahda Mall", "Abu Dhabi", 0.9),
        (8, "City Centre Sharjah", "Sharjah", 1.1),
        (9, "Sahara Centre", "Sharjah", 0.9),
        (10, "City Centre Ajman", "Ajman", 0.7),
        (11, "Manar Mall", "Ras Al Khaimah", 0.6),
        (12, "City Centre Fujairah", "Fujairah", 0.4),
    ],
    columns=["store_id", "store_name", "emirate", "weight"],
)
store_w = (stores.weight / stores.weight.sum()).values

# -------------------------------------------------------------- products
CATALOG = {
    "Electronics": (["Smartphone 128GB", "Smartphone Pro 256GB", "Laptop 15-inch", "Tablet 10-inch",
                     "Wireless Earbuds", "Smart Watch", "Bluetooth Speaker", "4K Smart TV 55-inch",
                     "Gaming Console", "Power Bank 20000mAh"], (80, 4500), (0.72, 0.80)),
    "Fashion": (["Cotton Kandura", "Classic Abaya", "Men's Sneakers", "Women's Handbag", "Denim Jeans",
                 "Sports Jacket", "Leather Belt", "Sunglasses", "Formal Shirt", "Scarf & Shayla Set"],
                (60, 900), (0.45, 0.60)),
    "Home & Kitchen": (["Air Fryer", "Coffee Machine", "Non-stick Cookware Set", "Bed Linen Set",
                        "Vacuum Cleaner", "Dinner Set 24pc", "Floor Cushion Set", "Storage Organiser Set",
                        "Table Lamp", "Blender"], (40, 1200), (0.60, 0.70)),
    "Beauty & Fragrance": (["Oud Perfume 100ml", "Bakhoor Gift Box", "Eau de Parfum 50ml", "Skincare Set",
                            "Foundation", "Hair Dryer", "Argan Hair Oil", "Lipstick Set", "Body Mist",
                            "Gift Hamper"], (25, 700), (0.40, 0.55)),
    "Grocery & Gourmet": (["Premium Dates 1kg", "Arabic Coffee 500g", "Saffron 5g", "Honey 500g",
                           "Olive Oil 1L", "Basmati Rice 5kg", "Mixed Nuts 1kg", "Tea Selection Box",
                           "Chocolate Gift Box", "Date Syrup"], (10, 180), (0.75, 0.85)),
    "Sports & Outdoor": (["Yoga Mat", "Dumbbell Set", "Running Shoes", "Camping Tent", "Football",
                          "Cycling Helmet", "Gym Bag", "Water Bottle", "Fitness Tracker", "Resistance Bands"],
                         (30, 1100), (0.58, 0.70)),
}
MAX_DISCOUNT = {"Grocery & Gourmet": 10}  # groceries are never deeply discounted

rows = []
pid = 1
for cat, (names, (lo, hi), (c_lo, c_hi)) in CATALOG.items():
    for name in names:
        price = round(float(np.exp(rng.uniform(np.log(lo), np.log(hi)))))
        cost = round(price * rng.uniform(c_lo, c_hi), 2)
        rows.append((pid, name, cat, price, cost))
        pid += 1
products = pd.DataFrame(rows, columns=["product_id", "product_name", "category", "list_price", "unit_cost"])

base_pop = rng.gamma(2.0, 1.0, len(products)) / products.list_price.values ** 0.3
EVENT_BOOST = {
    "Ramadan": {"Grocery & Gourmet": 2.0, "Fashion": 1.3},
    "Eid al-Fitr": {"Fashion": 2.0, "Beauty & Fragrance": 1.5},
    "White Friday": {"Electronics": 2.2},
    "DSF": {"Fashion": 1.4, "Electronics": 1.3},
}


def product_probs(event):
    w = base_pop * products.category.map(EVENT_BOOST.get(event, {})).fillna(1.0).values
    return w / w.sum()


PROBS = {e: product_probs(e) for e in [None, *EVENT_BOOST]}

# ------------------------------------------------------------- customers
FIRST = ["Mohammed", "Ahmed", "Fatima", "Aisha", "Khalid", "Maryam", "Omar", "Noura", "Saeed", "Layla",
         "Hamdan", "Sara", "Rashid", "Mariam", "Yousef", "Hessa", "Priya", "Rahul", "Anil", "Sneha",
         "John", "Emma", "Ali", "Zainab", "Hassan", "Amna", "Faisal", "Reem", "Tariq", "Dina"]
LAST = ["Al Mazrouei", "Al Nuaimi", "Al Hashimi", "Khan", "Sharma", "Patel", "Hussain", "Al Suwaidi",
        "Smith", "Fernandes", "Rahman", "Al Ketbi", "Nair", "Iqbal", "Al Shamsi", "Abdullah", "Malik", "Joseph"]
EMIRATES = ["Dubai", "Abu Dhabi", "Sharjah", "Ajman", "Ras Al Khaimah", "Fujairah", "Umm Al Quwain"]

n_pre = int(N_CUSTOMERS * 0.4)
signup = np.concatenate([
    pd.to_datetime(rng.integers(pd.Timestamp("2022-01-01").value // 10**9,
                                START.value // 10**9, n_pre), unit="s"),
    pd.to_datetime(rng.integers(START.value // 10**9,
                                (END - pd.Timedelta(days=30)).value // 10**9, N_CUSTOMERS - n_pre), unit="s"),
])
customers = pd.DataFrame({
    "full_name": [f"{a} {b}" for a, b in zip(rng.choice(FIRST, N_CUSTOMERS), rng.choice(LAST, N_CUSTOMERS))],
    "emirate": rng.choice(EMIRATES, N_CUSTOMERS, p=[.38, .25, .20, .07, .05, .03, .02]),
    "segment": rng.choice(["Regular", "Premium", "Budget"], N_CUSTOMERS, p=[.60, .15, .25]),
    "age": np.clip(rng.normal(34, 9, N_CUSTOMERS), 18, 70).round(),
    "signup_date": pd.to_datetime(signup).normalize(),
}).sort_values("signup_date").reset_index(drop=True)
customers.insert(0, "customer_id", np.arange(1, N_CUSTOMERS + 1))
customers.loc[rng.random(N_CUSTOMERS) < 0.015, "age"] = np.nan  # a little messiness to clean in step 6

# ---------------------------------------------------------------- orders
EVENTS = [  # (name, start, end, order-volume multiplier)
    ("Ramadan", "2024-03-11", "2024-04-09", 1.25), ("Eid al-Fitr", "2024-04-10", "2024-04-12", 1.40),
    ("Ramadan", "2025-03-01", "2025-03-29", 1.25), ("Eid al-Fitr", "2025-03-30", "2025-04-01", 1.40),
    ("White Friday", "2024-11-22", "2024-12-01", 1.90), ("White Friday", "2025-11-21", "2025-11-30", 1.90),
    ("DSF", "2024-12-06", "2025-01-12", 1.35), ("DSF", "2025-12-05", "2025-12-31", 1.35),
]
WEEKDAY = [0.90, 0.90, 0.95, 1.00, 1.25, 1.30, 1.10]  # Mon..Sun, Fri/Sat busiest


def season(day):
    for name, s, e, m in EVENTS:
        if pd.Timestamp(s) <= day <= pd.Timestamp(e):
            return m, name
    return 1.0, None


DISC = np.array([0, 5, 10, 15, 20, 25, 30, 40])
DISC_NORMAL = np.array([.45, .20, .15, .10, .05, .03, .02, .00])
DISC_SALE = np.array([.10, .10, .15, .20, .20, .12, .08, .05])

signup_v = customers.signup_date.values
seg_factor = customers.segment.map({"Premium": 2.5, "Regular": 1.0, "Budget": 0.7}).values
w_base = rng.gamma(0.8, 1.0, N_CUSTOMERS) * seg_factor
is_churner = rng.random(N_CUSTOMERS) < 0.20
churn_at = np.where(
    is_churner,
    (customers.signup_date + pd.to_timedelta(rng.integers(90, 540, N_CUSTOMERS), unit="D")).values,
    np.datetime64("2100-01-01", "ns"),
)
cust_emirate = customers.emirate.values
stores_by_emirate = {e: stores.index[stores.emirate == e].values for e in EMIRATES}
pay_methods = ["Card", "Apple Pay", "Cash", "Buy Now Pay Later"]
pay_p = [.55, .20, .15, .10]

orders, items = [], []
oid = iid = 0
for i, day in enumerate(pd.date_range(START, END)):
    mult, event = season(day)
    lam = BASE_ORDERS_PER_DAY * (1 + 0.15 * i / 365) * mult * WEEKDAY[day.dayofweek]
    n = rng.poisson(lam)
    d64 = day.to_datetime64()
    w = w_base * ((signup_v <= d64) & (churn_at > d64))
    buyers = rng.choice(N_CUSTOMERS, size=n, p=w / w.sum())
    disc_p = DISC_SALE if event else DISC_NORMAL
    for c in buyers:
        oid += 1
        local = stores_by_emirate.get(cust_emirate[c], [])
        s = rng.choice(local) if len(local) and rng.random() < 0.85 else rng.choice(len(stores), p=store_w)
        orders.append((oid, int(c) + 1, int(stores.store_id[s]), day.date().isoformat(),
                       rng.choice(pay_methods, p=pay_p), event))
        k = rng.choice([1, 2, 3, 4], p=[.50, .30, .14, .06])
        for p_idx in rng.choice(len(products), size=k, replace=False, p=PROBS[event]):
            iid += 1
            cat = products.category[p_idx]
            d = min(int(rng.choice(DISC, p=disc_p)), MAX_DISCOUNT.get(cat, 100))
            qty = int(rng.integers(1, 6)) if cat == "Grocery & Gourmet" else int(rng.choice([1, 1, 1, 2]))
            items.append((iid, oid, int(products.product_id[p_idx]), qty,
                          float(products.list_price[p_idx]), float(products.unit_cost[p_idx]), d))

orders = pd.DataFrame(orders, columns=["order_id", "customer_id", "store_id", "order_date",
                                       "payment_method", "promo_event"])
items = pd.DataFrame(items, columns=["order_item_id", "order_id", "product_id", "quantity",
                                     "unit_price", "unit_cost", "discount_pct"])
customers["signup_date"] = customers.signup_date.dt.date.astype(str)
stores = stores.drop(columns="weight")

# ----------------------------------------------------------------- save
for name, df in [("customers", customers), ("stores", stores), ("products", products),
                 ("orders", orders), ("order_items", items)]:
    df.to_csv(OUT / f"{name}.csv", index=False)

db_path = OUT / "retail.db"
db_path.unlink(missing_ok=True)
con = sqlite3.connect(db_path)
con.executescript("""
PRAGMA foreign_keys = ON;
CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, full_name TEXT, emirate TEXT, segment TEXT,
                        age REAL, signup_date TEXT);
CREATE TABLE stores    (store_id INTEGER PRIMARY KEY, store_name TEXT, emirate TEXT);
CREATE TABLE products  (product_id INTEGER PRIMARY KEY, product_name TEXT, category TEXT,
                        list_price REAL, unit_cost REAL);
CREATE TABLE orders    (order_id INTEGER PRIMARY KEY,
                        customer_id INTEGER REFERENCES customers(customer_id),
                        store_id INTEGER REFERENCES stores(store_id),
                        order_date TEXT, payment_method TEXT, promo_event TEXT);
CREATE TABLE order_items (order_item_id INTEGER PRIMARY KEY,
                          order_id INTEGER REFERENCES orders(order_id),
                          product_id INTEGER REFERENCES products(product_id),
                          quantity INTEGER, unit_price REAL, unit_cost REAL, discount_pct INTEGER);
""")
for name, df in [("customers", customers), ("stores", stores), ("products", products),
                 ("orders", orders), ("order_items", items)]:
    df.to_sql(name, con, if_exists="append", index=False)

rev, profit = con.execute(
    "SELECT SUM(quantity*unit_price*(1-discount_pct/100.0)), "
    "SUM(quantity*(unit_price*(1-discount_pct/100.0)-unit_cost)) FROM order_items").fetchone()
con.close()

print(f"Customers: {len(customers):,} | Orders: {len(orders):,} | Order lines: {len(items):,}")
print(f"Revenue: AED {rev:,.0f} | Profit: AED {profit:,.0f} | Margin: {profit / rev:.1%}")
print(f"Saved to {OUT.resolve()}")
