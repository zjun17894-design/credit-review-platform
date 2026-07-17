"""测试审批决策 Agent"""
import pytest
from src.credit_review.models.schemas import AgentOutput
from src.credit_review.agents.decision_agent import DecisionAgent


class TestDecisionAgent:
    """测试 DecisionAgent 加权汇总和决策逻辑"""

    def test_approve_low_scores(self):
        """所有 Agent 低风险 → approved"""
        outputs = {
            "data_agent": AgentOutput(agent_name="data_agent", status="success", risk_level="low", score=0, summary="", details="", findings=[], confidence=0.9),
            "credit_agent": AgentOutput(agent_name="credit_agent", status="success", risk_level="low", score=0, summary="", details="", findings=[], confidence=0.9),
            "risk_agent": AgentOutput(agent_name="risk_agent", status="success", risk_level="low", score=0, summary="", details="", findings=[], confidence=0.9),
            "fraud_agent": AgentOutput(agent_name="fraud_agent", status="success", risk_level="low", score=0, summary="", details="", findings=[], confidence=0.9),
            "policy_agent": AgentOutput(agent_name="policy_agent", status="success", risk_level="low", score=0, summary="", details="", findings=[], confidence=0.9),
        }
        decision = DecisionAgent().make_decision(outputs)
        assert decision["decision"] == "approved"

    def test_reject_high_scores(self):
        """所有 Agent 高风险 → rejected"""
        outputs = {
            "data_agent": AgentOutput(agent_name="data_agent", status="success", risk_level="high", score=25, summary="", details="", findings=["age_out_of_range"], confidence=0.9),
            "credit_agent": AgentOutput(agent_name="credit_agent", status="success", risk_level="high", score=25, summary="", details="", findings=["credit_score_low"], confidence=0.9),
            "risk_agent": AgentOutput(agent_name="risk_agent", status="success", risk_level="high", score=25, summary="", details="", findings=["repayment_ability_low"], confidence=0.9),
            "fraud_agent": AgentOutput(agent_name="fraud_agent", status="success", risk_level="high", score=25, summary="", details="", findings=["income_debt_reversal"], confidence=0.9),
            "policy_agent": AgentOutput(agent_name="policy_agent", status="success", risk_level="high", score=25, summary="", details="", findings=["ltv_exceeded"], confidence=0.9),
        }
        decision = DecisionAgent().make_decision(outputs)
        assert decision["decision"] == "rejected"

    def test_manual_review_medium(self):
        """混合风险 → manual_review"""
        outputs = {
            "data_agent": AgentOutput(agent_name="data_agent", status="success", risk_level="low", score=0, summary="", details="", findings=[], confidence=0.9),
            "credit_agent": AgentOutput(agent_name="credit_agent", status="success", risk_level="medium", score=10, summary="", details="", findings=["credit_score_mid"], confidence=0.9),
            "risk_agent": AgentOutput(agent_name="risk_agent", status="success", risk_level="medium", score=10, summary="", details="", findings=["work_unstable"], confidence=0.9),
            "fraud_agent": AgentOutput(agent_name="fraud_agent", status="success", risk_level="low", score=0, summary="", details="", findings=[], confidence=0.9),
            "policy_agent": AgentOutput(agent_name="policy_agent", status="success", risk_level="low", score=0, summary="", details="", findings=[], confidence=0.9),
        }
        decision = DecisionAgent().make_decision(outputs)
        assert decision["decision"] == "manual_review"

    def test_error_agent_triggers_manual_review(self):
        """有 Agent 错误 → manual_review"""
        outputs = {
            "data_agent": AgentOutput(agent_name="data_agent", status="error", risk_level="high", score=75, summary="错误", details="", findings=[], confidence=0.0),
        }
        decision = DecisionAgent().make_decision(outputs)
        assert decision["decision"] == "manual_review"

    def test_report_contains_all_agents(self):
        """报告包含所有 Agent 信息"""
        outputs = {
            "data_agent": AgentOutput(agent_name="data_agent", status="success", risk_level="low", score=0, summary="正常", details="", findings=[], confidence=0.9),
            "credit_agent": AgentOutput(agent_name="credit_agent", status="success", risk_level="low", score=0, summary="正常", details="", findings=[], confidence=0.9),
            "risk_agent": AgentOutput(agent_name="risk_agent", status="success", risk_level="low", score=0, summary="正常", details="", findings=[], confidence=0.9),
            "fraud_agent": AgentOutput(agent_name="fraud_agent", status="success", risk_level="low", score=0, summary="正常", details="", findings=[], confidence=0.9),
            "policy_agent": AgentOutput(agent_name="policy_agent", status="success", risk_level="low", score=0, summary="正常", details="", findings=[], confidence=0.9),
        }
        decision = DecisionAgent().make_decision(outputs)
        assert "data_agent" in decision["report"]
