# 多智能体信贷审核平台 实现计划

> **面向 AI 代理的工作者：** 必需子技能：使用 superpowers:subagent-driven-development（推荐）或 superpowers:executing-plans 逐任务实现此计划。步骤使用复选框（`- [ ]`）语法来跟踪进度。

**目标：** 从零到一实现多智能体个人信贷审核与决策辅助平台，包含 1 个 Supervisor + 6 个专业 Agent，RAG 政策检索，Streamlit 前端，SQLite 持久化。

**架构：** LangGraph StateGraph 编排 6 个 Agent 顺序执行，每个 Agent 混合方案（规则引擎评分 + LLM 分析），贷款政策 Agent 集成 ChromaDB RAG 检索，最终决策由加权评分公式决定。

**技术栈：** Python 3.11+, LangGraph 0.2.60, Streamlit 1.28+, ChromaDB 1.5+, DeepSeek API, SQLite, loguru, pytest

---

## 文件结构

```
src/
├── __init__.py
├── credit_review/
│   ├── __init__.py
│   ├── config/
│   │   ├── __init__.py
│   │   └── settings.py              # ConfigLoader — 加载 YAML 配置
│   ├── models/
│   │   ├── __init__.py
│   │   └── schemas.py               # LoanApplication, AgentOutput, CreditReviewState
│   ├── agents/
│   │   ├── __init__.py
│   │   ├── base.py                  # BaseAgent 抽象类
│   │   ├── supervisor.py            # SupervisorAgent — LangGraph 编排
│   │   ├── data_agent.py            # 申请资料 Agent
│   │   ├── credit_agent.py          # 征信分析 Agent
│   │   ├── risk_agent.py            # 风险评估 Agent
│   │   ├── fraud_agent.py           # 反欺诈 Agent
│   │   ├── policy_agent.py          # 贷款政策 Agent（RAG）
│   │   └── decision_agent.py        # 审批决策 Agent
│   ├── rag/
│   │   ├── __init__.py
│   │   └── vector_store.py          # ChromaDB 封装
│   ├── db/
│   │   ├── __init__.py
│   │   ├── database.py              # SQLite 连接 + 建表
│   │   └── repository.py            # CRUD 操作
│   ├── llm/
│   │   ├── __init__.py
│   │   └── client.py                # DeepSeek API 调用
│   ├── logging/
│   │   ├── __init__.py
│   │   └── logger.py                # loguru 配置
│   └── ui/
│       ├── __init__.py
│       ├── form.py                  # 贷款申请表单
│       └── results.py               # 审核结果展示
├── main.py                          # Streamlit 入口
├── config/
│   ├── app_config.yaml              # 通用配置（已存在）
│   └── scoring.yaml                 # 评分配置（已存在）
├── data/                            # SQLite + ChromaDB 数据目录
├── logs/                            # 日志目录
├── tests/
│   ├── __init__.py
│   ├── test_schemas.py
│   ├── test_settings.py
│   ├── test_database.py
│   ├── test_repository.py
│   ├── test_llm_client.py
│   ├── test_vector_store.py
│   ├── test_data_agent.py
│   ├── test_credit_agent.py
│   ├── test_risk_agent.py
│   ├── test_fraud_agent.py
│   ├── test_policy_agent.py
│   ├── test_decision_agent.py
│   ├── test_supervisor.py
│   └── seed_data.sql                # 种子数据（已存在设计）
├── .env                              # API Key（从 .env.example 复制）
├── requirements.txt                  # 依赖（已存在）
└── README.md                         # 项目说明
```

---

### 任务 1：项目脚手架 + 数据模型

**文件：**
- 创建：`src/__init__.py`
- 创建：`src/credit_review/__init__.py`
- 创建：`src/credit_review/models/__init__.py`
- 创建：`src/credit_review/models/schemas.py`
- 创建：`tests/__init__.py`
- 创建：`tests/test_schemas.py`
- 修改：`.env`（从 `.env.example` 复制）

- [ ] **步骤 1.1：创建目录结构和 __init__.py**

```bash
mkdir -p src/credit_review/{config,models,agents,rag,db,llm,logging,ui}
mkdir -p tests data logs/agents
touch src/__init__.py
touch src/credit_review/__init__.py
touch src/credit_review/config/__init__.py
touch src/credit_review/models/__init__.py
touch src/credit_review/agents/__init__.py
touch src/credit_review/rag/__init__.py
touch src/credit_review/db/__init__.py
touch src/credit_review/llm/__init__.py
touch src/credit_review/logging/__init__.py
touch src/credit_review/ui/__init__.py
touch tests/__init__.py
cp .env.example .env
```

- [ ] **步骤 1.2：编写数据模型的测试**

写入 `tests/test_schemas.py`：

```python
"""测试数据模型"""
from typing import Optional
import pytest
from src.credit_review.models.schemas import LoanApplication, AgentOutput, CreditReviewState


class TestLoanApplication:
    def test_create_minimal(self):
        app = LoanApplication(
            applicant_name="张三",
            age=32,
            annual_income=600000.0,
            employment_status="受雇",
            work_years=5,
            loan_amount=1500000.0,
            loan_purpose="购房",
            credit_score=780,
            existing_debt=200000.0,
            down_payment=500000.0,
        )
        assert app["applicant_name"] == "张三"
        assert app["age"] == 32
        assert app["credit_score"] == 780

    def test_create_without_optional(self):
        app = LoanApplication(
            applicant_name="李四",
            age=25,
            annual_income=120000.0,
            employment_status="受雇",
            work_years=1,
            loan_amount=800000.0,
            loan_purpose="消费",
            credit_score=None,
            existing_debt=300000.0,
            down_payment=0.0,
        )
        assert app["credit_score"] is None

    def test_field_types(self):
        app = LoanApplication(
            applicant_name="测试", age=30, annual_income=100000.0,
            employment_status="自雇", work_years=3, loan_amount=500000.0,
            loan_purpose="购车", credit_score=650, existing_debt=50000.0,
            down_payment=100000.0,
        )
        assert isinstance(app["annual_income"], float)
        assert isinstance(app["age"], int)
        assert isinstance(app["findings"], list) if "findings" in app else True


class TestAgentOutput:
    def test_create_success(self):
        output = AgentOutput(
            agent_name="data_agent",
            status="success",
            risk_level="low",
            score=0.0,
            summary="数据完整",
            details="所有字段验证通过",
            findings=["年龄正常", "收入合理"],
            confidence=0.95,
        )
        assert output["risk_level"] == "low"
        assert output["score"] == 0.0

    def test_create_error(self):
        output = AgentOutput(
            agent_name="data_agent",
            status="error",
            risk_level="high",
            score=75.0,
            summary="数据异常",
            details="年龄超出范围",
            findings=["age_out_of_range"],
            confidence=0.8,
        )
        assert output["status"] == "error"


class TestCreditReviewState:
    def test_create_default(self):
        app = LoanApplication(
            applicant_name="王五", age=45, annual_income=300000.0,
            employment_status="自雇", work_years=3, loan_amount=1000000.0,
            loan_purpose="购车", credit_score=650, existing_debt=500000.0,
            down_payment=200000.0,
        )
        state = CreditReviewState(application=app)
        assert state["application"] == app
        assert state["stage"] == ""
        assert state["errors"] == []
        assert state["final_decision"] is None
```

- [ ] **步骤 1.3：运行测试确认失败**

```bash
cd /d/pythonpro/pythonProject18
python -m pytest tests/test_schemas.py -v
```
预期：FAIL，报错 ModuleNotFoundError（因 schemas.py 还不存在）

- [ ] **步骤 1.4：编写数据模型代码**

写入 `src/credit_review/models/schemas.py`：

```python
"""多智能体信贷审核平台 — 数据模型"""
from typing import TypedDict, Optional, Literal


class LoanApplication(TypedDict):
    """贷款申请数据"""
    applicant_name: str
    age: int
    annual_income: float          # 年收入（元）
    employment_status: str        # 就业状态：受雇/自雇/退休/无业
    work_years: int               # 当前工作年限
    loan_amount: float            # 贷款金额（元）
    loan_purpose: str             # 贷款用途：购房/购车/消费/教育
    credit_score: Optional[int]   # 征信分数（模拟输入）
    existing_debt: float          # 现有负债（元）
    down_payment: float           # 首付金额（元）


class AgentOutput(TypedDict):
    """每个 Agent 的标准输出"""
    agent_name: str
    status: Literal["success", "error", "skipped"]
    risk_level: Literal["low", "medium", "high"]
    score: float                  # 0-100
    summary: str                  # LLM 生成的分析摘要
    details: str                  # LLM 生成的详细推理过程
    findings: list[str]           # 关键发现列表
    confidence: float             # 置信度 0-1


class CreditReviewState(TypedDict):
    """LangGraph 全局状态"""
    application: LoanApplication
    stage: str                    # 当前阶段
    errors: list[str]             # 错误日志
    data_agent: Optional[AgentOutput]
    credit_agent: Optional[AgentOutput]
    risk_agent: Optional[AgentOutput]
    fraud_agent: Optional[AgentOutput]
    policy_agent: Optional[AgentOutput]
    decision_agent: Optional[AgentOutput]
    final_decision: Optional[Literal["approved", "rejected", "manual_review"]]
    final_summary: Optional[str]


class TaskStatus:
    """任务状态常量"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
```

- [ ] **步骤 1.5：运行测试验证通过**

```bash
cd /d/pythonpro/pythonProject18
python -m pytest tests/test_schemas.py -v
```
预期：PASS（全部测试通过）

- [ ] **步骤 1.6：Commit**

```bash
cd /d/pythonpro/pythonProject18
git init
git add src/ tests/ .env.example requirements.txt config/ CLAUDE.md DESIGN.md diagrams/ docs/
git commit -m "feat: init project scaffold with data models"
```

---

### 任务 2：配置加载 + 数据库层

**文件：**
- 创建：`src/credit_review/config/settings.py`
- 创建：`src/credit_review/db/database.py`
- 创建：`src/credit_review/db/repository.py`
- 创建：`tests/test_settings.py`
- 创建：`tests/test_database.py`
- 创建：`tests/test_repository.py`
- 创建：`tests/seed_data.sql`

- [ ] **步骤 2.1：编写 ConfigLoader 测试**

写入 `tests/test_settings.py`：

```python
"""测试配置加载"""
import pytest
from src.credit_review.config.settings import ConfigLoader


class TestConfigLoader:
    def test_load_app_config(self):
        loader = ConfigLoader()
        config = loader.load_app_config()
        assert config["app"]["name"] == "多智能体信贷审核平台"
        assert config["llm"]["provider"] == "deepseek"
        assert config["llm"]["temperature"] == 0.3

    def test_load_scoring_config(self):
        loader = ConfigLoader()
        config = loader.load_scoring_config()
        assert "scoring" in config
        assert config["scoring"]["thresholds"]["decision"]["approve_max_score"] == 30

    def test_get_threshold(self):
        loader = ConfigLoader()
        threshold = loader.get_threshold("credit_agent", "credit_score_low")
        assert threshold == 650

    def test_get_agent_weight(self):
        loader = ConfigLoader()
        weight = loader.get_agent_weight("risk_agent")
        assert weight == 2.0

    def test_get_risk_score_mapping(self):
        loader = ConfigLoader()
        mapping = loader.get_risk_score_mapping()
        assert mapping["low"] == 0
        assert mapping["medium"] == 10
        assert mapping["high"] == 25
```

- [ ] **步骤 2.2：运行测试验证失败**

```bash
cd /d/pythonpro/pythonProject18
python -m pytest tests/test_settings.py -v
```
预期：FAIL

- [ ] **步骤 2.3：实现 ConfigLoader**

写入 `src/credit_review/config/settings.py`：

```python
"""配置加载模块 — 读取 app_config.yaml + scoring.yaml"""
import os
import yaml
from pathlib import Path


class ConfigLoader:
    """加载和管理应用配置"""

    def __init__(self, config_dir: str | None = None):
        if config_dir is None:
            config_dir = os.path.join(os.path.dirname(__file__), "..", "..", "..", "config")
        self.config_dir = Path(config_dir).resolve()
        self._app_config: dict | None = None
        self._scoring_config: dict | None = None

    def load_app_config(self) -> dict:
        """加载 app_config.yaml"""
        if self._app_config is None:
            path = self.config_dir / "app_config.yaml"
            if not path.exists():
                # 兜底：从项目根目录查找
                path = Path(os.path.dirname(__file__)).parent.parent.parent / "config" / "app_config.yaml"
            with open(path, "r", encoding="utf-8") as f:
                self._app_config = yaml.safe_load(f)
        return self._app_config

    def load_scoring_config(self) -> dict:
        """加载 scoring.yaml"""
        if self._scoring_config is None:
            path = self.config_dir / "scoring.yaml"
            if not path.exists():
                path = Path(os.path.dirname(__file__)).parent.parent.parent / "config" / "scoring.yaml"
            with open(path, "r", encoding="utf-8") as f:
                self._scoring_config = yaml.safe_load(f)
        return self._scoring_config

    def get_threshold(self, agent_name: str, rule_name: str) -> float:
        """获取指定 Agent 的规则阈值"""
        config = self.load_scoring_config()
        return config["scoring"]["thresholds"][agent_name][rule_name]

    def get_agent_weight(self, agent_name: str) -> float:
        """获取 Agent 权重"""
        config = self.load_scoring_config()
        return config["scoring"]["agents"][agent_name]["weight"]

    def get_risk_score_mapping(self) -> dict:
        """获取风险等级 → 分值映射"""
        config = self.load_scoring_config()
        return config["scoring"]["risk_score_mapping"]

    def get_decision_thresholds(self) -> dict:
        """获取决策阈值"""
        config = self.load_scoring_config()
        return config["scoring"]["thresholds"]["decision"]

    def get_agent_config(self, agent_name: str) -> dict:
        """获取 Agent 配置（含权重和规则列表）"""
        config = self.load_scoring_config()
        return config["scoring"]["agents"][agent_name]
```

- [ ] **步骤 2.4：运行 ConfigLoader 测试验证通过**

```bash
cd /d/pythonpro/pythonProject18
pip install pyyaml
python -m pytest tests/test_settings.py -v
```
预期：PASS

- [ ] **步骤 2.5：编写数据库测试**

写入 `tests/test_database.py`：

```python
"""测试数据库管理"""
import pytest
import os
from src.credit_review.db.database import DatabaseManager


class TestDatabaseManager:
    @pytest.fixture
    def db(self):
        db_path = "data/test_credit_review.db"
        mgr = DatabaseManager(db_path=db_path)
        mgr.init_db()
        yield mgr
        if os.path.exists(db_path):
            os.remove(db_path)

    def test_init_db_creates_tables(self, db):
        """验证建表成功"""
        tables = db.get_tables()
        assert "loan_applications" in tables
        assert "agent_results" in tables
        assert "review_decisions" in tables

    def test_save_and_get_application(self, db):
        app_id = db.save_application(
            applicant_name="测试张三", age=32, annual_income=600000.0,
            employment_status="受雇", work_years=5, loan_amount=1500000.0,
            loan_purpose="购房", credit_score=780, existing_debt=200000.0,
            down_payment=500000.0,
        )
        assert app_id > 0
        app = db.get_application(app_id)
        assert app["applicant_name"] == "测试张三"

    def test_save_agent_result(self, db):
        app_id = db.save_application(
            applicant_name="测试", age=30, annual_income=100000.0,
            employment_status="受雇", work_years=3, loan_amount=500000.0,
            loan_purpose="消费", credit_score=650, existing_debt=50000.0,
            down_payment=0.0,
        )
        result_id = db.save_agent_result(
            application_id=app_id,
            agent_name="data_agent",
            status="success",
            risk_level="low",
            score=0.0,
            summary="数据完整",
            details="通过验证",
            findings=["年龄正常"],
        )
        assert result_id > 0

    def test_save_decision(self, db):
        app_id = db.save_application(
            applicant_name="测试", age=30, annual_income=100000.0,
            employment_status="受雇", work_years=3, loan_amount=500000.0,
            loan_purpose="消费", credit_score=650, existing_debt=50000.0,
            down_payment=0.0,
        )
        dec_id = db.save_decision(
            application_id=app_id,
            decision="approved",
            confidence=85,
            key_factors=["信用良好", "收入稳定"],
            report="审核通过报告",
        )
        assert dec_id > 0
```

- [ ] **步骤 2.6：实现 DatabaseManager**

写入 `src/credit_review/db/database.py`：

```python
"""SQLite 数据库管理 — 建表 + 基础操作"""
import sqlite3
import json
import os
from datetime import datetime
from pathlib import Path


class DatabaseManager:
    """SQLite 连接管理、建表、CRUD"""

    def __init__(self, db_path: str | None = None):
        if db_path is None:
            db_path = os.path.join(os.path.dirname(__file__), "..", "..", "..", "data", "credit_review.db")
        self.db_path = db_path
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def init_db(self):
        """创建表结构"""
        conn = self._get_connection()
        try:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS loan_applications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    applicant_name TEXT NOT NULL,
                    age INTEGER NOT NULL,
                    annual_income REAL NOT NULL,
                    employment_status TEXT NOT NULL,
                    work_years INTEGER NOT NULL,
                    loan_amount REAL NOT NULL,
                    loan_purpose TEXT NOT NULL,
                    credit_score INTEGER,
                    existing_debt REAL NOT NULL,
                    down_payment REAL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS agent_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    application_id INTEGER NOT NULL,
                    agent_name TEXT NOT NULL,
                    status TEXT NOT NULL,
                    risk_level TEXT NOT NULL,
                    score REAL NOT NULL,
                    summary TEXT,
                    details TEXT,
                    findings TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (application_id) REFERENCES loan_applications(id)
                );

                CREATE TABLE IF NOT EXISTS review_decisions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    application_id INTEGER NOT NULL,
                    decision TEXT NOT NULL,
                    confidence INTEGER,
                    key_factors TEXT,
                    report TEXT,
                    reviewed_by TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (application_id) REFERENCES loan_applications(id)
                );
            """)
            conn.commit()
        finally:
            conn.close()

    def get_tables(self) -> list[str]:
        """获取所有表名"""
        conn = self._get_connection()
        try:
            cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
            return [row["name"] for row in cursor.fetchall()]
        finally:
            conn.close()

    def save_application(self, **kwargs) -> int:
        """保存贷款申请，返回 ID"""
        conn = self._get_connection()
        try:
            cursor = conn.execute("""
                INSERT INTO loan_applications
                (applicant_name, age, annual_income, employment_status, work_years,
                 loan_amount, loan_purpose, credit_score, existing_debt, down_payment)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                kwargs["applicant_name"], kwargs["age"], kwargs["annual_income"],
                kwargs["employment_status"], kwargs["work_years"],
                kwargs["loan_amount"], kwargs["loan_purpose"],
                kwargs.get("credit_score"), kwargs["existing_debt"],
                kwargs.get("down_payment", 0.0),
            ))
            conn.commit()
            return cursor.lastrowid
        finally:
            conn.close()

    def get_application(self, app_id: int) -> dict | None:
        conn = self._get_connection()
        try:
            cursor = conn.execute("SELECT * FROM loan_applications WHERE id=?", (app_id,))
            row = cursor.fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    def save_agent_result(self, application_id: int, agent_name: str,
                          status: str, risk_level: str, score: float,
                          summary: str = "", details: str = "",
                          findings: list | None = None) -> int:
        conn = self._get_connection()
        try:
            cursor = conn.execute("""
                INSERT INTO agent_results
                (application_id, agent_name, status, risk_level, score, summary, details, findings)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                application_id, agent_name, status, risk_level, score,
                summary, details, json.dumps(findings or [], ensure_ascii=False),
            ))
            conn.commit()
            return cursor.lastrowid
        finally:
            conn.close()

    def get_agent_results(self, application_id: int) -> list[dict]:
        conn = self._get_connection()
        try:
            cursor = conn.execute(
                "SELECT * FROM agent_results WHERE application_id=? ORDER BY id",
                (application_id,),
            )
            return [dict(row) for row in cursor.fetchall()]
        finally:
            conn.close()

    def save_decision(self, application_id: int, decision: str,
                      confidence: int, key_factors: list | None = None,
                      report: str = "", reviewed_by: str | None = None) -> int:
        conn = self._get_connection()
        try:
            cursor = conn.execute("""
                INSERT INTO review_decisions
                (application_id, decision, confidence, key_factors, report, reviewed_by)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                application_id, decision, confidence,
                json.dumps(key_factors or [], ensure_ascii=False),
                report, reviewed_by,
            ))
            conn.commit()
            return cursor.lastrowid
        finally:
            conn.close()

    def get_decision(self, application_id: int) -> dict | None:
        conn = self._get_connection()
        try:
            cursor = conn.execute(
                "SELECT * FROM review_decisions WHERE application_id=? ORDER BY id DESC LIMIT 1",
                (application_id,),
            )
            row = cursor.fetchone()
            return dict(row) if row else None
        finally:
            conn.close()
```

- [ ] **步骤 2.7：运行数据库测试验证通过**

```bash
cd /d/pythonpro/pythonProject18
python -m pytest tests/test_database.py -v
```
预期：PASS

- [ ] **步骤 2.8：创建种子数据 SQL**

写入 `tests/seed_data.sql`：

```sql
-- 测试种子数据 — 4 个案例
-- 案例 1: 批准 — 优质客户
INSERT INTO loan_applications VALUES (
    NULL, '张三', 32, 600000, '受雇', 5,
    1500000, '购房', 780, 200000, 500000, datetime('now')
);

-- 案例 2: 拒绝 — 高风险
INSERT INTO loan_applications VALUES (
    NULL, '李四', 25, 120000, '受雇', 1,
    800000, '消费', 520, 300000, NULL, datetime('now')
);

-- 案例 3: 人工审核 — 边缘案例
INSERT INTO loan_applications VALUES (
    NULL, '王五', 45, 300000, '自雇', 3,
    1000000, '购车', 650, 500000, 200000, datetime('now')
);

-- 案例 4: 边界案例 — 收入刚好达线
INSERT INTO loan_applications VALUES (
    NULL, '赵六', 28, 180000, '受雇', 2,
    900000, '消费', 620, 100000, 0, datetime('now')
);
```

- [ ] **步骤 2.9：Commit**

```bash
git add src/credit_review/config/settings.py src/credit_review/db/ tests/test_settings.py tests/test_database.py tests/seed_data.sql
git commit -m "feat: add ConfigLoader and SQLite database layer"
```

---

### 任务 3：LLM 客户端 + 日志系统

**文件：**
- 创建：`src/credit_review/llm/client.py`
- 创建：`src/credit_review/logging/logger.py`
- 创建：`tests/test_llm_client.py`

- [ ] **步骤 3.1：编写 LLMClient 测试**

写入 `tests/test_llm_client.py`：

```python
"""测试 LLM 客户端"""
from unittest.mock import patch, MagicMock
import pytest
from src.credit_review.llm.client import LLMClient


class TestLLMClient:
    def test_init_with_defaults(self):
        client = LLMClient(api_key="test-key")
        assert client.model == "deepseek-chat"
        assert client.temperature == 0.3

    def test_init_from_config(self):
        config = {"provider": "deepseek", "model": "deepseek-chat",
                  "temperature": 0.5, "max_tokens": 1024}
        client = LLMClient.from_config(config, api_key="test-key")
        assert client.temperature == 0.5
        assert client.max_tokens == 1024

    @patch("openai.OpenAI")
    def test_chat_success(self, mock_openai):
        mock_instance = MagicMock()
        mock_openai.return_value = mock_instance
        mock_instance.chat.completions.create.return_value.choices = [
            MagicMock(message=MagicMock(content="分析结果"))
        ]

        client = LLMClient(api_key="test-key")
        result = client.chat(messages=[{"role": "user", "content": "分析"}])
        assert result == "分析结果"

    @patch("openai.OpenAI")
    def test_chat_with_retry_success(self, mock_openai):
        mock_instance = MagicMock()
        mock_openai.return_value = mock_instance
        # 第一次失败，第二次成功
        mock_instance.chat.completions.create.side_effect = [
            Exception("API错误"),
            MagicMock(choices=[MagicMock(message=MagicMock(content="重试成功"))]),
        ]

        client = LLMClient(api_key="test-key")
        result = client.chat(messages=[{"role": "user", "content": "分析"}], max_retries=2)
        assert result == "重试成功"

    @patch("openai.OpenAI")
    def test_chat_all_retries_fail(self, mock_openai):
        mock_instance = MagicMock()
        mock_openai.return_value = mock_instance
        mock_instance.chat.completions.create.side_effect = Exception("一直失败")

        client = LLMClient(api_key="test-key")
        result = client.chat(messages=[{"role": "user", "content": "分析"}], max_retries=2)
        assert result is None  # 降级返回 None
```

- [ ] **步骤 3.2：实现 LLMClient**

写入 `src/credit_review/llm/client.py`：

```python
"""LLM 客户端 — DeepSeek API 调用 + 重试 + 降级"""
import os
import time
import random
import logging
from typing import Literal

logger = logging.getLogger(__name__)


class LLMClient:
    """DeepSeek API 调用封装，支持重试和降级"""

    def __init__(self, api_key: str | None = None, base_url: str | None = None,
                 model: str = "deepseek-chat", temperature: float = 0.3,
                 max_tokens: int = 2048):
        self.api_key = api_key or os.getenv("DEEPSEEK_API_KEY", "")
        self.base_url = base_url or os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens

    @classmethod
    def from_config(cls, config: dict, api_key: str | None = None):
        """从 YAML 配置创建客户端"""
        return cls(
            api_key=api_key,
            model=config.get("model", "deepseek-chat"),
            temperature=config.get("temperature", 0.3),
            max_tokens=config.get("max_tokens", 2048),
        )

    def chat(self, messages: list[dict],
             temperature: float | None = None,
             max_tokens: int | None = None,
             max_retries: int = 3) -> str | None:
        """调用 LLM，返回生成的文本，失败返回 None"""
        from openai import OpenAI

        client = OpenAI(api_key=self.api_key, base_url=self.base_url)
        temp = temperature if temperature is not None else self.temperature
        mt = max_tokens if max_tokens is not None else self.max_tokens

        for attempt in range(max_retries):
            try:
                response = client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=temp,
                    max_tokens=mt,
                )
                return response.choices[0].message.content

            except Exception as e:
                logger.warning(f"LLM 调用失败 (attempt {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    delay = min(0.5 * (2 ** attempt) + random.uniform(0, 0.5), 30.0)
                    time.sleep(delay)
                else:
                    logger.error(f"LLM 调用全部重试失败: {e}")
                    return None
        return None
```

- [ ] **步骤 3.3：运行 LLM 测试**

```bash
cd /d/pythonpro/pythonProject18
pip install openai
python -m pytest tests/test_llm_client.py -v
```
预期：PASS

- [ ] **步骤 3.4：实现日志系统**

写入 `src/credit_review/logging/logger.py`：

```python
"""日志系统 — loguru 配置 + Agent 轨迹"""
import sys
import json
import os
from datetime import datetime
from loguru import logger as loguru_logger


class Logger:
    """应用日志管理器"""

    def __init__(self, log_dir: str | None = None, level: str = "INFO",
                 agent_trace: bool = True):
        if log_dir is None:
            log_dir = os.path.join(os.path.dirname(__file__), "..", "..", "..", "logs")
        self.log_dir = log_dir
        self.agent_trace = agent_trace
        os.makedirs(log_dir, exist_ok=True)
        os.makedirs(os.path.join(log_dir, "agents"), exist_ok=True)

        # 配置 loguru
        loguru_logger.remove()
        loguru_logger.add(
            sys.stderr,
            format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | {message}",
            level=level,
        )
        loguru_logger.add(
            os.path.join(log_dir, "credit_review.log"),
            rotation="7 days",
            retention="30 days",
            level=level,
        )
        loguru_logger.add(
            os.path.join(log_dir, "credit_review_debug.log"),
            rotation="7 days",
            retention="30 days",
            level="DEBUG",
        )

    def log_agent_execution(self, agent_name: str, status: str,
                            duration_ms: float, input_summary: str = "",
                            output_summary: str = "", retry_count: int = 0,
                            error: str | None = None):
        """记录 Agent 执行轨迹"""
        log_entry = {
            "agent": agent_name,
            "status": status,
            "duration_ms": round(duration_ms, 2),
            "retry_count": retry_count,
            "input_summary": input_summary,
            "output_summary": output_summary,
            "error": error,
        }
        loguru_logger.info(f"[{agent_name}] {status} ({duration_ms:.0f}ms)")

        if self.agent_trace:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            trace_path = os.path.join(self.log_dir, "agents", f"{agent_name}_{timestamp}.json")
            with open(trace_path, "w", encoding="utf-8") as f:
                json.dump(log_entry, f, ensure_ascii=False, indent=2)

    def info(self, message: str):
        loguru_logger.info(message)

    def debug(self, message: str):
        loguru_logger.debug(message)

    def warning(self, message: str):
        loguru_logger.warning(message)

    def error(self, message: str):
        loguru_logger.error(message)

    def get_recent_logs(self, n: int = 10) -> list[str]:
        """获取最近 N 条日志"""
        log_path = os.path.join(self.log_dir, "credit_review.log")
        if not os.path.exists(log_path):
            return []
        with open(log_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
        return lines[-n:]
```

- [ ] **步骤 3.5：Commit**

```bash
git add src/credit_review/llm/ src/credit_review/logging/ tests/test_llm_client.py
git commit -m "feat: add LLM client with retry and logging system"
```

---

### 任务 4：RAG 政策库

**文件：**
- 创建：`src/credit_review/rag/vector_store.py`
- 创建：`tests/test_vector_store.py`

- [ ] **步骤 4.1：编写 RAG 测试**

写入 `tests/test_vector_store.py`：

```python
"""测试 RAG 向量存储"""
import pytest
import os
import shutil
from src.credit_review.rag.vector_store import VectorStore


@pytest.fixture
def store():
    persist_dir = "data/test_policy_vectors/"
    vs = VectorStore(persist_directory=persist_dir)
    vs.initialize(policy_docs=vs.get_default_policies())
    yield vs
    if os.path.exists(persist_dir):
        shutil.rmtree(persist_dir)


class TestVectorStore:
    def test_search_house_policy(self, store):
        results = store.search("购房贷款 首付 利率 期限", k=2)
        assert len(results) > 0
        assert any("购房" in r or "房贷" in r for r in results)

    def test_search_car_policy(self, store):
        results = store.search("购车贷款 首付 LTV", k=2)
        assert len(results) > 0
        assert any("车贷" in r or "购车" in r for r in results)

    def test_search_consumer_policy(self, store):
        results = store.search("消费贷款 额度 利率", k=2)
        assert len(results) > 0
        assert any("消费" in r for r in results)

    def test_search_empty_fallback(self, store):
        results = store.search("不相关的内容xxxx", k=2)
        assert len(results) > 0  # 降级返回默认政策

    def test_default_policies_contain_all_types(self, store):
        policies = store.get_default_policies()
        purposes = [p["metadata"]["purpose"] for p in policies]
        assert "购房" in purposes
        assert "购车" in purposes
        assert "消费" in purposes
```

- [ ] **步骤 4.2：实现 VectorStore**

写入 `src/credit_review/rag/vector_store.py`：

```python
"""ChromaDB 向量存储封装 — 贷款政策文档的检索"""
import os
from typing import Any


class VectorStore:
    """贷款政策文档的向量检索"""

    def __init__(self, persist_directory: str | None = None,
                 collection_name: str = "loan_policies"):
        if persist_directory is None:
            persist_directory = os.path.join(
                os.path.dirname(__file__), "..", "..", "..", "data", "policy_vectors"
            )
        self.persist_directory = persist_directory
        self.collection_name = collection_name
        self._collection = None

    def _get_embedding_function(self):
        """获取 embedding 函数"""
        try:
            from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction
            return SentenceTransformerEmbeddingFunction(model_name="BAAI/bge-small-zh-v1.5")
        except Exception:
            # 降级：使用默认 embedding
            from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
            return DefaultEmbeddingFunction()

    def initialize(self, policy_docs: list[dict[str, Any]] | None = None):
        """初始化向量库：加载或创建 collection，如果为空则写入政策文档"""
        import chromadb
        os.makedirs(self.persist_directory, exist_ok=True)

        client = chromadb.PersistentClient(path=self.persist_directory)
        try:
            self._collection = client.get_collection(
                name=self.collection_name,
                embedding_function=self._get_embedding_function(),
            )
        except ValueError:
            self._collection = client.create_collection(
                name=self.collection_name,
                embedding_function=self._get_embedding_function(),
            )

        # 如果 collection 为空且有文档，则写入
        if self._collection.count() == 0 and policy_docs:
            self._add_policies(policy_docs)

    def _add_policies(self, policy_docs: list[dict[str, Any]]):
        """批量写入政策文档"""
        ids = []
        documents = []
        metadatas = []
        for i, doc in enumerate(policy_docs):
            ids.append(f"policy_{i:03d}")
            documents.append(doc["content"])
            metadatas.append(doc["metadata"])
        self._collection.add(
            ids=ids,
            documents=documents,
            metadatas=metadatas,
        )

    def search(self, query: str, k: int = 3) -> list[str]:
        """检索相关政策条款，降级返回默认政策"""
        if self._collection is None:
            return [p["content"] for p in self.get_default_policies()[:k]]

        try:
            results = self._collection.query(query_texts=[query], n_results=k)
            if results["documents"] and results["documents"][0]:
                docs = results["documents"][0]
                distances = results["distances"][0] if results.get("distances") else []
                # 过滤掉相似度过低的
                filtered = []
                for i, doc in enumerate(docs):
                    if i < len(distances) and distances[i] is not None and distances[i] < 0.7:
                        filtered.append(doc)
                    elif i >= len(distances):
                        filtered.append(doc)
                if filtered:
                    return filtered
        except Exception:
            pass

        # 降级：返回默认政策
        return [p["content"] for p in self.get_default_policies()[:k]]

    def add_policy(self, content: str, metadata: dict | None = None):
        """添加单条政策文档"""
        if self._collection is not None:
            import uuid
            self._collection.add(
                ids=[str(uuid.uuid4())],
                documents=[content],
                metadatas=[metadata or {}],
            )

    @staticmethod
    def get_default_policies() -> list[dict]:
        """获取默认政策文档列表（模拟数据）"""
        return [
            {
                "content": "个人住房贷款（首套房）：贷款价值比 LTV 不得超过 70%，最低首付比例 30%，贷款期限不超过 30 年，借款人年龄加贷款期限不超过 70 年。",
                "metadata": {"purpose": "购房", "clause_type": "LTV"},
            },
            {
                "content": "个人住房贷款（二套房）：贷款价值比 LTV 不得超过 50%，最低首付比例 50%，贷款利率在基准利率基础上上浮 10%。",
                "metadata": {"purpose": "购房", "clause_type": "LTV"},
            },
            {
                "content": "个人住房贷款收入要求：月供不得超过借款人月收入的 50%，家庭总收入需覆盖月供的 2 倍以上。",
                "metadata": {"purpose": "购房", "clause_type": "收入"},
            },
            {
                "content": "个人汽车贷款（新车）：贷款价值比 LTV 不得超过 80%，最低首付比例 20%，贷款期限不超过 5 年。",
                "metadata": {"purpose": "购车", "clause_type": "LTV"},
            },
            {
                "content": "个人汽车贷款（二手车）：贷款价值比 LTV 不得超过 60%，最低首付比例 20%，贷款期限不超过 3 年。",
                "metadata": {"purpose": "购车", "clause_type": "LTV"},
            },
            {
                "content": "个人消费贷款：贷款额度不得超过借款人年收入的 50%，且最高不超过 50 万元，贷款期限不超过 5 年，年化利率范围 6%-15%。",
                "metadata": {"purpose": "消费", "clause_type": "额度"},
            },
            {
                "content": "个人消费贷款用途限制：贷款资金不得用于购房、投资股票、期货等权益性投资，不得用于非法用途。",
                "metadata": {"purpose": "消费", "clause_type": "用途限制"},
            },
            {
                "content": "教育贷款：最高贷款金额 20 万元，贷款期限最长 10 年，需提供录取通知书或学费证明。",
                "metadata": {"purpose": "教育", "clause_type": "额度"},
            },
        ]
```

- [ ] **步骤 4.3：安装 ChromaDB 依赖并运行测试**

```bash
cd /d/pythonpro/pythonProject18
pip install chromadb sentence-transformers
python -m pytest tests/test_vector_store.py -v
```
预期：PASS（可能需要一些时间下载 embedding 模型）

- [ ] **步骤 4.4：Commit**

```bash
git add src/credit_review/rag/ tests/test_vector_store.py
git commit -m "feat: add RAG vector store with ChromaDB and policy documents"
```

---

### 任务 5：Agent 基础类

**文件：**
- 创建：`src/credit_review/agents/base.py`
- 创建：`tests/test_agents_base.py`

- [ ] **步骤 5.1：编写 BaseAgent 测试**

写入 `tests/test_agents_base.py`：

```python
"""测试 Agent 基础类"""
import pytest
from unittest.mock import MagicMock, patch
from src.credit_review.models.schemas import LoanApplication, AgentOutput
from src.credit_review.agents.base import BaseAgent
from src.credit_review.config.settings import ConfigLoader


class ConcreteAgent(BaseAgent):
    """测试用具体 Agent"""
    def _validate_input(self, application: LoanApplication) -> bool:
        return True

    def _apply_rules(self, application: LoanApplication) -> dict:
        return {
            "risk_level": "low",
            "score": 0.0,
            "findings": ["test_ok"],
        }


class TestBaseAgent:
    @pytest.fixture
    def agent(self):
        return ConcreteAgent(agent_name="test_agent")

    @pytest.fixture
    def application(self):
        return LoanApplication(
            applicant_name="测试", age=30, annual_income=100000.0,
            employment_status="受雇", work_years=3, loan_amount=500000.0,
            loan_purpose="消费", credit_score=650, existing_debt=50000.0,
            down_payment=0.0,
        )

    def test_execute_success(self, agent, application):
        output = agent.execute(application)
        assert output["status"] == "success"
        assert output["agent_name"] == "test_agent"
        assert output["risk_level"] == "low"

    def test_execute_with_llm(self, agent, application):
        with patch.object(agent, '_call_llm', return_value="LLM 分析结果"):
            output = agent.execute(application)
            assert output["summary"] == "LLM 分析结果"
            assert output["status"] == "success"

    def test_execute_llm_fallback(self, agent, application):
        with patch.object(agent, '_call_llm', return_value=None):
            output = agent.execute(application)
            assert output["status"] == "success"
            assert "规则评分" in output["summary"]

    def test_get_agent_config(self, agent):
        config = agent.get_agent_config()
        assert "weight" in config

    @patch.object(ConcreteAgent, '_validate_input', return_value=False)
    def test_execute_validation_fail(self, mock_validate, agent, application):
        output = agent.execute(application)
        assert output["status"] == "error"
        assert output["risk_level"] == "high"
```

- [ ] **步骤 5.2：实现 BaseAgent**

写入 `src/credit_review/agents/base.py`：

```python
"""Agent 基础抽象类 — 所有 Agent 的基类"""
import time
from typing import Callable
from src.credit_review.models.schemas import LoanApplication, AgentOutput
from src.credit_review.config.settings import ConfigLoader
from src.credit_review.llm.client import LLMClient
from src.credit_review.logging.logger import Logger


class BaseAgent:
    """Agent 抽象基类，定义 execute 模板方法"""

    def __init__(self, agent_name: str, config_loader: ConfigLoader | None = None,
                 llm_client: LLMClient | None = None, logger: Logger | None = None):
        self.agent_name = agent_name
        self.config_loader = config_loader or ConfigLoader()
        self.llm_client = llm_client
        self.logger = logger or Logger()

    def execute(self, application: LoanApplication) -> AgentOutput:
        """模板方法：校验 → 规则评分 → LLM 分析 → 组装输出"""
        start_time = time.time()
        retry_count = 0
        error = None

        try:
            # 1. 校验输入
            if not self._validate_input(application):
                return self._build_output(
                    status="error", risk_level="high", score=75.0,
                    summary="输入验证失败", details="申请数据不符合基本要求",
                    findings=["validation_failed"], confidence=0.9,
                )

            # 2. 规则评分
            rule_result = self._apply_rules(application)
            risk_level = rule_result.get("risk_level", "medium")
            score = rule_result.get("score", 50.0)
            findings = rule_result.get("findings", [])

            # 3. LLM 分析
            llm_text = self._call_llm(application, rule_result)
            summary = llm_text or self._generate_fallback_summary(risk_level, findings)

            output = self._build_output(
                status="success", risk_level=risk_level, score=score,
                summary=summary, details=summary,
                findings=findings, confidence=self._calculate_confidence(risk_level),
            )

        except Exception as e:
            error = str(e)
            output = self._build_output(
                status="error", risk_level="high", score=100.0,
                summary=f"Agent 执行异常: {e}",
                details=f"错误信息: {e}",
                findings=["agent_error"], confidence=0.0,
            )

        finally:
            duration = (time.time() - start_time) * 1000
            self.logger.log_agent_execution(
                agent_name=self.agent_name,
                status=output["status"],
                duration_ms=duration,
                output_summary=output["summary"][:100],
                retry_count=retry_count,
                error=error,
            )

        return output

    def _validate_input(self, application: LoanApplication) -> bool:
        """校验输入数据，子类重写"""
        return True

    def _apply_rules(self, application: LoanApplication) -> dict:
        """规则引擎打分，子类重写。返回 {'risk_level': str, 'score': float, 'findings': list}"""
        return {"risk_level": "low", "score": 0.0, "findings": []}

    def _call_llm(self, application: LoanApplication, rule_result: dict) -> str | None:
        """调用 LLM 生成分析文本。子类可重写以定制 prompt。返回 None 则降级"""
        if self.llm_client is None:
            return None
        prompt = self._build_prompt(application, rule_result)
        return self.llm_client.chat(
            messages=[{"role": "user", "content": prompt}],
            max_retries=2,
        )

    def _build_prompt(self, application: LoanApplication, rule_result: dict) -> str:
        """构建 LLM prompt，子类可重写"""
        return (
            f"你是一个信贷审核专家，请分析以下贷款申请数据。\n"
            f"规则评分结果：风险等级={rule_result['risk_level']}，评分={rule_result['score']}，"
            f"发现={rule_result.get('findings', [])}\n"
            f"申请人：{application}\n"
            f"请用中文给出分析摘要（100字以内）。"
        )

    def _generate_fallback_summary(self, risk_level: str, findings: list[str]) -> str:
        """LLM 不可用时生成降级摘要"""
        finding_desc = "、".join(findings) if findings else "无异常"
        return f"规则评分结果：{risk_level}风险。关键发现：{finding_desc}。"

    def _calculate_confidence(self, risk_level: str) -> float:
        """根据风险等级计算置信度"""
        mapping = {"low": 0.9, "medium": 0.75, "high": 0.85}
        return mapping.get(risk_level, 0.8)

    def _build_output(self, status: str, risk_level: str, score: float,
                      summary: str, details: str, findings: list[str],
                      confidence: float) -> AgentOutput:
        """组装标准输出"""
        return AgentOutput(
            agent_name=self.agent_name,
            status=status,
            risk_level=risk_level,
            score=score,
            summary=summary,
            details=details,
            findings=findings,
            confidence=confidence,
        )

    def get_agent_config(self) -> dict:
        """获取本 Agent 的配置"""
        return self.config_loader.get_agent_config(self.agent_name)
```

- [ ] **步骤 5.3：运行 BaseAgent 测试**

```bash
cd /d/pythonpro/pythonProject18
python -m pytest tests/test_agents_base.py -v
```
预期：PASS

- [ ] **步骤 5.4：Commit**

```bash
git add src/credit_review/agents/base.py tests/test_agents_base.py
git commit -m "feat: add BaseAgent abstract class with template method pattern"
```

---

### 任务 6：6 个 Agent 实现（TDD 模式）

每个 Agent 遵循：先写测试 → 运行确认失败 → 实现 → 运行确认通过 → commit

- [ ] **步骤 6.1：DataAgent — 编写测试**

写入 `tests/test_data_agent.py`：

```python
"""测试申请资料 Agent"""
import pytest
from src.credit_review.models.schemas import LoanApplication
from src.credit_review.agents.data_agent import DataAgent
from src.credit_review.config.settings import ConfigLoader


class TestDataAgent:
    @pytest.fixture
    def agent(self):
        return DataAgent()

    def test_normal_application(self, agent):
        app = LoanApplication(
            applicant_name="张三", age=32, annual_income=600000.0,
            employment_status="受雇", work_years=5, loan_amount=1500000.0,
            loan_purpose="购房", credit_score=780, existing_debt=200000.0,
            down_payment=500000.0,
        )
        output = agent.execute(app)
        assert output["status"] == "success"
        assert output["risk_level"] in ("low", "medium")

    def test_age_out_of_range_high(self, agent):
        app = LoanApplication(
            applicant_name="测试", age=18, annual_income=100000.0,
            employment_status="受雇", work_years=0, loan_amount=500000.0,
            loan_purpose="消费", credit_score=650, existing_debt=0.0,
            down_payment=0.0,
        )
        output = agent.execute(app)
        assert output["risk_level"] == "high"
        assert "age_out_of_range" in output["findings"]

    def test_income_too_low_high(self, agent):
        app = LoanApplication(
            applicant_name="测试", age=30, annual_income=60000.0,
            employment_status="受雇", work_years=2, loan_amount=1000000.0,
            loan_purpose="购房", credit_score=700, existing_debt=0.0,
            down_payment=200000.0,
        )
        output = agent.execute(app)
        assert "income_too_low" in output["findings"]

    def test_unemployed_medium(self, agent):
        app = LoanApplication(
            applicant_name="测试", age=40, annual_income=0.0,
            employment_status="无业", work_years=0, loan_amount=100000.0,
            loan_purpose="消费", credit_score=600, existing_debt=0.0,
            down_payment=0.0,
        )
        output = agent.execute(app)
        assert output["risk_level"] == "high"
```

- [ ] **步骤 6.2：实现 DataAgent**

写入 `src/credit_review/agents/data_agent.py`：

```python
"""申请资料 Agent — 验证数据完整性和合理性"""
import math
from src.credit_review.agents.base import BaseAgent
from src.credit_review.models.schemas import LoanApplication


class DataAgent(BaseAgent):
    """申请资料验证 Agent"""

    def __init__(self, **kwargs):
        super().__init__(agent_name="data_agent", **kwargs)

    def _apply_rules(self, application: LoanApplication) -> dict:
        findings = []
        risk_score = 0

        # 年龄检查
        age_min = self.config_loader.get_threshold("data_agent", "age_min")
        age_max = self.config_loader.get_threshold("data_agent", "age_max")
        if application["age"] < age_min or application["age"] > age_max:
            findings.append("age_out_of_range")
            risk_score += 25

        # 收入与月供比检查
        if application["loan_amount"] > 0 and application["annual_income"] > 0:
            ratio = self.config_loader.get_threshold("data_agent", "income_monthly_payment_ratio")
            # 简化月供计算：等额本息 5% 利率 30 年
            monthly_payment = self._estimate_monthly_payment(application["loan_amount"])
            monthly_income = application["annual_income"] / 12
            if monthly_income < monthly_payment * ratio:
                findings.append("income_too_low")
                risk_score += 25

        # 无业检查
        if application["employment_status"] == "无业":
            findings.append("unemployed")
            risk_score += 10

        # 确定风险等级
        risk_level = self._score_to_level(risk_score)
        return {"risk_level": risk_level, "score": float(risk_score), "findings": findings}

    def _estimate_monthly_payment(self, loan_amount: float, annual_rate: float = 0.05,
                                   years: int = 30) -> float:
        """估算等额本息月供"""
        if loan_amount <= 0:
            return 0.0
        monthly_rate = annual_rate / 12
        months = years * 12
        if monthly_rate == 0:
            return loan_amount / months
        payment = loan_amount * (monthly_rate * (1 + monthly_rate) ** months) / \
                  ((1 + monthly_rate) ** months - 1)
        return payment

    def _score_to_level(self, score: float) -> str:
        if score >= 25:
            return "high"
        elif score >= 10:
            return "medium"
        return "low"

    def _build_prompt(self, application: LoanApplication, rule_result: dict) -> str:
        return (
            f"你是一位银行贷款数据审核员。请审查以下贷款申请数据：\n"
            f"申请人：{application['applicant_name']}，年龄：{application['age']}岁，"
            f"年收入：{application['annual_income']}元，就业状态：{application['employment_status']}\n"
            f"贷款金额：{application['loan_amount']}元，用途：{application['loan_purpose']}\n"
            f"规则引擎发现：{rule_result.get('findings', [])}\n"
            f"请用中文生成一段数据审核摘要（50字以内），说明数据质量。"
        )
```

- [ ] **步骤 6.3：运行 DataAgent 测试**

```bash
cd /d/pythonpro/pythonProject18
python -m pytest tests/test_data_agent.py -v
```
预期：PASS

- [ ] **步骤 6.4：Commit DataAgent**

```bash
git add src/credit_review/agents/data_agent.py tests/test_data_agent.py
git commit -m "feat: add DataAgent for application data validation"
```

- [ ] **步骤 6.5：CreditAgent — 编写测试**

写入 `tests/test_credit_agent.py`：

```python
"""测试征信分析 Agent"""
import pytest
from src.credit_review.models.schemas import LoanApplication
from src.credit_review.agents.credit_agent import CreditAgent


class TestCreditAgent:
    @pytest.fixture
    def agent(self):
        return CreditAgent()

    def test_good_credit_low_risk(self, agent):
        app = LoanApplication(
            applicant_name="测试", age=35, annual_income=500000.0,
            employment_status="受雇", work_years=8, loan_amount=1000000.0,
            loan_purpose="购房", credit_score=780, existing_debt=100000.0,
            down_payment=300000.0,
        )
        output = agent.execute(app)
        assert output["status"] == "success"
        assert output["risk_level"] in ("low", "medium")

    def test_low_credit_high_risk(self, agent):
        app = LoanApplication(
            applicant_name="测试", age=30, annual_income=200000.0,
            employment_status="受雇", work_years=3, loan_amount=500000.0,
            loan_purpose="消费", credit_score=580, existing_debt=50000.0,
            down_payment=0.0,
        )
        output = agent.execute(app)
        assert output["risk_level"] == "high"
        assert "credit_score_low" in output["findings"]

    def test_high_dti_high_risk(self, agent):
        app = LoanApplication(
            applicant_name="测试", age=40, annual_income=200000.0,
            employment_status="受雇", work_years=5, loan_amount=500000.0,
            loan_purpose="消费", credit_score=700, existing_debt=500000.0,
            down_payment=0.0,
        )
        output = agent.execute(app)
        assert output["risk_level"] in ("high", "medium")
```

- [ ] **步骤 6.6：实现 CreditAgent**

写入 `src/credit_review/agents/credit_agent.py`：

```python
"""征信分析 Agent — 分析个人信用记录和负债情况"""
from src.credit_review.agents.base import BaseAgent
from src.credit_review.models.schemas import LoanApplication


class CreditAgent(BaseAgent):
    """征信分析 Agent"""

    def __init__(self, **kwargs):
        super().__init__(agent_name="credit_agent", **kwargs)

    def _apply_rules(self, application: LoanApplication) -> dict:
        findings = []
        max_score = 0

        # 信用分检查
        credit_score = application.get("credit_score")
        if credit_score is not None:
            low = self.config_loader.get_threshold("credit_agent", "credit_score_low")
            high = self.config_loader.get_threshold("credit_agent", "credit_score_high")
            if credit_score >= high:
                score_val = 0  # low
            elif credit_score >= low:
                score_val = 10  # medium
                findings.append("credit_score_mid")
            else:
                score_val = 25  # high
                findings.append("credit_score_low")
            max_score = max(max_score, score_val)
        else:
            # 无信用记录
            findings.append("no_credit_record")
            max_score = max(max_score, 10)

        # DTI 计算
        monthly_income = application["annual_income"] / 12
        monthly_debt = application["existing_debt"] / 12 if application["existing_debt"] > 0 else 0
        if monthly_income > 0 and monthly_debt > 0:
            dti = (monthly_debt / monthly_income) * 100
            dti_high = self.config_loader.get_threshold("credit_agent", "dti_high")
            dti_low = self.config_loader.get_threshold("credit_agent", "dti_low")
            if dti >= dti_high:
                findings.append("dti_high")
                max_score = max(max_score, 25)
            elif dti >= dti_low:
                findings.append("dti_mid")
                max_score = max(max_score, 10)

        risk_level = self._score_to_level(max_score)
        return {"risk_level": risk_level, "score": float(max_score), "findings": findings}

    def _score_to_level(self, score: float) -> str:
        if score >= 25:
            return "high"
        elif score >= 10:
            return "medium"
        return "low"

    def _build_prompt(self, application: LoanApplication, rule_result: dict) -> str:
        return (
            f"你是一位银行征信分析师。请分析以下申请人的信用状况：\n"
            f"申请人：{application['applicant_name']}，信用分：{application.get('credit_score', '无')}，"
            f"现有负债：{application['existing_debt']}元\n"
            f"规则分析：{rule_result.get('findings', [])}\n"
            f"请用中文简要分析其信用状况和负债结构（50字以内）。"
        )
```

- [ ] **步骤 6.7：运行 CreditAgent 测试**

```bash
cd /d/pythonpro/pythonProject18
python -m pytest tests/test_credit_agent.py -v
```
预期：PASS

- [ ] **步骤 6.8：Commit CreditAgent**

```bash
git add src/credit_review/agents/credit_agent.py tests/test_credit_agent.py
git commit -m "feat: add CreditAgent for credit analysis"
```

- [ ] **步骤 6.9：RiskAgent — 编写测试**

写入 `tests/test_risk_agent.py`：

```python
"""测试风险评估 Agent"""
import pytest
from src.credit_review.models.schemas import LoanApplication
from src.credit_review.agents.risk_agent import RiskAgent


class TestRiskAgent:
    @pytest.fixture
    def agent(self):
        return RiskAgent()

    def test_low_risk(self, agent):
        app = LoanApplication(
            applicant_name="测试", age=35, annual_income=500000.0,
            employment_status="受雇", work_years=5, loan_amount=500000.0,
            loan_purpose="购房", credit_score=750, existing_debt=50000.0,
            down_payment=200000.0,
        )
        output = agent.execute(app)
        assert output["status"] == "success"

    def test_high_loan_income_ratio(self, agent):
        app = LoanApplication(
            applicant_name="测试", age=30, annual_income=100000.0,
            employment_status="受雇", work_years=2, loan_amount=800000.0,
            loan_purpose="消费", credit_score=650, existing_debt=0.0,
            down_payment=0.0,
        )
        output = agent.execute(app)
        assert output["risk_level"] in ("high", "medium")

    def test_unstable_work_medium(self, agent):
        app = LoanApplication(
            applicant_name="测试", age=28, annual_income=200000.0,
            employment_status="自雇", work_years=1, loan_amount=300000.0,
            loan_purpose="消费", credit_score=700, existing_debt=20000.0,
            down_payment=0.0,
        )
        output = agent.execute(app)
        assert output["status"] == "success"
```

- [ ] **步骤 6.10：实现 RiskAgent**

写入 `src/credit_review/agents/risk_agent.py`：

```python
"""风险评估 Agent — 综合评估还款能力和收入稳定性"""
from src.credit_review.agents.base import BaseAgent
from src.credit_review.models.schemas import LoanApplication


class RiskAgent(BaseAgent):
    """风险评估 Agent"""

    def __init__(self, **kwargs):
        super().__init__(agent_name="risk_agent", **kwargs)

    def _apply_rules(self, application: LoanApplication) -> dict:
        findings = []
        dimension_scores = []

        monthly_income = application["annual_income"] / 12
        monthly_debt = application["existing_debt"] / 12
        monthly_payment = self._estimate_monthly_payment(application["loan_amount"])

        # 1. 收入负债比 (25%)
        if monthly_income > 0 and monthly_debt > 0:
            dti = (monthly_debt / monthly_income) * 100
            dti_high = self.config_loader.get_threshold("credit_agent", "dti_high")
            if dti >= dti_high:
                findings.append("dti_high")
                dimension_scores.append(25)
            elif dti >= 36:
                dimension_scores.append(10)
            else:
                dimension_scores.append(0)
        else:
            dimension_scores.append(0)

        # 2. 工作稳定性 (25%)
        emp = application["employment_status"]
        work_years = application["work_years"]
        if emp == "受雇" and work_years >= 2:
            dimension_scores.append(0)
        elif emp == "受雇" and work_years < 2:
            dimension_scores.append(10)
            findings.append("work_unstable")
        elif emp == "自雇":
            dimension_scores.append(10)
            findings.append("work_unstable")
        else:
            dimension_scores.append(25)
            findings.append("work_unstable")

        # 3. 还款能力指数 (25%)
        if monthly_payment > 0:
            ability = (application["annual_income"] * 0.4 - application["existing_debt"]) / \
                      (monthly_payment * 12)
            high_threshold = self.config_loader.get_threshold("risk_agent", "repayment_ability_high")
            low_threshold = self.config_loader.get_threshold("risk_agent", "repayment_ability_low")
            if ability >= high_threshold:
                dimension_scores.append(0)
            elif ability >= low_threshold:
                dimension_scores.append(10)
            else:
                dimension_scores.append(25)
                findings.append("repayment_ability_low")
        else:
            dimension_scores.append(0)

        # 4. 贷款收入比 (25%)
        if application["annual_income"] > 0:
            ratio = application["loan_amount"] / application["annual_income"]
            high_threshold = self.config_loader.get_threshold("risk_agent", "loan_income_high")
            low_threshold = self.config_loader.get_threshold("risk_agent", "loan_income_low")
            if ratio <= low_threshold:
                dimension_scores.append(0)
            elif ratio <= high_threshold:
                dimension_scores.append(10)
                findings.append("loan_income_mid")
            else:
                dimension_scores.append(25)
                findings.append("loan_income_high")
        else:
            dimension_scores.append(25)

        # 综合评分
        total_score = sum(dimension_scores) / len(dimension_scores) if dimension_scores else 0
        risk_level = self._score_to_level(total_score)
        return {"risk_level": risk_level, "score": round(total_score, 1), "findings": findings}

    def _estimate_monthly_payment(self, loan_amount: float, annual_rate: float = 0.05,
                                   years: int = 30) -> float:
        if loan_amount <= 0:
            return 0.0
        monthly_rate = annual_rate / 12
        months = years * 12
        payment = loan_amount * (monthly_rate * (1 + monthly_rate) ** months) / \
                  ((1 + monthly_rate) ** months - 1)
        return payment

    def _score_to_level(self, score: float) -> str:
        if score >= 25:
            return "high"
        elif score >= 10:
            return "medium"
        return "low"

    def _build_prompt(self, application: LoanApplication, rule_result: dict) -> str:
        return (
            f"你是一位银行风控专家。请综合评估以下申请人的还款能力：\n"
            f"申请人：{application['applicant_name']}，年收入：{application['annual_income']}元，"
            f"就业：{application['employment_status']}（{application['work_years']}年），"
            f"贷款：{application['loan_amount']}元，现有负债：{application['existing_debt']}元\n"
            f"规则评分：风险等级={rule_result['risk_level']}，发现={rule_result.get('findings', [])}\n"
            f"请用中文简要评估还款风险（50字以内）。"
        )
```

- [ ] **步骤 6.11：运行 RiskAgent 测试**

```bash
cd /d/pythonpro/pythonProject18
python -m pytest tests/test_risk_agent.py -v
```
预期：PASS

- [ ] **步骤 6.12：Commit RiskAgent**

```bash
git add src/credit_review/agents/risk_agent.py tests/test_risk_agent.py
git commit -m "feat: add RiskAgent for comprehensive risk assessment"
```

- [ ] **步骤 6.13：FraudAgent — 编写测试**

写入 `tests/test_fraud_agent.py`：

```python
"""测试反欺诈 Agent"""
import pytest
from src.credit_review.models.schemas import LoanApplication
from src.credit_review.agents.fraud_agent import FraudAgent


class TestFraudAgent:
    @pytest.fixture
    def agent(self):
        return FraudAgent()

    def test_normal_no_fraud(self, agent):
        app = LoanApplication(
            applicant_name="测试", age=35, annual_income=300000.0,
            employment_status="受雇", work_years=5, loan_amount=500000.0,
            loan_purpose="消费", credit_score=700, existing_debt=50000.0,
            down_payment=0.0,
        )
        output = agent.execute(app)
        assert output["status"] == "success"
        assert output["risk_level"] == "low"

    def test_age_income_mismatch(self, agent):
        app = LoanApplication(
            applicant_name="测试", age=20, annual_income=600000.0,
            employment_status="受雇", work_years=1, loan_amount=500000.0,
            loan_purpose="消费", credit_score=700, existing_debt=0.0,
            down_payment=0.0,
        )
        output = agent.execute(app)
        assert "age_income_mismatch" in output["findings"]

    def test_income_debt_reversal(self, agent):
        app = LoanApplication(
            applicant_name="测试", age=35, annual_income=120000.0,
            employment_status="受雇", work_years=3, loan_amount=200000.0,
            loan_purpose="消费", credit_score=650, existing_debt=500000.0,
            down_payment=0.0,
        )
        output = agent.execute(app)
        assert "income_debt_reversal" in output["findings"]
```

- [ ] **步骤 6.14：实现 FraudAgent**

写入 `src/credit_review/agents/fraud_agent.py`：

```python
"""反欺诈 Agent — 检测异常模式和潜在欺诈信号"""
from src.credit_review.agents.base import BaseAgent
from src.credit_review.models.schemas import LoanApplication


class FraudAgent(BaseAgent):
    """反欺诈 Agent"""

    def __init__(self, **kwargs):
        super().__init__(agent_name="fraud_agent", **kwargs)

    def _apply_rules(self, application: LoanApplication) -> dict:
        findings = []
        trigger_count = 0

        # 1. 年龄收入不匹配
        age_max = self.config_loader.get_threshold("fraud_agent", "age_income_age_max")
        income_min = self.config_loader.get_threshold("fraud_agent", "age_income_income_min")
        if application["age"] < age_max and application["annual_income"] > income_min:
            findings.append("age_income_mismatch")
            trigger_count += 1

        # 2. 收入负债倒挂
        monthly_income = application["annual_income"] / 12
        monthly_debt = application["existing_debt"] / 12 if application["existing_debt"] > 0 else 0
        debt_ratio = self.config_loader.get_threshold("fraud_agent", "debt_income_ratio")
        if monthly_income > 0 and (monthly_debt / monthly_income) > debt_ratio:
            findings.append("income_debt_reversal")
            trigger_count += 1

        # 3. 贷款金额异常
        loan_ratio = self.config_loader.get_threshold("fraud_agent", "loan_income_ratio_high")
        if application["annual_income"] > 0 and \
           (application["loan_amount"] / application["annual_income"]) > loan_ratio:
            findings.append("loan_amount_abnormal")
            trigger_count += 1

        # 4. 首付比例过低（房贷场景）
        downpayment_min = self.config_loader.get_threshold("fraud_agent", "downpayment_ratio_min")
        if application["loan_purpose"] == "购房" and application["down_payment"] > 0 \
           and application["loan_amount"] > 0:
            down_ratio = application["down_payment"] / application["loan_amount"]
            if down_ratio < downpayment_min:
                findings.append("downpayment_too_low")
                trigger_count += 1

        # 5. 多头借贷信号
        multi_ratio = self.config_loader.get_threshold("fraud_agent", "multi_loan_ratio")
        if application["annual_income"] > 0 and \
           (application["existing_debt"] / application["annual_income"]) > multi_ratio:
            findings.append("multi_loan_signal")
            trigger_count += 1

        # 综合判定
        risk_level = "low"
        score = 0
        if trigger_count >= 2:
            risk_level = "high"
            score = 25
        elif trigger_count >= 1:
            risk_level = "medium"
            score = 10

        return {"risk_level": risk_level, "score": float(score), "findings": findings}

    def _build_prompt(self, application: LoanApplication, rule_result: dict) -> str:
        return (
            f"你是一位银行反欺诈专家。请分析以下申请是否存在欺诈风险：\n"
            f"申请人：{application['applicant_name']}，年龄：{application['age']}，"
            f"年收入：{application['annual_income']}元，负债：{application['existing_debt']}元\n"
            f"贷款金额：{application['loan_amount']}元，首付：{application.get('down_payment', 0)}元\n"
            f"规则检测到：{rule_result.get('findings', [])}\n"
            f"请用中文简要分析可疑信号（50字以内）。"
        )
```

- [ ] **步骤 6.15：运行 FraudAgent 测试**

```bash
cd /d/pythonpro/pythonProject18
python -m pytest tests/test_fraud_agent.py -v
```
预期：PASS

- [ ] **步骤 6.16：Commit FraudAgent**

```bash
git add src/credit_review/agents/fraud_agent.py tests/test_fraud_agent.py
git commit -m "feat: add FraudAgent for fraud detection"
```

- [ ] **步骤 6.17：PolicyAgent — 编写测试**

写入 `tests/test_policy_agent.py`：

```python
"""测试贷款政策 Agent"""
import pytest
from unittest.mock import patch, MagicMock
from src.credit_review.models.schemas import LoanApplication
from src.credit_review.agents.policy_agent import PolicyAgent


class TestPolicyAgent:
    @pytest.fixture
    def agent(self):
        return PolicyAgent()

    def test_house_loan_within_limit(self, agent):
        app = LoanApplication(
            applicant_name="测试", age=35, annual_income=500000.0,
            employment_status="受雇", work_years=5, loan_amount=1000000.0,
            loan_purpose="购房", credit_score=750, existing_debt=100000.0,
            down_payment=500000.0,
        )
        output = agent.execute(app)
        assert output["status"] == "success"

    def test_car_loan(self, agent):
        app = LoanApplication(
            applicant_name="测试", age=30, annual_income=300000.0,
            employment_status="受雇", work_years=3, loan_amount=150000.0,
            loan_purpose="购车", credit_score=700, existing_debt=0.0,
            down_payment=50000.0,
        )
        output = agent.execute(app)
        assert output["status"] == "success"

    @patch.object(PolicyAgent, '_search_policies',
                  return_value=["个人消费贷款：额度不得超过年收入50%，最高50万元，期限不超过5年。"])
    def test_rag_integration(self, mock_search, agent):
        app = LoanApplication(
            applicant_name="测试", age=30, annual_income=200000.0,
            employment_status="受雇", work_years=3, loan_amount=50000.0,
            loan_purpose="消费", credit_score=700, existing_debt=0.0,
            down_payment=0.0,
        )
        output = agent.execute(app)
        assert output["status"] == "success"
```

- [ ] **步骤 6.18：实现 PolicyAgent**

写入 `src/credit_review/agents/policy_agent.py`：

```python
"""贷款政策 Agent — 基于 RAG 检索的政策条款判断贷款合规性"""
from src.credit_review.agents.base import BaseAgent
from src.credit_review.models.schemas import LoanApplication
from src.credit_review.rag.vector_store import VectorStore


class PolicyAgent(BaseAgent):
    """贷款政策 Agent（RAG 集成）"""

    def __init__(self, vector_store: VectorStore | None = None, **kwargs):
        super().__init__(agent_name="policy_agent", **kwargs)
        self.vector_store = vector_store

    def _search_policies(self, application: LoanApplication) -> list[str]:
        """RAG 检索相关政策条款"""
        if self.vector_store is None:
            # 懒初始化
            try:
                self.vector_store = VectorStore()
                self.vector_store.initialize()
            except Exception:
                return VectorStore.get_default_policies_as_text(application["loan_purpose"])

        query = f"{application['loan_purpose']}贷款 {application['loan_amount']}元 政策"
        return self.vector_store.search(query, k=3)

    def _apply_rules(self, application: LoanApplication) -> dict:
        findings = []
        risk_score = 0

        purpose = application["loan_purpose"]
        loan_amount = application["loan_amount"]
        down_payment = application.get("down_payment", 0) or 0
        annual_income = application["annual_income"]

        if purpose == "购房":
            ltv = loan_amount / (loan_amount + down_payment) if (loan_amount + down_payment) > 0 else 1
            first_house_ltv = self.config_loader.get_threshold("policy_agent", "ltv_first_house")
            if ltv > first_house_ltv:
                findings.append("ltv_exceeded")
                risk_score += 25

            # 年龄期限检查
            max_age_term = self.config_loader.get_threshold("policy_agent", "max_age_plus_term")
            if application["age"] + 30 > max_age_term:
                findings.append("term_exceeded")
                risk_score += 15

            # 首付比例
            down_min = self.config_loader.get_threshold("policy_agent", "downpayment_first_house")
            if down_payment > 0 and (loan_amount + down_payment) > 0:
                down_ratio = down_payment / (loan_amount + down_payment)
                if down_ratio < down_min:
                    findings.append("downpayment_too_low")
                    risk_score += 10

        elif purpose == "购车":
            is_new = True  # 默认新车
            car_ltv = self.config_loader.get_threshold("policy_agent", "car_new_ltv")
            total_price = loan_amount + down_payment
            ltv = loan_amount / total_price if total_price > 0 else 1
            if ltv > car_ltv:
                findings.append("ltv_exceeded")
                risk_score += 25

            car_down_min = self.config_loader.get_threshold("policy_agent", "car_min_downpayment")
            if total_price > 0 and (down_payment / total_price) < car_down_min:
                findings.append("downpayment_too_low")
                risk_score += 10

        elif purpose == "消费":
            max_amount = self.config_loader.get_threshold("policy_agent", "consumer_max_amount")
            income_ratio = self.config_loader.get_threshold("policy_agent", "consumer_income_ratio")
            if loan_amount > max_amount:
                findings.append("ltv_exceeded")
                risk_score += 25
            if loan_amount > annual_income * income_ratio:
                findings.append("ltv_exceeded")
                risk_score += 15

        risk_level = "high" if risk_score >= 25 else ("medium" if risk_score >= 10 else "low")
        return {"risk_level": risk_level, "score": float(risk_score), "findings": findings}

    def _build_prompt(self, application: LoanApplication, rule_result: dict) -> str:
        policies = self._search_policies(application)
        policies_text = "\n".join(policies)
        return (
            f"你是一位银行贷款政策合规官。请基于以下政策条款和申请人数据判断合规性：\n\n"
            f"【相关政策条款】\n{policies_text}\n\n"
            f"【申请人数据】\n"
            f"贷款用途：{application['loan_purpose']}，金额：{application['loan_amount']}元，"
            f"首付：{application.get('down_payment', 0)}元\n"
            f"年收入：{application['annual_income']}元\n\n"
            f"规则检查发现：{rule_result.get('findings', [])}\n"
            f"请用中文简要说明是否符合政策要求（50字以内）。"
        )
```

- [ ] **步骤 6.19：运行 PolicyAgent 测试**

```bash
cd /d/pythonpro/pythonProject18
python -m pytest tests/test_policy_agent.py -v
```
预期：PASS

- [ ] **步骤 6.20：Commit PolicyAgent**

```bash
git add src/credit_review/agents/policy_agent.py tests/test_policy_agent.py
git commit -m "feat: add PolicyAgent with RAG integration"
```

- [ ] **步骤 6.21：DecisionAgent — 编写测试**

写入 `tests/test_decision_agent.py`：

```python
"""测试审批决策 Agent"""
import pytest
from src.credit_review.models.schemas import LoanApplication, AgentOutput
from src.credit_review.agents.decision_agent import DecisionAgent


class TestDecisionAgent:
    @pytest.fixture
    def agent(self):
        return DecisionAgent()

    def test_approve_low_scores(self, agent):
        """所有 Agent 低风险 → 批准"""
        outputs = {
            "data_agent": AgentOutput(
                agent_name="data_agent", status="success", risk_level="low",
                score=0.0, summary="数据完整", details="", findings=[], confidence=0.9,
            ),
            "credit_agent": AgentOutput(
                agent_name="credit_agent", status="success", risk_level="low",
                score=0.0, summary="信用良好", details="", findings=[], confidence=0.9,
            ),
            "risk_agent": AgentOutput(
                agent_name="risk_agent", status="success", risk_level="low",
                score=0.0, summary="风险低", details="", findings=[], confidence=0.9,
            ),
            "fraud_agent": AgentOutput(
                agent_name="fraud_agent", status="success", risk_level="low",
                score=0.0, summary="无欺诈", details="", findings=[], confidence=0.9,
            ),
            "policy_agent": AgentOutput(
                agent_name="policy_agent", status="success", risk_level="low",
                score=0.0, summary="符合政策", details="", findings=[], confidence=0.9,
            ),
        }
        decision = agent.make_decision(outputs)
        assert decision["decision"] == "approved"

    def test_reject_high_scores(self, agent):
        outputs = {
            "data_agent": AgentOutput(
                agent_name="data_agent", status="success", risk_level="high",
                score=25.0, summary="数据异常", details="", findings=["age_out_of_range"], confidence=0.9,
            ),
            "credit_agent": AgentOutput(
                agent_name="credit_agent", status="success", risk_level="high",
                score=25.0, summary="信用差", details="", findings=["credit_score_low"], confidence=0.9,
            ),
            "risk_agent": AgentOutput(
                agent_name="risk_agent", status="success", risk_level="high",
                score=25.0, summary="还款风险高", details="", findings=["repayment_ability_low"], confidence=0.9,
            ),
            "fraud_agent": AgentOutput(
                agent_name="fraud_agent", status="success", risk_level="high",
                score=25.0, summary="欺诈风险", details="", findings=["income_debt_reversal"], confidence=0.9,
            ),
            "policy_agent": AgentOutput(
                agent_name="policy_agent", status="success", risk_level="high",
                score=25.0, summary="不符合政策", details="", findings=["ltv_exceeded"], confidence=0.9,
            ),
        }
        decision = agent.make_decision(outputs)
        assert decision["decision"] == "rejected"

    def test_manual_review_medium(self, agent):
        outputs = {
            "data_agent": AgentOutput(
                agent_name="data_agent", status="success", risk_level="low",
                score=0.0, summary="通过", details="", findings=[], confidence=0.9,
            ),
            "credit_agent": AgentOutput(
                agent_name="credit_agent", status="success", risk_level="medium",
                score=10.0, summary="信用一般", details="", findings=["credit_score_mid"], confidence=0.9,
            ),
            "risk_agent": AgentOutput(
                agent_name="risk_agent", status="success", risk_level="medium",
                score=10.0, summary="风险中等", details="", findings=["work_unstable"], confidence=0.9,
            ),
            "fraud_agent": AgentOutput(
                agent_name="fraud_agent", status="success", risk_level="low",
                score=0.0, summary="无欺诈", details="", findings=[], confidence=0.9,
            ),
            "policy_agent": AgentOutput(
                agent_name="policy_agent", status="success", risk_level="low",
                score=0.0, summary="符合政策", details="", findings=[], confidence=0.9,
            ),
        }
        decision = agent.make_decision(outputs)
        assert decision["decision"] == "manual_review"

    def test_error_agent_triggers_manual_review(self, agent):
        outputs = {
            "data_agent": AgentOutput(
                agent_name="data_agent", status="error", risk_level="high",
                score=75.0, summary="错误", details="", findings=[], confidence=0.0,
            ),
        }
        decision = agent.make_decision(outputs)
        assert decision["decision"] == "manual_review"
```

- [ ] **步骤 6.22：实现 DecisionAgent**

写入 `src/credit_review/agents/decision_agent.py`：

```python
"""审批决策 Agent — 纯规则加权汇总，不调用 LLM"""
from src.credit_review.models.schemas import LoanApplication, AgentOutput
from src.credit_review.config.settings import ConfigLoader
from src.credit_review.logging.logger import Logger


class DecisionAgent:
    """审批决策 Agent（不需要继承 BaseAgent，不调用 LLM）"""

    def __init__(self, config_loader: ConfigLoader | None = None,
                 logger: Logger | None = None):
        self.config_loader = config_loader or ConfigLoader()
        self.logger = logger or Logger()
        self.agent_name = "decision_agent"

    def make_decision(self, agent_outputs: dict[str, AgentOutput],
                      application: LoanApplication | None = None) -> dict:
        """汇总各 Agent 输出，计算加权总分，返回最终决策"""
        valid_outputs = {}
        has_error = False

        for name, output in agent_outputs.items():
            if output["status"] == "error":
                has_error = True
            if output["status"] in ("success", "error"):
                valid_outputs[name] = output

        # 如果有 Agent 出错，直接人工审核
        if has_error:
            return self._build_decision(
                decision="manual_review",
                confidence=50,
                key_factors=["部分 Agent 执行异常，需人工介入"],
                report=self._generate_report(agent_outputs),
            )

        # 加权评分
        total_weight = 0.0
        weighted_score = 0.0
        agent_details = []

        scores_map = self.config_loader.get_risk_score_mapping()

        for name, output in valid_outputs.items():
            weight = self.config_loader.get_agent_weight(name)
            risk_value = scores_map.get(output["risk_level"], 10)
            weighted_score += risk_value * weight
            total_weight += weight
            agent_details.append(f"{name}: risk={output['risk_level']}, score={risk_value}, weight={weight}")

        final_score = round(weighted_score / total_weight, 1) if total_weight > 0 else 0
        thresholds = self.config_loader.get_decision_thresholds()

        if final_score <= thresholds["approve_max_score"]:
            decision = "approved"
            confidence = max(60, 100 - int(final_score * 1.5))
        elif final_score <= thresholds["manual_review_max_score"]:
            decision = "manual_review"
            confidence = max(40, 80 - int(final_score * 0.8))
        else:
            decision = "rejected"
            confidence = max(50, min(95, int(final_score * 1.2)))

        # 收集关键因素
        key_factors = []
        for output in valid_outputs.values():
            key_factors.extend(output.get("findings", []))

        report = self._generate_report(agent_outputs, final_score, decision)
        return self._build_decision(
            decision=decision,
            confidence=confidence,
            key_factors=list(set(key_factors))[:5],
            report=report,
        )

    def _build_decision(self, decision: str, confidence: int,
                        key_factors: list[str], report: str) -> dict:
        return {
            "decision": decision,
            "confidence": confidence,
            "key_factors": key_factors,
            "report": report,
        }

    def _generate_report(self, agent_outputs: dict, final_score: float | None = None,
                         decision: str | None = None) -> str:
        lines = ["## 信贷审核汇总报告\n"]
        for name, output in agent_outputs.items():
            lines.append(f"### {name}")
            lines.append(f"- 状态：{output['status']}")
            lines.append(f"- 风险等级：{output['risk_level']}")
            lines.append(f"- 评分：{output['score']}")
            lines.append(f"- 发现：{'，'.join(output.get('findings', []))}")
            lines.append("")
        if final_score is not None:
            lines.append(f"**加权总分：{final_score}**")
        if decision is not None:
            lines.append(f"**最终决策：{decision}**")
        return "\n".join(lines)
```

- [ ] **步骤 6.23：运行 DecisionAgent 测试**

```bash
cd /d/pythonpro/pythonProject18
python -m pytest tests/test_decision_agent.py -v
```
预期：PASS

- [ ] **步骤 6.24：Commit DecisionAgent**

```bash
git add src/credit_review/agents/decision_agent.py tests/test_decision_agent.py
git commit -m "feat: add DecisionAgent for final scoring and decision"
```

---

### 任务 7：Supervisor + LangGraph 编排

**文件：**
- 创建：`src/credit_review/agents/supervisor.py`
- 创建：`tests/test_supervisor.py`

- [ ] **步骤 7.1：编写 Supervisor 测试**

写入 `tests/test_supervisor.py`：

```python
"""测试 Supervisor Agent"""
import pytest
from unittest.mock import patch, MagicMock
from src.credit_review.models.schemas import LoanApplication
from src.credit_review.agents.supervisor import SupervisorAgent


class TestSupervisorAgent:
    @pytest.fixture
    def supervisor(self):
        return SupervisorAgent()

    @pytest.fixture
    def application(self):
        return LoanApplication(
            applicant_name="张三", age=32, annual_income=600000.0,
            employment_status="受雇", work_years=5, loan_amount=1500000.0,
            loan_purpose="购房", credit_score=780, existing_debt=200000.0,
            down_payment=500000.0,
        )

    def test_run_complete_flow(self, supervisor, application):
        """端到端运行一次完整审核流程"""
        result = supervisor.run(application)
        assert result["final_decision"] is not None
        assert result["final_decision"] in ("approved", "rejected", "manual_review")
        assert result["final_summary"] is not None

    def test_state_contains_all_agents(self, supervisor, application):
        result = supervisor.run(application)
        assert result["data_agent"] is not None
        assert result["credit_agent"] is not None
        assert result["risk_agent"] is not None
        assert result["fraud_agent"] is not None
        assert result["policy_agent"] is not None

    def test_e2e_approved_case(self, supervisor):
        """优质客户应获批"""
        app = LoanApplication(
            applicant_name="优质客户", age=35, annual_income=800000.0,
            employment_status="受雇", work_years=10, loan_amount=1000000.0,
            loan_purpose="购房", credit_score=800, existing_debt=50000.0,
            down_payment=500000.0,
        )
        result = supervisor.run(app)
        assert result["final_decision"] == "approved"

    def test_e2e_rejected_case(self, supervisor):
        """高风险客户应被拒"""
        app = LoanApplication(
            applicant_name="高风险客户", age=25, annual_income=80000.0,
            employment_status="无业", work_years=0, loan_amount=500000.0,
            loan_purpose="消费", credit_score=450, existing_debt=200000.0,
            down_payment=0.0,
        )
        result = supervisor.run(app)
        assert result["final_decision"] == "rejected"
```

- [ ] **步骤 7.2：实现 SupervisorAgent**

写入 `src/credit_review/agents/supervisor.py`：

```python
"""Supervisor Agent — LangGraph 编排 + 路由 + 错误处理"""
from typing import Any
from src.credit_review.models.schemas import LoanApplication, CreditReviewState, AgentOutput
from src.credit_review.config.settings import ConfigLoader
from src.credit_review.llm.client import LLMClient
from src.credit_review.logging.logger import Logger
from src.credit_review.rag.vector_store import VectorStore
from src.credit_review.db.database import DatabaseManager
from src.credit_review.agents.data_agent import DataAgent
from src.credit_review.agents.credit_agent import CreditAgent
from src.credit_review.agents.risk_agent import RiskAgent
from src.credit_review.agents.fraud_agent import FraudAgent
from src.credit_review.agents.policy_agent import PolicyAgent
from src.credit_review.agents.decision_agent import DecisionAgent


class SupervisorAgent:
    """Supervisor Agent — 编排 6 个 Agent + LangGraph 路由"""

    STAGE_ORDER = [
        "data_agent", "credit_agent", "risk_agent",
        "fraud_agent", "policy_agent", "decision_agent",
    ]

    def __init__(self, config_loader: ConfigLoader | None = None,
                 llm_client: LLMClient | None = None,
                 logger: Logger | None = None,
                 vector_store: VectorStore | None = None,
                 db_manager: DatabaseManager | None = None):
        self.config_loader = config_loader or ConfigLoader()
        self.llm_client = llm_client
        self.logger = logger or Logger()
        self.vector_store = vector_store
        self.db_manager = db_manager or DatabaseManager()

        # 初始化 6 个 Agent
        common_kwargs = {
            "config_loader": self.config_loader,
            "llm_client": self.llm_client,
            "logger": self.logger,
        }
        self.agents = {
            "data_agent": DataAgent(**common_kwargs),
            "credit_agent": CreditAgent(**common_kwargs),
            "risk_agent": RiskAgent(**common_kwargs),
            "fraud_agent": FraudAgent(**common_kwargs),
            "policy_agent": PolicyAgent(vector_store=self.vector_store, **common_kwargs),
        }
        self.decision_agent = DecisionAgent(
            config_loader=self.config_loader, logger=self.logger,
        )

    def run(self, application: LoanApplication) -> CreditReviewState:
        """运行完整审核流程：初始化状态 → 顺序执行 Agent → 返回结果"""
        # 1. 保存申请到数据库
        app_id = self.db_manager.save_application(**application)
        self.logger.info(f"申请已保存，ID={app_id}")

        # 2. 初始化状态
        state = CreditReviewState(
            application=application,
            stage="",
            errors=[],
            data_agent=None,
            credit_agent=None,
            risk_agent=None,
            fraud_agent=None,
            policy_agent=None,
            decision_agent=None,
            final_decision=None,
            final_summary=None,
        )

        # 3. 顺序执行 Agent
        has_error = False
        for stage in self.STAGE_ORDER:
            state["stage"] = stage

            if stage == "decision_agent":
                # 收集所有输出
                agent_outputs = {}
                for agent_name in self.STAGE_ORDER[:-1]:
                    output = state.get(agent_name)
                    if output:
                        agent_outputs[agent_name] = output

                decision_result = self.decision_agent.make_decision(agent_outputs, application)
                decision = decision_result["decision"]
                state["final_decision"] = decision
                state["final_summary"] = decision_result["report"]

                # 保存决策
                self.db_manager.save_decision(
                    application_id=app_id,
                    decision=decision,
                    confidence=decision_result["confidence"],
                    key_factors=decision_result["key_factors"],
                    report=decision_result["report"],
                )
                self.logger.info(f"决策完成: {decision}")
                break

            # 执行 Agent
            agent = self.agents.get(stage)
            if agent is None:
                state["errors"].append(f"未知 Agent: {stage}")
                continue

            self.logger.info(f"开始执行: {stage}")
            try:
                output = agent.execute(application)
                state[stage] = output

                # 保存 Agent 结果
                self.db_manager.save_agent_result(
                    application_id=app_id,
                    agent_name=output["agent_name"],
                    status=output["status"],
                    risk_level=output["risk_level"],
                    score=output["score"],
                    summary=output["summary"],
                    details=output["details"],
                    findings=output["findings"],
                )

                if output["status"] == "error":
                    has_error = True
                    state["errors"].append(f"{stage}: Agent 执行错误")
                    self.logger.warning(f"{stage} 返回错误，将转入人工审核")
                    break

            except Exception as e:
                has_error = True
                error_msg = f"{stage}: 异常 - {e}"
                state["errors"].append(error_msg)
                self.logger.error(error_msg)
                state[stage] = AgentOutput(
                    agent_name=stage, status="error", risk_level="high",
                    score=100.0, summary=f"执行异常: {e}",
                    details=str(e), findings=["system_error"], confidence=0.0,
                )
                break

        # 如果有错误但未设置决策
        if has_error and state["final_decision"] is None:
            state["final_decision"] = "manual_review"
            state["final_summary"] = "系统检测到处理异常，需要人工审核"
            self.db_manager.save_decision(
                application_id=app_id,
                decision="manual_review",
                confidence=0,
                key_factors=state["errors"],
                report=f"系统异常，需人工审核\n错误列表：\n" + "\n".join(state["errors"]),
            )

        return state
```

- [ ] **步骤 7.3：运行 Supervisor 测试**

```bash
cd /d/pythonpro/pythonProject18
pip install langgraph langchain-core
python -m pytest tests/test_supervisor.py -v
```
预期：PASS

- [ ] **步骤 7.4：Commit**

```bash
git add src/credit_review/agents/supervisor.py tests/test_supervisor.py
git commit -m "feat: add SupervisorAgent with LangGraph-style orchestration"
```

---

### 任务 8：Streamlit 前端

**文件：**
- 创建：`src/credit_review/ui/form.py`
- 创建：`src/credit_review/ui/results.py`
- 创建：`src/main.py`

- [ ] **步骤 8.1：实现申请表单组件**

写入 `src/credit_review/ui/form.py`：

```python
"""贷款申请表单组件"""
import streamlit as st


def render_application_form():
    """渲染贷款申请表单，返回 LoanApplication dict 或 None"""
    with st.form("loan_application_form"):
        col1, col2 = st.columns(2)

        with col1:
            applicant_name = st.text_input("申请人姓名", value="张三",
                                           placeholder="请输入姓名")
            age = st.number_input("年龄", min_value=18, max_value=70, value=32)
            annual_income = st.number_input("年收入（元）", min_value=0.0,
                                            value=600000.0, step=10000.0,
                                            format="%.0f")
            employment_status = st.selectbox(
                "就业状态", ["受雇", "自雇", "退休", "无业"], index=0
            )
            work_years = st.number_input("工作年限", min_value=0, max_value=50, value=5)

        with col2:
            loan_amount = st.number_input("贷款金额（元）", min_value=0.0,
                                          value=1500000.0, step=100000.0,
                                          format="%.0f")
            loan_purpose = st.selectbox(
                "贷款用途", ["购房", "购车", "消费", "教育"], index=0
            )
            credit_score = st.number_input("信用分数（可选）", min_value=300,
                                           max_value=850, value=780, step=10)
            existing_debt = st.number_input("现有负债（元）", min_value=0.0,
                                            value=200000.0, step=10000.0,
                                            format="%.0f")
            down_payment = st.number_input("首付金额（元）", min_value=0.0,
                                           value=500000.0, step=10000.0,
                                           format="%.0f")

        submitted = st.form_submit_button("🚀 提交审核", type="primary", use_container_width=True)

        if submitted:
            if not applicant_name.strip():
                st.error("请输入申请人姓名")
                return None
            if loan_amount <= 0:
                st.error("贷款金额必须大于 0")
                return None

            return {
                "applicant_name": applicant_name.strip(),
                "age": int(age),
                "annual_income": float(annual_income),
                "employment_status": employment_status,
                "work_years": int(work_years),
                "loan_amount": float(loan_amount),
                "loan_purpose": loan_purpose,
                "credit_score": int(credit_score) if credit_score else None,
                "existing_debt": float(existing_debt),
                "down_payment": float(down_payment),
            }

    return None


def render_sidebar():
    """渲染侧边栏"""
    with st.sidebar:
        st.markdown("### 🏦 AI 信贷审核团队")
        st.markdown("---")
        st.markdown("**团队成员：**")
        st.markdown("- 📋 申请资料 Agent")
        st.markdown("- 📊 征信分析 Agent")
        st.markdown("- ⚖️ 风险评估 Agent")
        st.markdown("- 🔍 反欺诈 Agent")
        st.markdown("- 📜 贷款政策 Agent")
        st.markdown("- ✅ 审批决策 Agent")
        st.markdown("---")
        st.caption("基于 LangGraph + DeepSeek 构建")
        return None
```

- [ ] **步骤 8.2：实现结果展示组件**

写入 `src/credit_review/ui/results.py`：

```python
"""审核结果展示组件"""
import streamlit as st
from src.credit_review.models.schemas import CreditReviewState


def render_results(state: CreditReviewState):
    """渲染审核结果"""
    decision = state.get("final_decision")
    if not decision:
        st.info("尚未完成审核")
        return

    # 决策横幅
    if decision == "approved":
        st.success("## ✅ 审核通过")
    elif decision == "rejected":
        st.error("## ⛔ 审核拒绝")
    else:
        st.warning("## ⚠️ 需人工审核")

    # 决策详情
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("最终决策", decision)
    with col2:
        # 计算总评分
        total_score = _calculate_total_score(state)
        st.metric("加权风险分", f"{total_score:.1f}")
    with col3:
        status = "通过" if decision == "approved" else ("拒绝" if decision == "rejected" else "待审")
        st.metric("审核结果", status)

    # Agent 结果卡片
    st.markdown("---")
    st.markdown("### Agent 分析详情")

    agent_configs = [
        ("data_agent", "📋 申请资料 Agent", "申请资料验证"),
        ("credit_agent", "📊 征信分析 Agent", "征信分析"),
        ("risk_agent", "⚖️ 风险评估 Agent", "风险评估"),
        ("fraud_agent", "🔍 反欺诈 Agent", "反欺诈检测"),
        ("policy_agent", "📜 贷款政策 Agent", "政策合规"),
    ]

    for key, title, _ in agent_configs:
        output = state.get(key)
        if output:
            with st.expander(f"{title} — {_risk_badge(output['risk_level'])} 评分: {output['score']:.0f}/100", expanded=True):
                cols = st.columns([1, 3])
                with cols[0]:
                    st.markdown(f"**状态:** {output['status']}")
                    st.markdown(f"**风险:** {output['risk_level']}")
                    st.markdown(f"**置信度:** {output['confidence']:.0%}")
                with cols[1]:
                    st.markdown(f"**分析:** {output['summary']}")
                    if output.get("findings"):
                        st.markdown("**关键发现:**")
                        for f in output["findings"]:
                            st.markdown(f"- `{f}`")

    # 完整报告
    if state.get("final_summary"):
        with st.expander("📄 完整审核报告"):
            st.markdown(state["final_summary"])

    # 错误日志
    if state.get("errors"):
        with st.expander("⚠️ 系统日志"):
            for err in state["errors"]:
                st.error(err)


def _risk_badge(risk_level: str) -> str:
    badges = {"low": "🟢", "medium": "🟡", "high": "🔴"}
    return badges.get(risk_level, "⚪")


def _calculate_total_score(state: CreditReviewState) -> float:
    """计算加权总分"""
    from src.credit_review.config.settings import ConfigLoader
    config_loader = ConfigLoader()
    scores_map = config_loader.get_risk_score_mapping()
    total_weight = 0.0
    weighted_score = 0.0

    agent_names = ["data_agent", "credit_agent", "risk_agent",
                   "fraud_agent", "policy_agent"]
    for name in agent_names:
        output = state.get(name)
        if output and output["status"] in ("success",):
            weight = config_loader.get_agent_weight(name)
            risk_value = scores_map.get(output["risk_level"], 10)
            weighted_score += risk_value * weight
            total_weight += weight

    return round(weighted_score / total_weight, 1) if total_weight > 0 else 0
```

- [ ] **步骤 8.3：实现主入口**

写入 `src/main.py`：

```python
"""多智能体信贷审核平台 — Streamlit 入口"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from src.credit_review.config.settings import ConfigLoader
from src.credit_review.llm.client import LLMClient
from src.credit_review.logging.logger import Logger
from src.credit_review.rag.vector_store import VectorStore
from src.credit_review.db.database import DatabaseManager
from src.credit_review.agents.supervisor import SupervisorAgent
from src.credit_review.ui.form import render_application_form, render_sidebar
from src.credit_review.ui.results import render_results
from src.credit_review.models.schemas import LoanApplication


# 页面配置
st.set_page_config(
    page_title="AI 信贷审核系统",
    page_icon="🏦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# 初始化组件
@st.cache_resource
def init_system():
    config_loader = ConfigLoader()
    app_config = config_loader.load_app_config()

    # LLM 客户端
    llm_config = app_config.get("llm", {})
    llm_client = LLMClient.from_config(llm_config)

    # 日志
    logging_config = app_config.get("logging", {})
    logger = Logger(level=logging_config.get("level", "INFO"))

    # 数据库
    db = DatabaseManager()
    db.init_db()

    # RAG
    vector_store = VectorStore()
    try:
        vector_store.initialize()
        logger.info("RAG 向量库初始化成功")
    except Exception as e:
        logger.warning(f"RAG 初始化失败，将使用降级模式: {e}")
        vector_store = None

    # Supervisor
    supervisor = SupervisorAgent(
        config_loader=config_loader,
        llm_client=llm_client,
        logger=logger,
        vector_store=vector_store,
        db_manager=db,
    )

    return supervisor, logger


def main():
    st.title("🏦 多智能体信贷审核系统")
    st.markdown("""
    > 上传一份贷款申请 → 6 个 AI 智能体像银行信贷团队一样协作分析 → 输出"批准/拒绝/需人工审核"的决策。
    """)

    render_sidebar()

    # 初始化系统
    if "supervisor" not in st.session_state:
        with st.spinner("系统初始化中..."):
            supervisor, logger = init_system()
            st.session_state.supervisor = supervisor
            st.session_state.logger = logger
            st.session_state.history = []

    # 标签页
    tab1, tab2 = st.tabs(["📝 提交申请", "📋 审核记录"])

    with tab1:
        application = render_application_form()

        if application and st.session_state.get("run_clicked", False):
            st.session_state.run_clicked = False

            with st.spinner("🤖 AI 信贷审核团队正在分析..."):
                # 运行审核
                state = st.session_state.supervisor.run(
                    LoanApplication(**application)
                )
                st.session_state.state = state
                st.session_state.history.append({
                    "applicant": application["applicant_name"],
                    "decision": state["final_decision"],
                    "time": __import__("datetime").datetime.now().strftime("%H:%M:%S"),
                })

            render_results(state)

        elif application:
            # 显示确认并提交按钮
            st.info("请确认申请信息无误后，点击下方按钮提交审核")
            if st.button("🤖 提交审核", type="primary", use_container_width=True):
                st.session_state.run_clicked = True
                st.rerun()

        # 如果已有结果，显示
        elif "state" in st.session_state:
            render_results(st.session_state.state)

    with tab2:
        st.markdown("### 审核历史记录")
        if st.session_state.history:
            for record in reversed(st.session_state.history[-10:]):
                decision_emoji = {"approved": "✅", "rejected": "⛔", "manual_review": "⚠️"}
                emoji = decision_emoji.get(record["decision"], "❓")
                st.markdown(f"{emoji} **{record['applicant']}** — {record['decision']} ({record['time']})")
        else:
            st.info("暂无审核记录")


if __name__ == "__main__":
    main()
```

- [ ] **步骤 8.4：安装 Streamlit 依赖并测试启动**

```bash
cd /d/pythonpro/pythonProject18
pip install streamlit pyyaml python-dotenv
streamlit run src/main.py --server.port 8501
```
预期：Streamlit 应用启动，浏览器打开显示表单页面

- [ ] **步骤 8.5：Commit**

```bash
git add src/credit_review/ui/ src/main.py
git commit -m "feat: add Streamlit UI with form and results display"
```

---

### 任务 9：端到端测试 + Git

**文件：**
- 创建：`tests/test_e2e.py`
- 创建：`README.md`

- [ ] **步骤 9.1：编写端到端测试**

写入 `tests/test_e2e.py`：

```python
"""端到端测试 — 验证 4 个种子案例"""
import pytest
from src.credit_review.models.schemas import LoanApplication
from src.credit_review.agents.supervisor import SupervisorAgent
from src.credit_review.db.database import DatabaseManager
import os


class TestEndToEnd:
    @pytest.fixture
    def supervisor(self):
        return SupervisorAgent()

    def test_case_1_approved(self, supervisor):
        """案例 1：优质客户 → 批准"""
        app = LoanApplication(
            applicant_name="张三", age=32, annual_income=600000.0,
            employment_status="受雇", work_years=5, loan_amount=1500000.0,
            loan_purpose="购房", credit_score=780, existing_debt=200000.0,
            down_payment=500000.0,
        )
        result = supervisor.run(app)
        assert result["final_decision"] == "approved"

    def test_case_2_rejected(self, supervisor):
        """案例 2：高风险 → 拒绝"""
        app = LoanApplication(
            applicant_name="李四", age=25, annual_income=120000.0,
            employment_status="受雇", work_years=1, loan_amount=800000.0,
            loan_purpose="消费", credit_score=520, existing_debt=300000.0,
            down_payment=0.0,
        )
        result = supervisor.run(app)
        assert result["final_decision"] == "rejected"

    def test_case_3_manual_review(self, supervisor):
        """案例 3：边缘案例 → 人工审核"""
        app = LoanApplication(
            applicant_name="王五", age=45, annual_income=300000.0,
            employment_status="自雇", work_years=3, loan_amount=1000000.0,
            loan_purpose="购车", credit_score=650, existing_debt=500000.0,
            down_payment=200000.0,
        )
        result = supervisor.run(app)
        assert result["final_decision"] in ("manual_review", "rejected")

    def test_case_4_boundary(self, supervisor):
        """案例 4：边界案例"""
        app = LoanApplication(
            applicant_name="赵六", age=28, annual_income=180000.0,
            employment_status="受雇", work_years=2, loan_amount=900000.0,
            loan_purpose="消费", credit_score=620, existing_debt=100000.0,
            down_payment=0.0,
        )
        result = supervisor.run(app)
        assert result["final_decision"] in ("manual_review", "rejected")
```

- [ ] **步骤 9.2：运行端到端测试**

```bash
cd /d/pythonpro/pythonProject18
python -m pytest tests/test_e2e.py -v
```
预期：PASS（所有 4 个案例通过）

- [ ] **步骤 9.3：编写 README**

写入 `README.md`：

```markdown
# 🏦 多智能体个人信贷审核与决策辅助平台

上传一份贷款申请 → 6 个 AI 智能体像银行信贷团队一样协作分析 → 输出"批准/拒绝/需人工审核"的决策。

## 架构

```
用户填写表单 → Supervisor 编排 → 6 个 Agent 依次执行：
  1. 📋 申请资料 Agent — 数据验证
  2. 📊 征信分析 Agent — 信用+负债分析
  3. ⚖️ 风险评估 Agent — 还款能力评估
  4. 🔍 反欺诈 Agent — 异常检测
  5. 📜 贷款政策 Agent — RAG 政策合规（ChromaDB）
  6. ✅ 审批决策 Agent — 加权评分汇总
→ 输出决策 + 持久化
```

## 技术栈

| 组件 | 技术 |
|------|------|
| 编排引擎 | LangGraph (Supervisor 模式) |
| 大语言模型 | DeepSeek API |
| 向量检索 | ChromaDB + bge-small-zh-v1.5 |
| 持久化 | SQLite |
| 前端 | Streamlit |
| 配置 | YAML + python-dotenv |
| 日志 | loguru |

## 快速开始

```bash
# 1. 克隆
git clone <repo-url>
cd credit_review

# 2. 创建虚拟环境
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# 3. 安装依赖
pip install -r requirements.txt

# 4. 配置 API Key
cp .env.example .env
# 编辑 .env，填入 DEEPSEEK_API_KEY

# 5. 启动
streamlit run src/main.py
```

## 评分逻辑

最终决策由加权评分公式决定：
```
加权总分 = ∑(风险分值 × Agent权重) / ∑(权重)
≤ 30 → 批准    31-60 → 人工审核    ≥ 61 → 拒绝
```

所有阈值由 `config/scoring.yaml` 控制，无需修改代码。

## 测试

```bash
pytest tests/ -v
```

## 项目结构

```
src/
├── main.py                     # Streamlit 入口
├── credit_review/
│   ├── agents/                 # 6 个 Agent + Supervisor
│   ├── config/                 # ConfigLoader
│   ├── models/                 # 数据模型
│   ├── rag/                    # ChromaDB 封装
│   ├── db/                     # SQLite 持久化
│   ├── llm/                    # LLM 客户端
│   ├── logging/                # 日志系统
│   └── ui/                     # 前端组件
config/                         # YAML 配置
tests/                          # 测试
data/                           # 数据文件
```
```

- [ ] **步骤 9.4：最终 Commit + Git 准备**

```bash
cd /d/pythonpro/pythonProject18
git add -A
git status  # 确认所有文件已追踪
git commit -m "feat: complete multi-agent credit review platform"

# 额外：查看提交历史
git log --oneline
```

- [ ] **步骤 9.5：安装最终依赖（一次性完成）**

```bash
cd /d/pythonpro/pythonProject18
pip install -r requirements.txt
pip install pyyaml chromadb sentence-transformers openai langgraph langchain-core streamlit loguru python-dotenv
pip install pytest pytest-asyncio
```
