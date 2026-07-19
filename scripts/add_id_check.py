"""Add ID number duplicate check endpoint to api.py"""
import os

api_path = os.path.join(os.path.dirname(__file__), "..", "src", "api.py")
with open(api_path, "r", encoding="utf-8") as f:
    content = f.read()

check_endpoint = '''
@app.get("/check-id/{id_number}")
async def check_id_number(id_number: str):
    """检查身份证号是否已被使用"""
    import sqlite3
    db_path = os.path.join(os.path.dirname(__file__), "..", "data", "credit_review.db")
    if os.path.exists(db_path):
        try:
            conn = sqlite3.connect(db_path)
            c = conn.execute("SELECT COUNT(*) FROM loan_applications WHERE id_number=?", (id_number,))
            count = c.fetchone()[0]
            conn.close()
            return {"exists": count > 0, "count": count}
        except Exception:
            pass
    return {"exists": False, "count": 0}


'''

marker = '@app.post("/review", response_model=ReviewResponse)\nasync def review_application(req: LoanRequest):'

if marker in content:
    content = content.replace(marker, check_endpoint + marker)
    with open(api_path, "w", encoding="utf-8") as f:
        f.write(content)
    print("SUCCESS: ID check endpoint added")
else:
    print("FAIL: marker not found")
