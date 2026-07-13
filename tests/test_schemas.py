"""测试数据模型"""
import pytest
from src.credit_review.models.schemas import LoanApplication, AgentOutput, CreditReviewState


class TestLoanApplication:
    def test_create_minimal(self):
        app = LoanApplication(
            applicant_name="张三",
            age=32,
            annual_income=600000.0,
            employment_status="受雇",
            work_years=5,
            loan_amount=1500000.0,
            loan_purpose="购房",
            credit_score=780,
            existing_debt=200000.0,
            down_payment=500000.0,
        )
        assert app["applicant_name"] == "张三"
        assert app["age"] == 32
        assert app["credit_score"] == 780
        assert app["loan_purpose"] == "购房"

    def test_create_without_optional(self):
        app = LoanApplication(
            applicant_name="李四",
            age=25,
            annual_income=120000.0,
            employment_status="受雇",
            work_years=1,
            loan_amount=800000.0,
            loan_purpose="消费",
            credit_score=None,
            existing_debt=300000.0,
            down_payment=0.0,
        )
        assert app["credit_score"] is None
        assert app["down_payment"] == 0.0

    def test_field_types(self):
        app = LoanApplication(
            applicant_name="测试", age=30, annual_income=100000.0,
            employment_status="自雇", work_years=3, loan_amount=500000.0,
            loan_purpose="购车", credit_score=650, existing_debt=50000.0,
            down_payment=100000.0,
        )
        assert isinstance(app["annual_income"], float)
        assert isinstance(app["age"], int)


class TestAgentOutput:
    def test_create_success(self):
        output = AgentOutput(
            agent_name="data_agent",
            status="success",
            risk_level="low",
            score=0.0,
            summary="数据完整",
            details="所有字段验证通过",
            findings=["年龄正常", "收入合理"],
            confidence=0.95,
        )
        assert output["risk_level"] == "low"
        assert output["score"] == 0.0

    def test_create_error(self):
        output = AgentOutput(
            agent_name="data_agent",
            status="error",
            risk_level="high",
            score=75.0,
            summary="数据异常",
            details="年龄超出范围",
            findings=["age_out_of_range"],
            confidence=0.8,
        )
        assert output["status"] == "error"


class TestCreditReviewState:
    def test_create_default(self):
        app = LoanApplication(
            applicant_name="王五", age=45, annual_income=300000.0,
            employment_status="自雇", work_years=3, loan_amount=1000000.0,
            loan_purpose="购车", credit_score=650, existing_debt=500000.0,
            down_payment=200000.0,
        )
        state = CreditReviewState(
            application=app, stage="", errors=[],
            data_agent=None, credit_agent=None, risk_agent=None,
            fraud_agent=None, policy_agent=None, decision_agent=None,
            final_decision=None, final_summary=None,
        )
        assert state["application"] == app
        assert state["stage"] == ""
        assert state["errors"] == []
        assert state["final_decision"] is None
