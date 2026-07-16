"""测试申请资料验证 Agent"""
import pytest
from src.credit_review.models.schemas import LoanApplication
from src.credit_review.agents.data_agent import DataAgent


class TestDataAgent:
    """测试 DataAgent 规则引擎和 LLM prompt"""

    def test_normal_application(self):
        """正常申请 → low risk"""
        app = LoanApplication(
            applicant_name="张三",
            age=32,
            annual_income=600000,
            employment_status="受雇",
            work_years=5,
            loan_amount=1500000,
            loan_purpose="购房",
            credit_score=780,
            existing_debt=200000,
            down_payment=500000,
        )
        output = DataAgent().execute(app)
        assert output["status"] == "success"

    def test_age_too_young_high_risk(self):
        """年龄 18 岁 → high risk + age_out_of_range"""
        app = LoanApplication(
            applicant_name="测试",
            age=18,
            annual_income=100000,
            employment_status="受雇",
            work_years=0,
            loan_amount=500000,
            loan_purpose="消费",
            credit_score=650,
            existing_debt=0,
            down_payment=0,
        )
        output = DataAgent().execute(app)
        assert output["risk_level"] == "high"
        assert "age_out_of_range" in output["findings"]

    def test_income_too_low_high_risk(self):
        """收入低贷款高 → income_too_low"""
        app = LoanApplication(
            applicant_name="测试",
            age=30,
            annual_income=60000,
            employment_status="受雇",
            work_years=2,
            loan_amount=1000000,
            loan_purpose="购房",
            credit_score=700,
            existing_debt=0,
            down_payment=200000,
        )
        output = DataAgent().execute(app)
        assert "income_too_low" in output["findings"]

    def test_unemployed_high_risk(self):
        """无业 → high risk（同时触发 income_too_low）"""
        app = LoanApplication(
            applicant_name="测试",
            age=40,
            annual_income=0,
            employment_status="无业",
            work_years=0,
            loan_amount=100000,
            loan_purpose="消费",
            credit_score=600,
            existing_debt=0,
            down_payment=0,
        )
        output = DataAgent().execute(app)
        assert output["risk_level"] == "high"

    def test_age_too_old_high_risk(self):
        """年龄 66 岁 → high risk + age_out_of_range"""
        app = LoanApplication(
            applicant_name="测试",
            age=66,
            annual_income=200000,
            employment_status="退休",
            work_years=30,
            loan_amount=300000,
            loan_purpose="消费",
            credit_score=700,
            existing_debt=0,
            down_payment=100000,
        )
        output = DataAgent().execute(app)
        assert output["risk_level"] == "high"
        assert "age_out_of_range" in output["findings"]

    def test_estimate_monthly_payment(self):
        """验证等额本息月供计算"""
        agent = DataAgent()
        # 贷款 100 万，年利率 5%，30 年
        # M = P * [r(1+r)^n] / [(1+r)^n - 1]
        # r = 0.05/12, n = 360
        payment = agent._estimate_monthly_payment(1000000)
        # 预期约 5368.22
        assert abs(payment - 5368.22) < 1.0

    def test_build_prompt_contains_fields(self):
        """_build_prompt 应包含关键申请信息"""
        agent = DataAgent()
        app = LoanApplication(
            applicant_name="张三",
            age=32,
            annual_income=600000,
            employment_status="受雇",
            work_years=5,
            loan_amount=1500000,
            loan_purpose="购房",
            credit_score=780,
            existing_debt=200000,
            down_payment=500000,
        )
        rule_result = {"risk_level": "low", "score": 0.0, "findings": []}
        prompt = agent._build_prompt(app, rule_result)
        assert "张三" in prompt
        assert "32" in prompt or "年龄" in prompt
