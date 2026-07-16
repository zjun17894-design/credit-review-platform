"""测试反欺诈 Agent"""
import pytest
from src.credit_review.models.schemas import LoanApplication
from src.credit_review.agents.fraud_agent import FraudAgent


class TestFraudAgent:
    """测试 FraudAgent 规则引擎"""

    def test_normal_no_fraud(self):
        """正常申请 → low risk"""
        app = LoanApplication(
            applicant_name="测试",
            age=35,
            annual_income=300000,
            employment_status="受雇",
            work_years=5,
            loan_amount=500000,
            loan_purpose="消费",
            credit_score=700,
            existing_debt=50000,
            down_payment=0,
        )
        output = FraudAgent().execute(app)
        assert output["status"] == "success"
        assert output["risk_level"] == "low"

    def test_age_income_mismatch(self):
        """年龄20收入60万 → age_income_mismatch"""
        app = LoanApplication(
            applicant_name="测试",
            age=20,
            annual_income=600000,
            employment_status="受雇",
            work_years=1,
            loan_amount=500000,
            loan_purpose="消费",
            credit_score=700,
            existing_debt=0,
            down_payment=0,
        )
        output = FraudAgent().execute(app)
        assert "age_income_mismatch" in output["findings"]

    def test_income_debt_reversal(self):
        """负债远远超过收入 → income_debt_reversal"""
        app = LoanApplication(
            applicant_name="测试",
            age=35,
            annual_income=120000,
            employment_status="受雇",
            work_years=3,
            loan_amount=200000,
            loan_purpose="消费",
            credit_score=650,
            existing_debt=500000,
            down_payment=0,
        )
        output = FraudAgent().execute(app)
        assert "income_debt_reversal" in output["findings"]

    def test_loan_amount_abnormal(self):
        """贷款金额 / 年收入 > 10× → loan_amount_abnormal"""
        # 年收入 5万，贷款 60万 → 12× > 10×
        app = LoanApplication(
            applicant_name="测试",
            age=35,
            annual_income=50000,
            employment_status="受雇",
            work_years=3,
            loan_amount=600000,
            loan_purpose="消费",
            credit_score=650,
            existing_debt=0,
            down_payment=0,
        )
        output = FraudAgent().execute(app)
        assert "loan_amount_abnormal" in output["findings"]

    def test_downpayment_too_low(self):
        """购房场景首付不足10% → downpayment_too_low"""
        # 购房，首付 1万，贷款 100万 → 首付比 = 1% < 10%
        app = LoanApplication(
            applicant_name="测试",
            age=35,
            annual_income=300000,
            employment_status="受雇",
            work_years=5,
            loan_amount=1000000,
            loan_purpose="购房",
            credit_score=700,
            existing_debt=50000,
            down_payment=10000,
        )
        output = FraudAgent().execute(app)
        assert "downpayment_too_low" in output["findings"]

    def test_multi_loan_signal(self):
        """现有负债 / 年收入 > 0.6 → multi_loan_signal"""
        # 年收入 10万，负债 20万 → 200% > 60%
        app = LoanApplication(
            applicant_name="测试",
            age=35,
            annual_income=100000,
            employment_status="受雇",
            work_years=5,
            loan_amount=300000,
            loan_purpose="消费",
            credit_score=700,
            existing_debt=200000,
            down_payment=0,
        )
        output = FraudAgent().execute(app)
        assert "multi_loan_signal" in output["findings"]

    def test_high_age_long_term(self):
        """年龄 > 60 → high_age_long_term"""
        app = LoanApplication(
            applicant_name="测试",
            age=65,
            annual_income=200000,
            employment_status="退休",
            work_years=30,
            loan_amount=300000,
            loan_purpose="消费",
            credit_score=700,
            existing_debt=0,
            down_payment=0,
        )
        output = FraudAgent().execute(app)
        assert "high_age_long_term" in output["findings"]

    def test_high_age_long_term_no_trigger_under_60(self):
        """年龄 ≤ 60 不触发 high_age_long_term"""
        app = LoanApplication(
            applicant_name="测试",
            age=60,
            annual_income=200000,
            employment_status="受雇",
            work_years=10,
            loan_amount=300000,
            loan_purpose="消费",
            credit_score=700,
            existing_debt=0,
            down_payment=0,
        )
        output = FraudAgent().execute(app)
        assert "high_age_long_term" not in output["findings"]

    def test_multiple_findings_high_risk(self):
        """触发 ≥2 项 → high risk + 25分"""
        # 年龄20收入60万 (age_income_mismatch) + 负债高 (multi_loan_signal)
        # age=20 < 22, income=600000 > 500000 → mismatch
        # debt=300000, income=200000, ratio=1.5 > 0.6 → multi_loan_signal
        app = LoanApplication(
            applicant_name="测试",
            age=20,
            annual_income=200000,
            employment_status="受雇",
            work_years=1,
            loan_amount=100000,
            loan_purpose="消费",
            credit_score=700,
            existing_debt=300000,
            down_payment=0,
        )
        output = FraudAgent().execute(app)
        assert output["risk_level"] == "high"
        assert output["score"] == 25.0
        assert len(output["findings"]) >= 2

    def test_single_finding_medium_risk(self):
        """触发 1 项 → medium risk + 10分"""
        # 仅触发 high_age_long_term
        app = LoanApplication(
            applicant_name="测试",
            age=65,
            annual_income=300000,
            employment_status="退休",
            work_years=30,
            loan_amount=100000,
            loan_purpose="消费",
            credit_score=700,
            existing_debt=0,
            down_payment=0,
        )
        output = FraudAgent().execute(app)
        assert output["risk_level"] == "medium"
        assert output["score"] == 10.0
        assert len(output["findings"]) == 1

    def test_income_debt_reversal_not_triggered(self):
        """负债在合理范围内 → 不触发 income_debt_reversal"""
        # 月负债 = 50000/12 ≈ 4167, 月收入 = 600000/12 = 50000
        # 4167 < 50000 × 0.8 → 不触发
        app = LoanApplication(
            applicant_name="测试",
            age=35,
            annual_income=600000,
            employment_status="受雇",
            work_years=5,
            loan_amount=500000,
            loan_purpose="消费",
            credit_score=700,
            existing_debt=50000,
            down_payment=0,
        )
        output = FraudAgent().execute(app)
        assert "income_debt_reversal" not in output["findings"]

    def test_downpayment_not_checked_for_consumption(self):
        """非购房场景不检查 downpayment_too_low"""
        # 消费贷款，down_payment=0 但不检查首付规则
        app = LoanApplication(
            applicant_name="测试",
            age=35,
            annual_income=300000,
            employment_status="受雇",
            work_years=5,
            loan_amount=500000,
            loan_purpose="消费",
            credit_score=700,
            existing_debt=50000,
            down_payment=0,
        )
        output = FraudAgent().execute(app)
        assert "downpayment_too_low" not in output["findings"]

    def test_build_prompt_contains_fields(self):
        """_build_prompt 应包含关键申请信息"""
        agent = FraudAgent()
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
        assert "欺诈风险" in prompt
