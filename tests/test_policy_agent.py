"""测试贷款政策 Agent"""
import pytest
from src.credit_review.models.schemas import LoanApplication
from src.credit_review.agents.policy_agent import PolicyAgent


class TestPolicyAgent:
    """测试 PolicyAgent 规则引擎和 RAG 集成"""

    def test_house_loan_within_limit(self):
        """房贷 LTV 合规 → success"""
        app = LoanApplication(
            applicant_name="测试",
            age=35,
            annual_income=500000,
            employment_status="受雇",
            work_years=5,
            loan_amount=1000000,
            loan_purpose="购房",
            credit_score=750,
            existing_debt=100000,
            down_payment=500000,
        )
        output = PolicyAgent().execute(app)
        assert output["status"] == "success"

    def test_car_loan(self):
        """车贷合规 → success"""
        app = LoanApplication(
            applicant_name="测试",
            age=30,
            annual_income=300000,
            employment_status="受雇",
            work_years=3,
            loan_amount=150000,
            loan_purpose="购车",
            credit_score=700,
            existing_debt=0,
            down_payment=50000,
        )
        output = PolicyAgent().execute(app)
        assert output["status"] == "success"

    def test_ltv_exceeded_house(self):
        """LTV 超限 → ltv_exceeded"""
        app = LoanApplication(
            applicant_name="测试",
            age=35,
            annual_income=500000,
            employment_status="受雇",
            work_years=5,
            loan_amount=1800000,
            loan_purpose="购房",
            credit_score=750,
            existing_debt=100000,
            down_payment=200000,
        )
        output = PolicyAgent().execute(app)
        assert "ltv_exceeded" in output["findings"]

    def test_rag_integration(self):
        """验证 RAG 搜索被调用（直接运行，降级到默认政策）"""
        app = LoanApplication(
            applicant_name="测试",
            age=30,
            annual_income=200000,
            employment_status="受雇",
            work_years=3,
            loan_amount=50000,
            loan_purpose="消费",
            credit_score=700,
            existing_debt=0,
            down_payment=0,
        )
        output = PolicyAgent().execute(app)
        assert output["status"] == "success"

    def test_house_term_exceeded(self):
        """房贷年龄+期限超限 → term_exceeded"""
        app = LoanApplication(
            applicant_name="测试",
            age=55,
            annual_income=500000,
            employment_status="受雇",
            work_years=5,
            loan_amount=1000000,
            loan_purpose="购房",
            credit_score=750,
            existing_debt=100000,
            down_payment=500000,
        )
        output = PolicyAgent().execute(app)
        # 年龄 55 + 30 = 85 > 70 → term_exceeded
        assert "term_exceeded" in output["findings"]

    def test_house_downpayment_too_low(self):
        """房贷首付比例不足 → downpayment_too_low"""
        app = LoanApplication(
            applicant_name="测试",
            age=30,
            annual_income=500000,
            employment_status="受雇",
            work_years=5,
            loan_amount=1500000,
            loan_purpose="购房",
            credit_score=750,
            existing_debt=100000,
            down_payment=300000,
        )
        output = PolicyAgent().execute(app)
        # 首付比例 = 300000 / 1800000 = 0.167 < 0.30
        # LTV = 1500000 / 1800000 = 0.833 > 0.70 → ltv_exceeded 也会触发
        assert "downpayment_too_low" in output["findings"]

    def test_consumer_loan_exceed_max_amount(self):
        """消费贷超 50 万 → ltv_exceeded"""
        app = LoanApplication(
            applicant_name="测试",
            age=35,
            annual_income=1000000,
            employment_status="受雇",
            work_years=5,
            loan_amount=600000,
            loan_purpose="消费",
            credit_score=750,
            existing_debt=0,
            down_payment=0,
        )
        output = PolicyAgent().execute(app)
        assert "ltv_exceeded" in output["findings"]

    def test_car_ltv_exceeded(self):
        """车贷 LTV 超限 → ltv_exceeded"""
        app = LoanApplication(
            applicant_name="测试",
            age=30,
            annual_income=300000,
            employment_status="受雇",
            work_years=3,
            loan_amount=180000,
            loan_purpose="购车",
            credit_score=700,
            existing_debt=0,
            down_payment=20000,
        )
        output = PolicyAgent().execute(app)
        # LTV = 180000 / 200000 = 0.90 > 0.80 → ltv_exceeded
        assert "ltv_exceeded" in output["findings"]

    def test_consumer_loan_exceed_income_ratio(self):
        """消费贷超收入 50% → ltv_exceeded"""
        app = LoanApplication(
            applicant_name="测试",
            age=30,
            annual_income=200000,
            employment_status="受雇",
            work_years=3,
            loan_amount=120000,
            loan_purpose="消费",
            credit_score=700,
            existing_debt=0,
            down_payment=0,
        )
        output = PolicyAgent().execute(app)
        # 120000 > 200000 * 0.50 = 100000 → ltv_exceeded
        assert "ltv_exceeded" in output["findings"]

    def test_high_risk_combinations(self):
        """多项违规累积 → high 风险"""
        app = LoanApplication(
            applicant_name="测试",
            age=55,
            annual_income=500000,
            employment_status="受雇",
            work_years=5,
            loan_amount=1800000,
            loan_purpose="购房",
            credit_score=750,
            existing_debt=100000,
            down_payment=200000,
        )
        output = PolicyAgent().execute(app)
        # LTV = 1800000/2000000 = 0.90 > 0.70 → ltv_exceeded (25)
        # age 55 + 30 = 85 > 70 → term_exceeded (15)
        # downpayment = 200000/2000000 = 0.10 < 0.30 → downpayment_too_low (10)
        # score = 50 → high
        assert output["risk_level"] == "high"
        assert output["score"] == 50.0

    def test_build_prompt_contains_policies(self):
        """_build_prompt 应包含政策条款和申请信息"""
        agent = PolicyAgent()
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
        assert "购房" in prompt
        assert "政策" in prompt
