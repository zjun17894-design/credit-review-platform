"""数据库管理器 — SQLite 数据库管理（线程安全）"""
import json
import os
import sqlite3
import threading


class DatabaseManager:
    """SQLite 数据库管理（线程安全）

    管理 3 张核心表：
    - loan_applications: 贷款申请记录
    - agent_results: Agent 执行结果
    - review_decisions: 审核决策

    初始化时自动创建数据目录，开启 WAL 模式和外键约束。
    使用 threading.Lock 保证多线程安全访问。
    """

    def __init__(self, db_path: str):
        os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
        self._lock = threading.Lock()
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        with self._lock:
            self.conn.execute("PRAGMA journal_mode=WAL")
            self.conn.execute("PRAGMA foreign_keys=ON")

    def close(self):
        """关闭数据库连接"""
        with self._lock:
            self.conn.close()

    # ── 表结构 ─────────────────────────────────────────────

    def init_db(self):
        """初始化数据库，创建 3 张核心表（若不存在）"""
        with self._lock:
            cursor = self.conn.cursor()
            cursor.executescript("""
                CREATE TABLE IF NOT EXISTS loan_applications (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    applicant_name  TEXT NOT NULL,
                    age             INTEGER NOT NULL,
                    annual_income   REAL NOT NULL,
                    employment_status TEXT NOT NULL,
                    work_years      INTEGER NOT NULL,
                    loan_amount     REAL NOT NULL,
                    loan_purpose    TEXT NOT NULL,
                    credit_score    INTEGER,
                    existing_debt   REAL NOT NULL,
                    down_payment    REAL NOT NULL,
                    created_at      TEXT DEFAULT (datetime('now'))
                );

                CREATE TABLE IF NOT EXISTS agent_results (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    application_id  INTEGER NOT NULL,
                    agent_name      TEXT NOT NULL,
                    status          TEXT NOT NULL,
                    risk_level      TEXT NOT NULL,
                    score           REAL NOT NULL,
                    summary         TEXT,
                    details         TEXT,
                    findings        TEXT,
                    created_at      TEXT DEFAULT (datetime('now')),
                    FOREIGN KEY (application_id)
                        REFERENCES loan_applications(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS review_decisions (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    application_id  INTEGER NOT NULL,
                    decision        TEXT NOT NULL,
                    confidence      REAL NOT NULL,
                    key_factors     TEXT,
                    report          TEXT,
                    reviewed_by     TEXT,
                    created_at      TEXT DEFAULT (datetime('now')),
                    FOREIGN KEY (application_id)
                        REFERENCES loan_applications(id) ON DELETE CASCADE
                );
            """)
            self.conn.commit()

    def get_tables(self) -> list[str]:
        """返回数据库中所有用户表的名称列表"""
        with self._lock:
            cursor = self.conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name",
            )
            return [row["name"] for row in cursor.fetchall()]

    # ── 贷款申请 ───────────────────────────────────────────

    def save_application(self, **kwargs) -> int:
        """保存一条贷款申请记录，返回自增主键 ID"""
        with self._lock:
            cursor = self.conn.execute(
                """INSERT INTO loan_applications
                   (applicant_name, age, annual_income, employment_status,
                    work_years, loan_amount, loan_purpose, credit_score,
                    existing_debt, down_payment, id_number)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    kwargs["applicant_name"],
                    kwargs["age"],
                    kwargs["annual_income"],
                    kwargs["employment_status"],
                    kwargs["work_years"],
                    kwargs["loan_amount"],
                    kwargs["loan_purpose"],
                    kwargs.get("credit_score"),
                    kwargs["existing_debt"],
                    kwargs["down_payment"],
                    kwargs.get("id_number"),
                ),
            )
            self.conn.commit()
            return cursor.lastrowid

    def get_application(self, id: int) -> dict | None:
        """根据 ID 查询贷款申请，不存在时返回 None"""
        with self._lock:
            cursor = self.conn.execute(
                "SELECT * FROM loan_applications WHERE id = ?",
                (id,),
            )
            row = cursor.fetchone()
            return dict(row) if row else None

    # ── Agent 结果 ─────────────────────────────────────────

    def save_agent_result(
        self,
        application_id: int,
        agent_name: str,
        status: str,
        risk_level: str,
        score: float,
        summary: str = "",
        details: str = "",
        findings: list | None = None,
        duration_ms: float = 0,
    ) -> int:
        """保存一条 Agent 执行结果，返回自增主键 ID"""
        findings_json = json.dumps(findings or [], ensure_ascii=False)
        with self._lock:
            cursor = self.conn.execute(
                """INSERT INTO agent_results
                   (application_id, agent_name, status, risk_level, score,
                    summary, details, findings, duration_ms)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    application_id,
                    agent_name,
                    status,
                    risk_level,
                    score,
                    summary,
                    details,
                    findings_json,
                    duration_ms,
                ),
            )
            self.conn.commit()
            return cursor.lastrowid

    def get_agent_results(self, app_id: int) -> list[dict]:
        """查询指定申请的所有 Agent 结果"""
        with self._lock:
            cursor = self.conn.execute(
                "SELECT * FROM agent_results WHERE application_id = ? ORDER BY id",
                (app_id,),
            )
            results = []
            for row in cursor.fetchall():
                d = dict(row)
                if isinstance(d.get("findings"), str):
                    d["findings"] = json.loads(d["findings"])
                results.append(d)
            return results

    # ── 审核决策 ───────────────────────────────────────────

    def save_decision(
        self,
        application_id: int,
        decision: str,
        confidence: float,
        key_factors: list | None = None,
        report: str = "",
        reviewed_by: str = "",
    ) -> int:
        """保存一条审核决策，返回自增主键 ID"""
        key_factors_json = json.dumps(key_factors or [], ensure_ascii=False)
        with self._lock:
            cursor = self.conn.execute(
                """INSERT INTO review_decisions
                   (application_id, decision, confidence, key_factors,
                    report, reviewed_by)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    application_id,
                    decision,
                    confidence,
                    key_factors_json,
                    report,
                    reviewed_by,
                ),
            )
            self.conn.commit()
            return cursor.lastrowid

    def get_decision(self, app_id: int) -> dict | None:
        """查询指定申请的最新决策，不存在时返回 None"""
        with self._lock:
            cursor = self.conn.execute(
                "SELECT * FROM review_decisions WHERE application_id = ? ORDER BY id DESC LIMIT 1",
                (app_id,),
            )
            row = cursor.fetchone()
            if row is None:
                return None
            d = dict(row)
            if isinstance(d.get("key_factors"), str):
                d["key_factors"] = json.loads(d["key_factors"])
            return d
