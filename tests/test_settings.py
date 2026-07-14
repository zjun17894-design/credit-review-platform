"""测试配置加载器"""
import pytest
from src.credit_review.config.settings import ConfigLoader


class TestConfigLoader:
    def setup_method(self):
        self.config = ConfigLoader()

    def test_load_app_config(self):
        """验证加载 app_config.yaml 中包含正确的应用名称"""
        app_config = self.config.load_app_config()
        assert app_config["app"]["name"] == "多智能体信贷审核平台"

    def test_load_scoring_config(self):
        """验证加载 scoring.yaml 中包含正确的决策阈值"""
        scoring_config = self.config.load_scoring_config()
        assert scoring_config["scoring"]["decision"]["approve_max_score"] == 30

    def test_get_threshold(self):
        """验证获取信用评分低阈值返回 650"""
        threshold = self.config.get_threshold("credit_agent", "credit_score_low")
        assert threshold == 650

    def test_get_agent_weight(self):
        """验证 risk_agent 权重为 2.0"""
        weight = self.config.get_agent_weight("risk_agent")
        assert weight == 2.0

    def test_get_risk_score_mapping(self):
        """验证风险等级映射：low=0, medium=10, high=25"""
        mapping = self.config.get_risk_score_mapping()
        assert mapping == {"low": 0, "medium": 10, "high": 25}
