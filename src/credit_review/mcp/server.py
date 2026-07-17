"""MCP 服务器 — 信贷审核工具集"""
import json
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("credit-tools", port=8100)

# ========== 模拟数据 ==========

_BLACKLIST = set()
_MULTI_LOAN_DB = {}  # id_number -> [loan_records]


def _init_mock_data():
    """初始化模拟数据"""
    # 黑名单（身份证号）
    _BLACKLIST.add("320101199001010011")
    _BLACKLIST.add("320101198506150022")

    # 多头借贷记录
    _MULTI_LOAN_DB["320101199001010011"] = [
        {"platform": "借呗", "amount": 50000, "status": "逾期"},
        {"platform": "微粒贷", "amount": 30000, "status": "正常"},
        {"platform": "京东金条", "amount": 20000, "status": "逾期"},
    ]
    _MULTI_LOAN_DB["320101198506150022"] = [
        {"platform": "美团借钱", "amount": 100000, "status": "正常"},
    ]
    _MULTI_LOAN_DB["110101199003071234"] = [
        {"platform": "借呗", "amount": 8000, "status": "正常"},
    ]


_init_mock_data()


# ========== 工具定义 ==========


@mcp.tool()
def check_blacklist(id_number: str, name: str) -> str:
    """查询身份证号是否在黑名单中

    Args:
        id_number: 身份证号
        name: 姓名

    Returns:
        JSON: {"in_blacklist": bool, "reason": str}
    """
    if id_number in _BLACKLIST:
        return json.dumps({
            "in_blacklist": True,
            "reason": "该身份证号涉及历史不良记录，已被列入风控黑名单",
        }, ensure_ascii=False)
    return json.dumps({
        "in_blacklist": False,
        "reason": "未在黑名单中发现该身份证号",
    }, ensure_ascii=False)


@mcp.tool()
def check_multi_loan(id_number: str) -> str:
    """查询多头借贷情况（同一身份证号在多个平台的贷款记录）

    Args:
        id_number: 身份证号

    Returns:
        JSON: {"platforms": int, "total_amount": float, "overdue_count": int, "detail": list}
    """
    records = _MULTI_LOAN_DB.get(id_number, [])
    if not records:
        return json.dumps({
            "platforms": 0,
            "total_amount": 0,
            "overdue_count": 0,
            "detail": [],
            "risk_level": "low",
        }, ensure_ascii=False)

    overdue = sum(1 for r in records if r["status"] == "逾期")
    total = sum(r["amount"] for r in records)
    risk = "high" if overdue >= 2 or total > 500000 else ("medium" if overdue > 0 else "low")

    return json.dumps({
        "platforms": len(records),
        "total_amount": total,
        "overdue_count": overdue,
        "detail": records,
        "risk_level": risk,
    }, ensure_ascii=False)


@mcp.tool()
def verify_identity(name: str, id_number: str) -> str:
    """核实姓名和身份证号是否匹配

    Args:
        name: 姓名
        id_number: 身份证号

    Returns:
        JSON: {"match": bool, "message": str}
    """
    # 模拟校验：18位身份证+姓名非空
    if len(id_number) != 18:
        return json.dumps({
            "match": False,
            "message": "身份证号格式不正确（应为 18 位）",
        }, ensure_ascii=False)

    if not name or len(name.strip()) < 2:
        return json.dumps({
            "match": False,
            "message": "姓名不能为空",
        }, ensure_ascii=False)

    # 模拟：特定身份证和姓名组合视为不匹配
    if id_number == "320101199001010011" and name == "李四":
        return json.dumps({
            "match": False,
            "message": "姓名与身份证号不匹配，请核实身份信息",
        }, ensure_ascii=False)

    return json.dumps({
        "match": True,
        "message": "身份信息核实通过",
    }, ensure_ascii=False)


@mcp.tool()
def check_income_consistency(name: str, annual_income: float, employment_status: str, work_years: int) -> str:
    """验证收入水平与职业背景是否匹配

    Args:
        name: 姓名
        annual_income: 年收入（元）
        employment_status: 就业状态（受雇/自雇/退休/无业）
        work_years: 工作年限

    Returns:
        JSON: {"consistent": bool, "suggestion": str}
    """
    issues = []

    # 受雇人员收入合理性判断
    if employment_status == "受雇":
        if annual_income > 2000000:
            issues.append("受雇人员年收入超过 200 万，与常规薪资水平不符")
        if work_years < 1 and annual_income > 300000:
            issues.append("工作不满 1 年但年收入超过 30 万，收入与工龄不匹配")
        if work_years > 40:
            issues.append("工作年限超过 40 年，请核实")

    elif employment_status == "无业" and annual_income > 0:
        issues.append("就业状态为无业但填报了收入，信息矛盾")

    elif employment_status == "退休" and annual_income > 500000:
        issues.append("退休状态年收入超过 50 万，请核实收入来源")

    if not issues:
        return json.dumps({
            "consistent": True,
            "suggestion": "收入水平与职业背景基本匹配",
        }, ensure_ascii=False)

    return json.dumps({
        "consistent": False,
        "suggestion": "；".join(issues),
    }, ensure_ascii=False)


if __name__ == "__main__":
    # 以 SSE 模式启动，监听 8100 端口
    # 运行：python src/credit_review/mcp/server.py
    mcp.run(transport="sse")
