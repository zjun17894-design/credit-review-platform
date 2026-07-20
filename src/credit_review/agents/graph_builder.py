"""LangGraph 状态图构建 — 第 3 步：快速拒绝条件路由"""

import os
import time
from typing import Annotated, Optional, Literal
from typing_extensions import TypedDict
from langgraph.graph import StateGraph, END
import operator

from src.credit_review.models.schemas import LoanApplication, AgentOutput
from src.credit_review.config.settings import ConfigLoader
from src.credit_review.llm.client import LLMClient
from src.credit_review.logging.logger import Logger
from src.credit_review.db.database import DatabaseManager
from src.credit_review.agents.data_agent import DataAgent
from src.credit_review.agents.credit_agent import CreditAgent
from src.credit_review.agents.risk_agent import RiskAgent
from src.credit_review.agents.fraud_agent import FraudAgent
from src.credit_review.agents.policy_agent import PolicyAgent
from src.credit_review.agents.decision_agent import DecisionAgent


class ReviewState(TypedDict):
    """LangGraph 状态——与原来的 CreditReviewState 一一对应"""
    application: LoanApplication
    errors: Annotated[list[str], operator.add]  # 追加模式
    app_id: Optional[int]
    data_result: Optional[AgentOutput]
    credit_result: Optional[AgentOutput]
    risk_result: Optional[AgentOutput]
    fraud_result: Optional[AgentOutput]
    policy_result: Optional[AgentOutput]
    final_decision: Optional[Literal["approved", "rejected", "manual_review"]]


def _get_project_root() -> str:
    """获取项目根目录路径"""
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))


def _get_default_db_manager() -> DatabaseManager:
    """创建默认的 DatabaseManager（使用项目 data 目录）"""
    db_path = os.path.join(_get_project_root(), "data", "credit_review.db")
    dm = DatabaseManager(db_path)
    dm.init_db()
    return dm


def _save_agent_result_to_db(db_manager, app_id: int, result: AgentOutput, duration_ms: float = 0):
    """统一保存 agent 结果到数据库"""
    db_manager.save_agent_result(
        application_id=app_id,
        agent_name=result["agent_name"],
        status=result["status"],
        risk_level=result["risk_level"],
        score=result["score"],
        summary=result.get("summary", ""),
        details=result.get("details", ""),
        findings=result.get("findings", []),
        duration_ms=duration_ms,
    )


def _make_error_output(agent_name: str, error: Exception) -> AgentOutput:
    """创建错误输出"""
    return AgentOutput(
        agent_name=agent_name,
        status="error",
        risk_level="high",
        score=100.0,
        summary=f"执行异常: {error}",
        details=str(error),
        findings=["system_error"],
        confidence=0.0,
    )


def build_graph(config_loader=None, llm_client=None, logger=None,
                db_manager=None, checkpointer=None) -> StateGraph:
    """
    构建 LangGraph 状态图。

    第 3 步：前 4 个 Agent 并行执行 + 快速拒绝条件路由
    DataAgent → 扇出到 CreditAgent / RiskAgent / FraudAgent → 汇聚到 synchronizer 屏障
    → 全部完成后进入 PolicyAgent → fast_reject_check → (满足条件) END
                                                    ↘ (不满足) → DecisionAgent → END

    Args:
        config_loader: 配置加载器
        llm_client: LLM 客户端
        logger: 日志器
        db_manager: 数据库管理器
        checkpointer: 可选，LangGraph 检查点器

    Returns:
        编译后的 StateGraph
    """
    config_loader = config_loader or ConfigLoader()
    logger = logger or Logger()
    db_manager = db_manager or _get_default_db_manager()
    # llm_client 允许为 None（降级模式）

    # Agent 工厂——通过闭包注入依赖
    # 每个节点函数接收 state，返回部分状态更新

    def run_data_agent(state: ReviewState) -> dict:
        """DataAgent 节点"""
        try:
            _st = time.time()
            agent = DataAgent(config_loader=config_loader, llm_client=llm_client, logger=logger)
            result = agent.execute(state["application"])
            _dur = (time.time() - _st) * 1000
            # 保存到数据库
            if state.get("app_id"):
                _save_agent_result_to_db(db_manager, state["app_id"], result, duration_ms=_dur)
            return {"data_result": result}
        except Exception as e:
            logger.error(f"DataAgent 异常: {e}")
            error_result = _make_error_output("data_agent", e)
            return {"data_result": error_result, "errors": [f"data_agent: {e}"]}

    def run_credit_agent(state: ReviewState) -> dict:
        """CreditAgent 节点"""
        try:
            _st = time.time()
            agent = CreditAgent(config_loader=config_loader, llm_client=llm_client, logger=logger)
            result = agent.execute(state["application"])
            _dur = (time.time() - _st) * 1000
            if state.get("app_id"):
                _save_agent_result_to_db(db_manager, state["app_id"], result, duration_ms=_dur)
            return {"credit_result": result}
        except Exception as e:
            logger.error(f"CreditAgent 异常: {e}")
            error_result = _make_error_output("credit_agent", e)
            return {"credit_result": error_result, "errors": [f"credit_agent: {e}"]}

    def run_risk_agent(state: ReviewState) -> dict:
        """RiskAgent 节点"""
        try:
            _st = time.time()
            agent = RiskAgent(config_loader=config_loader, llm_client=llm_client, logger=logger)
            result = agent.execute(state["application"])
            _dur = (time.time() - _st) * 1000
            if state.get("app_id"):
                _save_agent_result_to_db(db_manager, state["app_id"], result, duration_ms=_dur)
            return {"risk_result": result}
        except Exception as e:
            logger.error(f"RiskAgent 异常: {e}")
            error_result = _make_error_output("risk_agent", e)
            return {"risk_result": error_result, "errors": [f"risk_agent: {e}"]}

    def run_fraud_agent(state: ReviewState) -> dict:
        """FraudAgent 节点"""
        try:
            _st = time.time()
            agent = FraudAgent(config_loader=config_loader, llm_client=llm_client, logger=logger)
            result = agent.execute(state["application"])
            _dur = (time.time() - _st) * 1000
            if state.get("app_id"):
                _save_agent_result_to_db(db_manager, state["app_id"], result, duration_ms=_dur)
            return {"fraud_result": result}
        except Exception as e:
            logger.error(f"FraudAgent 异常: {e}")
            error_result = _make_error_output("fraud_agent", e)
            return {"fraud_result": error_result, "errors": [f"fraud_agent: {e}"]}

    def run_policy_agent(state: ReviewState) -> dict:
        """PolicyAgent 节点（带 RAG）"""
        try:
            _st = time.time()
            agent = PolicyAgent(config_loader=config_loader, llm_client=llm_client,
                               logger=logger)
            result = agent.execute(state["application"])
            _dur = (time.time() - _st) * 1000
            if state.get("app_id"):
                _save_agent_result_to_db(db_manager, state["app_id"], result, duration_ms=_dur)
            return {"policy_result": result}
        except Exception as e:
            logger.error(f"PolicyAgent 异常: {e}")
            error_result = _make_error_output("policy_agent", e)
            return {"policy_result": error_result, "errors": [f"policy_agent: {e}"]}

    def run_fast_reject_check(state: ReviewState) -> dict:
        """快速拒绝检查节点——5 条快速拒绝规则，优先级从高到低"""
        policy = state.get("policy_result")
        fraud = state.get("fraud_result")
        app = state["application"]

        # 规则 1：购房且首付 <= 0 → LTV >= 100% → 套现嫌疑
        if app.get("loan_purpose") == "购房":
            down_payment = app.get("down_payment", 0) or 0
            if down_payment <= 0:
                return {"final_decision": "rejected"}

        # 规则 2：FraudAgent findings >= 2
        if fraud and len(fraud.get("findings", [])) >= 2:
            return {"final_decision": "rejected"}

        # 规则 3：PolicyAgent score >= 40
        if policy and policy.get("score", 0) >= 40:
            return {"final_decision": "rejected"}

        # 规则 4：前四个 Agent 中 >= 2 个 high
        high_count = 0
        for key in ["data_result", "credit_result", "risk_result", "fraud_result"]:
            result = state.get(key)
            if result and result.get("risk_level") == "high":
                high_count += 1
        if high_count >= 2:
            return {"final_decision": "rejected"}

        # 规则 5：以上都不满足，不设置 final_decision，让 DecisionAgent 处理
        return {}

    def run_decision_agent(state: ReviewState) -> dict:
        """DecisionAgent 节点——汇总前 5 个结果"""
        try:
            agent = DecisionAgent(config_loader=config_loader, logger=logger)
            # 收集前 5 个 Agent 的输出，映射 _result -> _agent 名称
            outputs = {}
            name_map = {
                "data_result": "data_agent",
                "credit_result": "credit_agent",
                "risk_result": "risk_agent",
                "fraud_result": "fraud_agent",
                "policy_result": "policy_agent",
            }
            for result_key, agent_name in name_map.items():
                val = state.get(result_key)
                if val:
                    outputs[agent_name] = val
            decision_result = agent.make_decision(outputs, application=state["application"])

            # 保存决策
            if state.get("app_id"):
                db_manager.save_decision(
                    application_id=state["app_id"],
                    decision=decision_result["decision"],
                    confidence=decision_result["confidence"],
                    key_factors=decision_result["key_factors"],
                    report=decision_result["report"],
                )

            return {"final_decision": decision_result["decision"]}
        except Exception as e:
            logger.error(f"DecisionAgent 异常: {e}")
            return {"final_decision": "manual_review", "errors": [f"decision_agent: {e}"]}

    # 构建 StateGraph
    workflow = StateGraph(ReviewState)

    # 添加节点
    workflow.add_node("data_agent", run_data_agent)
    workflow.add_node("credit_agent", run_credit_agent)
    workflow.add_node("risk_agent", run_risk_agent)
    workflow.add_node("fraud_agent", run_fraud_agent)
    workflow.add_node("policy_agent", run_policy_agent)
    workflow.add_node("fast_reject_check", run_fast_reject_check)
    workflow.add_node("decision_agent", run_decision_agent)

    # 新增：同步屏障节点——什么也不做，只负责触发条件路由
    def barrier_node(state: ReviewState) -> dict:
        """空节点，用于汇聚 4 个并行 Agent 的完成信号"""
        return {}
    workflow.add_node("synchronizer", barrier_node)

    # === 第 2 步：前 4 个 Agent 并行执行 ===
    # 入口从 data_agent 开始
    workflow.set_entry_point("data_agent")

    # data_agent 扇出到 credit_agent, risk_agent, fraud_agent, synchronizer
    def route_from_data_agent(state):
        """从 data_agent 出发：扇出到其他 3 个 Agent，同时自己也去 synchronizer"""
        return ["credit_agent", "risk_agent", "fraud_agent", "synchronizer"]

    workflow.add_conditional_edges(
        "data_agent",
        route_from_data_agent,
    )

    # credit/risk/fraud 完成后汇聚到 synchronizer
    workflow.add_edge("credit_agent", "synchronizer")
    workflow.add_edge("risk_agent", "synchronizer")
    workflow.add_edge("fraud_agent", "synchronizer")

    # synchronizer 条件判断：是否全部完成
    def route_after_barrier(state):
        """屏障路由器——4 个 Agent 全部完成才进入 policy_agent"""
        all_keys = ["data_result", "credit_result", "risk_result", "fraud_result"]
        if all(state.get(k) is not None for k in all_keys):
            return "policy_agent"
        return "__end__"

    workflow.add_conditional_edges(
        "synchronizer",
        route_after_barrier,
        {"policy_agent": "policy_agent", "__end__": "__end__"},
    )

    # 第 3 步：PolicyAgent 后加入快速拒绝检查
    workflow.add_edge("policy_agent", "fast_reject_check")

    # 快速拒绝条件路由：满足条件（final_decision 被设置）则 END，否则进入 DecisionAgent
    workflow.add_conditional_edges(
        "fast_reject_check",
        lambda state: "__end__" if state.get("final_decision") else "decision_agent",
        {"decision_agent": "decision_agent", "__end__": "__end__"},
    )

    workflow.add_edge("decision_agent", END)

    return workflow.compile(checkpointer=checkpointer)
