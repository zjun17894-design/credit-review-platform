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
    id_number: Optional[str]      # 身份证号（用于 MCP 工具查询）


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
