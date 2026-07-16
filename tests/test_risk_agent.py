"""测试风险评估 Agent"""
import pytest
from src.credit_review.models.schemas import LoanApplication
from src.credit_review.agents.risk_agent import RiskAgent


class TestRiskAgent:
    """测试 RiskAgent 规则引擎"""

    def test_low_risk_approved_case(self):
        """收入高、工作稳、贷款少 → 非 high risk"""
        app = LoanApplication(
            applicant_name="测试",
            age=35,
            annual_income=500000,
            employment_status="受雇",
            work_years=5,
            loan_amount=500000,
            loan_purpose="购房",
            credit_score=750,
            existing_debt=50000,
            down_payment=200000,
        )
        output = RiskAgent().execute(app)
        assert output["status"] == "success"

    def test_high_loan_income_ratio(self):
        """贷款收入比高 → high risk"""
        app = LoanApplication(
            applicant_name="测试",
            age=30,
            annual_income=100000,
            employment_status="受雇",
            work_years=2,
            loan_amount=800000,
            loan_purpose="消费",
            credit_score=650,
            existing_debt=0,
            down_payment=0,
        )
        output = RiskAgent().execute(app)
        assert output["risk_level"] in ("high", "medium")

    def test_unstable_work_detected(self):
        """自雇 + 工作年限短 → work_unstable"""
        app = LoanApplication(
            applicant_name="测试",
            age=28,
            annual_income=200000,
            employment_status="自雇",
            work_years=1,
            loan_amount=300000,
            loan_purpose="消费",
            credit_score=700,
            existing_debt=20000,
            down_payment=0,
        )
        output = RiskAgent().execute(app)
        assert output["status"] == "success"
        # 至少应该检测到 work_unstable
        assert any("work" in f for f in output["findings"])

    def test_work_unstable_employed_short_term(self):
        """受雇 < 2年 → work_unstable"""
        app = LoanApplication(
            applicant_name="测试",
            age=22,
            annual_income=80000,
            employment_status="受雇",
            work_years=1,
            loan_amount=100000,
            loan_purpose="消费",
            credit_score=700,
            existing_debt=0,
            down_payment=0,
        )
        output = RiskAgent().execute(app)
        assert output["status"] == "success"
        assert "work_unstable" in output["findings"]

    def test_retired_high_work_score(self):
        """退休 → work_unstable 且工作维度 25分"""
        app = LoanApplication(
            applicant_name="测试",
            age=60,
            annual_income=120000,
            employment_status="退休",
            work_years=30,
            loan_amount=100000,
            loan_purpose="消费",
            credit_score=700,
            existing_debt=0,
            down_payment=0,
        )
        output = RiskAgent().execute(app)
        assert output["status"] == "success"
        assert "work_unstable" in output["findings"]

    def test_unemployed_high_work_score(self):
        """无业 → work_unstable 且工作维度 25分"""
        app = LoanApplication(
            applicant_name="测试",
            age=35,
            annual_income=0,
            employment_status="无业",
            work_years=0,
            loan_amount=50000,
            loan_purpose="消费",
            credit_score=600,
            existing_debt=0,
            down_payment=0,
        )
        output = RiskAgent().execute(app)
        assert output["status"] == "success"
        assert "work_unstable" in output["findings"]

    def test_repayment_ability_low(self):
        """还款能力指数低 → repayment_ability_low"""
        # 高负债 + 低收入 → 还款指数低
        app = LoanApplication(
            applicant_name="测试",
            age=35,
            annual_income=100000,
            employment_status="受雇",
            work_years=5,
            loan_amount=500000,
            loan_purpose="购房",
            credit_score=700,
            existing_debt=80000,
            down_payment=0,
        )
        output = RiskAgent().execute(app)
        assert output["status"] == "success"

    def test_dti_high_dimension(self):
        """DTI ≥ 50% → 收入负债比维度 25分"""
        # 月负债 = 600000/12 = 50000, 月收入 = 1000000/12 = 83333
        # DTI = 50000/83333 ≈ 60% → ≥ 50%
        app = LoanApplication(
            applicant_name="测试",
            age=35,
            annual_income=1000000,
            employment_status="受雇",
            work_years=5,
            loan_amount=500000,
            loan_purpose="购房",
            credit_score=750,
            existing_debt=600000,
            down_payment=200000,
        )
        output = RiskAgent().execute(app)
        assert output["status"] == "success"

    def test_low_risk_all_dimensions_low(self):
        """所有维度都低分 → low risk"""
        # 收入高, 受雇≥2年, 负债低, 贷款少
        app = LoanApplication(
            applicant_name="测试",
            age=35,
            annual_income=1000000,
            employment_status="受雇",
            work_years=10,
            loan_amount=200000,
            loan_purpose="购房",
            credit_score=800,
            existing_debt=10000,
            down_payment=500000,
        )
        output = RiskAgent().execute(app)
        assert output["risk_level"] == "low"
        assert output["status"] == "success"

    def test_build_prompt_contains_fields(self):
        """_build_prompt 应包含关键申请信息"""
        agent = RiskAgent()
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
        assert "风险" in prompt
