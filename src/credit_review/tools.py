"""工具服务 — 供 Agent 调用的外部数据查询接口

启动：uvicorn src.credit_review.tools:app --port 8101
调用：POST http://localhost:8101/{tool_name}  json={args}
"""
import json
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="信贷审核工具服务", version="0.1.0")

# ========== 模拟数据 ==========
_BLACKLIST = {"320101199001010011", "320101198506150022"}
_MULTI_LOAN_DB = {
    "320101199001010011": [
        {"platform": "借呗", "amount": 50000, "status": "逾期"},
        {"platform": "微粒贷", "amount": 30000, "status": "正常"},
        {"platform": "京东金条", "amount": 20000, "status": "逾期"},
    ],
    "320101198506150022": [
        {"platform": "美团借钱", "amount": 100000, "status": "正常"},
    ],
    "110101199003071234": [
        {"platform": "借呗", "amount": 8000, "status": "正常"},
    ],
}


# ========== 工具定义 ==========


@app.get("/")
def root():
    return {"service": "信贷审核工具服务", "version": "0.1.0"}


@app.post("/check_blacklist")
def check_blacklist(data: dict):
    """查询身份证号是否在黑名单中"""
    id_number = data.get("id_number", "")
    in_list = id_number in _BLACKLIST
    return {
        "in_blacklist": in_list,
        "reason": "该身份证号已被列入风控黑名单" if in_list else "未在黑名单中发现该身份证号",
        "source": "tools:check_blacklist",
    }


@app.post("/check_multi_loan")
def check_multi_loan(data: dict):
    """查询多头借贷情况"""
    id_number = data.get("id_number", "")
    records = _MULTI_LOAN_DB.get(id_number, [])
    if not records:
        return {"platforms": 0, "total_amount": 0, "overdue_count": 0, "risk_level": "low", "source": "tools:check_multi_loan"}

    overdue = sum(1 for r in records if r["status"] == "逾期")
    total = sum(r["amount"] for r in records)
    risk = "high" if overdue >= 2 or total > 500000 else ("medium" if overdue > 0 else "low")

    return {"platforms": len(records), "total_amount": total, "overdue_count": overdue, "detail": records, "risk_level": risk, "source": "tools:check_multi_loan"}


@app.post("/verify_identity")
def verify_identity(data: dict):
    """核实姓名和身份证号是否匹配"""
    name = data.get("name", "")
    id_number = data.get("id_number", "")

    if len(id_number) != 18:
        return {"match": False, "message": "身份证号格式不正确（应为 18 位）", "source": "tools:verify_identity"}

    if id_number == "320101199001010011" and name == "李四":
        return {"match": False, "message": "姓名与身份证号不匹配", "source": "tools:verify_identity"}

    return {"match": True, "message": "身份信息核实通过", "source": "tools:verify_identity"}


@app.post("/check_income")
def check_income(data: dict):
    """验证收入水平与职业背景是否匹配"""
    annual_income = data.get("annual_income", 0)
    employment_status = data.get("employment_status", "")
    work_years = data.get("work_years", 0)
    issues = []

    if employment_status == "受雇":
        if annual_income > 2000000:
            issues.append("受雇人员年收入超过 200 万，与常规薪资水平不符")
        if work_years < 1 and annual_income > 300000:
            issues.append("工作不满 1 年但年收入超过 30 万，收入与工龄不匹配")
    elif employment_status == "无业" and annual_income > 0:
        issues.append("就业状态为无业但填报了收入，信息矛盾")
    elif employment_status == "退休" and annual_income > 500000:
        issues.append("退休状态年收入超过 50 万，请核实收入来源")

    return {
        "consistent": len(issues) == 0,
        "suggestion": "收入水平与职业背景基本匹配" if not issues else "；".join(issues),
        "source": "tools:check_income",
    }


# ========== 快捷导入 ==========

TOOLS_MAP = {
    "check_blacklist": check_blacklist,
    "check_multi_loan": check_multi_loan,
    "verify_identity": verify_identity,
    "check_income": check_income,
}


def call_tool(tool_name: str, **kwargs) -> dict:
    """直接调用工具（不经过 HTTP），供 Agent 内联使用"""
    fn = TOOLS_MAP.get(tool_name)
    if not fn:
        return {"error": f"Unknown tool: {tool_name}"}
    result = fn(kwargs)
    return result
