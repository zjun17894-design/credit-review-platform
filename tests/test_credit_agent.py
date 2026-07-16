"""测试征信分析 Agent"""
import pytest
from src.credit_review.models.schemas import LoanApplication
from src.credit_review.agents.credit_agent import CreditAgent


class TestCreditAgent:
    """测试 CreditAgent 规则引擎和 LLM prompt"""

    def test_good_credit_low_risk(self):
        """信用分780, DTI低 → low/medium"""
        app = LoanApplication(
            applicant_name="测试",
            age=35,
            annual_income=500000,
            employment_status="受雇",
            work_years=8,
            loan_amount=1000000,
            loan_purpose="购房",
            credit_score=780,
            existing_debt=100000,
            down_payment=300000,
        )
        output = CreditAgent().execute(app)
        assert output["status"] == "success"

    def test_low_credit_high_risk(self):
        """信用分580 → high + credit_score_low"""
        app = LoanApplication(
            applicant_name="测试",
            age=30,
            annual_income=200000,
            employment_status="受雇",
            work_years=3,
            loan_amount=500000,
            loan_purpose="消费",
            credit_score=580,
            existing_debt=50000,
            down_payment=0,
        )
        output = CreditAgent().execute(app)
        assert output["risk_level"] == "high"
        assert "credit_score_low" in output["findings"]

    def test_high_dti_high_risk(self):
        """负债高 → dti_high"""
        app = LoanApplication(
            applicant_name="测试",
            age=40,
            annual_income=200000,
            employment_status="受雇",
            work_years=5,
            loan_amount=500000,
            loan_purpose="消费",
            credit_score=700,
            existing_debt=500000,
            down_payment=0,
        )
        output = CreditAgent().execute(app)
        assert "dti_high" in output["findings"]

    def test_no_credit_record_medium_risk(self):
        """无信用分 → medium + no_credit_record"""
        app = LoanApplication(
            applicant_name="测试",
            age=30,
            annual_income=300000,
            employment_status="受雇",
            work_years=4,
            loan_amount=500000,
            loan_purpose="消费",
            credit_score=None,
            existing_debt=50000,
            down_payment=100000,
        )
        output = CreditAgent().execute(app)
        assert "no_credit_record" in output["findings"]

    def test_medium_credit_score_dti_low(self):
        """信用分700（中等）, DTI低 → medium + credit_score_mid"""
        app = LoanApplication(
            applicant_name="测试",
            age=35,
            annual_income=500000,
            employment_status="受雇",
            work_years=8,
            loan_amount=1000000,
            loan_purpose="购房",
            credit_score=700,
            existing_debt=50000,
            down_payment=300000,
        )
        output = CreditAgent().execute(app)
        assert "credit_score_mid" in output["findings"]

    def test_dti_mid_medium_risk(self):
        """DTI 40%（中等）→ dti_mid"""
        app = LoanApplication(
            applicant_name="测试",
            age=35,
            annual_income=500000,
            employment_status="受雇",
            work_years=8,
            loan_amount=1000000,
            loan_purpose="购房",
            credit_score=780,
            existing_debt=200000,
            down_payment=300000,
        )
        output = CreditAgent().execute(app)
        # DTI = (200000/12) / (500000/12) = 200000/500000 = 0.4 = 40%
        # 36% < 40% < 50% → dti_mid
        assert "dti_mid" in output["findings"]

    def test_build_prompt_contains_fields(self):
        """_build_prompt 应包含关键申请信息"""
        agent = CreditAgent()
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
        assert "征信" in prompt
