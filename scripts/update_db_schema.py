"""Update database schema and save_application to include id_number"""
import os

# 1. Update database.py
db_path = os.path.join(os.path.dirname(__file__), "..", "src", "credit_review", "db", "database.py")
with open(db_path, "r", encoding="utf-8") as f:
    content = f.read()

old = "existing_debt, down_payment)\n                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
new = "existing_debt, down_payment, id_number)\n                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"

if old in content:
    content = content.replace(old, new)
    content = content.replace("kwargs[\"down_payment\"],", "kwargs[\"down_payment\"],\n                    kwargs.get(\"id_number\"),")
    with open(db_path, "w", encoding="utf-8") as f:
        f.write(content)
    print("DB schema updated")
else:
    print("Pattern not found, checking...")
    # Show the area around the INSERT to debug
    idx = content.find("INSERT INTO loan_applications")
    if idx >= 0:
        print(content[idx:idx+500])

# 2. Add id_number column to existing DB
data_db = os.path.join(os.path.dirname(__file__), "..", "data", "credit_review.db")
if os.path.exists(data_db):
    import sqlite3
    conn = sqlite3.connect(data_db)
    try:
        conn.execute("ALTER TABLE loan_applications ADD COLUMN id_number TEXT")
        conn.commit()
        print("DB column added")
    except Exception as e:
        print("Column may already exist:", e)
    conn.close()
