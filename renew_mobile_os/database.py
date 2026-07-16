from __future__ import annotations
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DB_PATH = Path(__file__).parent / "data" / "renew_mobile.db"

@contextmanager
def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()

def initialize_database():
    with connect() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS buy_box (
          id INTEGER PRIMARY KEY AUTOINCREMENT, brand TEXT NOT NULL, model TEXT NOT NULL,
          storage TEXT NOT NULL, carrier_lock TEXT NOT NULL DEFAULT 'Factory Unlocked',
          condition TEXT NOT NULL DEFAULT 'Good', sold_low REAL DEFAULT 0,
          sold_median REAL DEFAULT 0, sold_high REAL DEFAULT 0, active_median REAL DEFAULT 0,
          estimated_sale_price REAL DEFAULT 0, target_profit REAL DEFAULT 75,
          target_roi REAL DEFAULT 0.25, max_buy_price REAL DEFAULT 0,
          updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
          UNIQUE(brand, model, storage, carrier_lock, condition));
        CREATE TABLE IF NOT EXISTS inventory (
          id INTEGER PRIMARY KEY AUTOINCREMENT, inventory_code TEXT UNIQUE,
          acquired_date TEXT, brand TEXT NOT NULL, model TEXT NOT NULL, storage TEXT,
          carrier_lock TEXT, condition TEXT, serial_last4 TEXT, source TEXT,
          purchase_price REAL DEFAULT 0, tax_fees REAL DEFAULT 0, repair_cost REAL DEFAULT 0,
          accessories_cost REAL DEFAULT 0, target_sale_price REAL DEFAULT 0,
          actual_sale_price REAL DEFAULT 0, marketplace TEXT DEFAULT 'eBay',
          marketplace_fee_rate REAL DEFAULT 0.135, shipping_cost REAL DEFAULT 8,
          status TEXT DEFAULT 'Sourcing', listed_date TEXT, sold_date TEXT, notes TEXT,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS ebay_scan_results (
          id INTEGER PRIMARY KEY AUTOINCREMENT, search_query TEXT NOT NULL,
          ebay_item_id TEXT, title TEXT, price REAL, shipping REAL DEFAULT 0,
          total_price REAL, condition_text TEXT, item_url TEXT, seller_username TEXT,
          scanned_at TEXT DEFAULT CURRENT_TIMESTAMP);
        """)
        defaults = {"marketplace_fee_rate":"0.135","default_shipping":"8","minimum_profit":"75","minimum_roi":"0.25"}
        conn.executemany("INSERT OR IGNORE INTO settings(key,value) VALUES (?,?)", defaults.items())
        seed = [
          ("Apple","iPhone 13","128GB","Factory Unlocked","Good",200,250,300),
          ("Apple","iPhone 14","128GB","Factory Unlocked","Good",300,340,380),
          ("Apple","iPhone 15","128GB","Factory Unlocked","Good",370,400,412),
          ("Samsung","Galaxy S23","128GB","Factory Unlocked","Good",179,216,249),
          ("Apple","iPad 10th Gen","64GB","Wi-Fi Only","Good",205,220,254)]
        for x in seed:
            conn.execute("""INSERT OR IGNORE INTO buy_box
            (brand,model,storage,carrier_lock,condition,sold_low,sold_median,sold_high)
            VALUES (?,?,?,?,?,?,?,?)""", x)
        recalculate_buy_box(conn)

def get_setting(conn,key,default):
    row=conn.execute("SELECT value FROM settings WHERE key=?",(key,)).fetchone()
    return float(row["value"]) if row else default

def recalculate_buy_box(conn):
    fee=get_setting(conn,"marketplace_fee_rate",0.135)
    shipping=get_setting(conn,"default_shipping",8)
    minimum_profit=get_setting(conn,"minimum_profit",75)
    minimum_roi=get_setting(conn,"minimum_roi",0.25)
    for row in conn.execute("SELECT * FROM buy_box").fetchall():
        sale=row["sold_median"] or row["active_median"] or 0
        profit_target=row["target_profit"] or minimum_profit
        roi_target=row["target_roi"] or minimum_roi
        max_profit=sale*(1-fee)-shipping-profit_target
        max_roi=(sale*(1-fee)-shipping)/(1+roi_target) if sale else 0
        max_buy=max(0,min(max_profit,max_roi))
        conn.execute("UPDATE buy_box SET estimated_sale_price=?,max_buy_price=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",(sale,round(max_buy,2),row["id"]))
