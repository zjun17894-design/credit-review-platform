"""测试 Agent 基础类"""
import pytest
from unittest.mock import MagicMock
from src.credit_review.models.schemas import LoanApplication, AgentOutput
from src.credit_review.agents.base import BaseAgent


class ConcreteAgent(BaseAgent):
    """用于测试的 ConcreteAgent 实现"""

    def _validate_input(self, application) -> bool:
        return True

    def _apply_rules(self, application) -> dict:
        return {"risk_level": "low", "score": 0.0, "findings": ["test_ok"]}


def make_application(**overrides):
    """创建默认测试贷款申请"""
    data = {
        "applicant_name": "测试",
        "age": 30,
        "annual_income": 100000.0,
        "employment_status": "受雇",
        "work_years": 3,
        "loan_amount": 500000.0,
        "loan_purpose": "购车",
        "credit_score": 650,
        "existing_debt": 50000.0,
        "down_payment": 100000.0,
    }
    data.update(overrides)
    return LoanApplication(**data)


class TestBaseAgent:
    """测试 BaseAgent 模板方法模式"""

    @pytest.fixture
    def agent(self):
        """创建一个使用 mock config_loader 的 ConcreteAgent"""
        config_loader = MagicMock()
        config_loader.get_agent_config.return_value = {
            "weight": 1.0,
            "high_risk_rules": [],
            "medium_risk_rules": [],
        }
        return ConcreteAgent(
            agent_name="test_agent",
            config_loader=config_loader,
        )

    def test_execute_success(self, agent):
        """执行正常，status == "success"，agent_name == "test_agent" """
        result = agent.execute(make_application())
        assert result["status"] == "success"
        assert result["agent_name"] == "test_agent"

    def test_execute_with_llm(self, agent):
        """mock _call_llm 返回"LLM 分析结果"，验证 summary"""
        agent._call_llm = MagicMock(return_value="LLM 分析结果")
        result = agent.execute(make_application())
        assert result["summary"] == "LLM 分析结果"

    def test_execute_llm_fallback(self, agent):
        """mock _call_llm 返回 None，验证 summary 包含"规则评分" """
        agent._call_llm = MagicMock(return_value=None)
        result = agent.execute(make_application())
        assert "规则评分" in result["summary"]

    def test_get_agent_config(self, agent):
        """验证 get_agent_config() 返回 dict 含 weight"""
        config = agent.get_agent_config()
        assert "weight" in config

    def test_execute_validation_fail(self, agent):
        """mock _validate_input 返回 False，验证 status == "error" """
        agent._validate_input = MagicMock(return_value=False)
        result = agent.execute(make_application())
        assert result["status"] == "error"
