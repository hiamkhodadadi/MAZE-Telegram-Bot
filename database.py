import sqlite3
from config import DB_NAME

def get_connection():
    return sqlite3.connect(DB_NAME)

def init_db():
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        telegram_id INTEGER UNIQUE,
        username TEXT,
        full_name TEXT,
        language TEXT,
        register_date TEXT,
        points INTEGER DEFAULT 0,
        rewarded_points INTEGER DEFAULT 0
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS games (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        capacity INTEGER,
        content TEXT,
        ps4_toman INTEGER,
        ps4_dollar REAL,
        ps5_toman INTEGER,
        ps5_dollar REAL,
        created_at TEXT
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        game_id INTEGER,
        platform TEXT,
        status TEXT,
        discount_percent INTEGER,
        final_price TEXT,
        payment_method TEXT,
        receipt_file TEXT,
        created_at TEXT
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS discounts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT UNIQUE,
        percent INTEGER,
        max_usage INTEGER,
        used_count INTEGER DEFAULT 0,
        expire_date TEXT,
        discount_type TEXT DEFAULT 'account'
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS reviews (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        username TEXT,
        stars INTEGER,
        comment TEXT,
        status TEXT DEFAULT 'pending',
        created_at TEXT
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS free_games (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        created_at TEXT
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS free_accounts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        game_id INTEGER,
        account_text TEXT,
        is_used INTEGER DEFAULT 0,
        used_by INTEGER,
        used_at TEXT,
        created_at TEXT
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS free_claims (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        game_id INTEGER,
        claimed_at TEXT
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS autoposts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        content TEXT,
        created_at TEXT
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS autopost_settings (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        enabled INTEGER DEFAULT 0
    )
    """)
    cur.execute("INSERT OR IGNORE INTO autopost_settings (id, enabled) VALUES (1, 0)")

    # پست‌های امروزِ کانال مبدأ که باید فوروارد شوند
    cur.execute("""
    CREATE TABLE IF NOT EXISTS source_posts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source_message_id INTEGER,
        post_date TEXT,
        created_at TEXT
    )
    """)

    # message_id فورواردهای انجام‌شده در کانال‌های مقصد (برای پاک‌کردن بعدی)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS forwarded_messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        target_chat TEXT,
        message_id INTEGER,
        created_at TEXT
    )
    """)

    # --- مهاجرت امن discounts: ستون discount_type ---
    cur.execute("PRAGMA table_info(discounts)")
    columns = [row[1] for row in cur.fetchall()]
    if "discount_type" not in columns:
        cur.execute("ALTER TABLE discounts ADD COLUMN discount_type TEXT DEFAULT 'account'")
        cur.execute("UPDATE discounts SET discount_type = 'account' WHERE discount_type IS NULL")

    # --- مهاجرت امن users: ستون‌های امتیاز ---
    # اگر دیتابیس قدیمی این ستون‌ها را ندارد، بدون پاک‌کردن دیتا اضافه می‌شوند.
    cur.execute("PRAGMA table_info(users)")
    ucols = [row[1] for row in cur.fetchall()]
    if "points" not in ucols:
        cur.execute("ALTER TABLE users ADD COLUMN points INTEGER DEFAULT 0")
        cur.execute("UPDATE users SET points = 0 WHERE points IS NULL")
    if "rewarded_points" not in ucols:
        cur.execute("ALTER TABLE users ADD COLUMN rewarded_points INTEGER DEFAULT 0")
        cur.execute("UPDATE users SET rewarded_points = 0 WHERE rewarded_points IS NULL")

    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print("Database created.")