"""测试 LangGraph Supervisor 编排流程"""
import os
import pytest
from src.credit_review.models.schemas import LoanApplication
from src.credit_review.agents.supervisor import LangGraphSupervisor
from src.credit_review.db.database import DatabaseManager

# 使用项目 data 目录下的测试数据库
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TEST_DB_PATH = os.path.join(PROJECT_ROOT, "data", "test_supervisor.db")


class TestLangGraphSupervisor:
    """测试 LangGraph 端到端编排流程"""

    def setup_method(self):
        """每个测试前创建独立的测试数据库"""
        self.db = DatabaseManager(TEST_DB_PATH)
        self.db.init_db()

    def teardown_method(self):
        """每个测试后清理测试数据库"""
        try:
            from src.credit_review.db.database import DatabaseManager
        except ImportError:
            pass
        if os.path.exists(TEST_DB_PATH):
            try:
                os.remove(TEST_DB_PATH)
            except PermissionError:
                pass  # 数据库连接未关闭，跳过删除

    def test_run_complete_flow(self):
        """端到端跑一次完整流程"""
        app = LoanApplication(
            applicant_name="张三", age=32, annual_income=600000,
            employment_status="受雇", work_years=5, loan_amount=1500000,
            loan_purpose="购房", credit_score=780, existing_debt=200000,
            down_payment=500000,
        )
        result = LangGraphSupervisor(db_manager=self.db).run(app)
        assert result["final_decision"] is not None
        assert result["final_decision"] in ("approved", "rejected", "manual_review")

    def test_state_contains_all_results(self):
        """验证 state 包含所有 Agent 输出"""
        app = LoanApplication(
            applicant_name="测试", age=35, annual_income=500000,
            employment_status="受雇", work_years=8, loan_amount=1000000,
            loan_purpose="购房", credit_score=750, existing_debt=100000,
            down_payment=300000,
        )
        result = LangGraphSupervisor(db_manager=self.db).run(app)
        assert result["data_result"] is not None
        assert result["credit_result"] is not None
        assert result["risk_result"] is not None
        assert result["fraud_result"] is not None
        assert result["policy_result"] is not None
        assert result["final_decision"] is not None

    @pytest.fixture
    def approved_app(self):
        return LoanApplication(
            applicant_name="优质客户", age=35, annual_income=800000.0,
            employment_status="受雇", work_years=10, loan_amount=1000000.0,
            loan_purpose="购房", credit_score=800, existing_debt=50000.0,
            down_payment=500000.0,
        )

    def test_export_mermaid_returns_string(self, approved_app):
        """export_mermaid 应返回非空字符串"""
        graph_str = LangGraphSupervisor(db_manager=self.db).export_mermaid()
        assert isinstance(graph_str, str)
        assert len(graph_str) > 0
        assert "graph" in graph_str.lower() or "flowchart" in graph_str.lower() or "stateDiagram" in graph_str

    def test_export_mermaid_contains_agents(self, approved_app):
        """流程图应包含所有 Agent 节点名称"""
        graph_str = LangGraphSupervisor(db_manager=self.db).export_mermaid()
        assert "data_agent" in graph_str
        assert "policy_agent" in graph_str
        assert "decision_agent" in graph_str

    def test_print_ascii_graph(self, approved_app):
        """ASCII 图应包含关键节点"""
        result = LangGraphSupervisor(db_manager=self.db).print_ascii_graph()
        assert result is not None
        assert "data_agent" in result or "data" in result

    def test_e2e_approved_case(self):
        """优质客户应该获批"""
        app = LoanApplication(
            applicant_name="优质客户", age=35, annual_income=800000,
            employment_status="受雇", work_years=10, loan_amount=1000000,
            loan_purpose="购房", credit_score=800, existing_debt=50000,
            down_payment=500000,
        )
        result = LangGraphSupervisor(db_manager=self.db).run(app)
        assert result["final_decision"] == "approved"

    def test_e2e_rejected_case(self):
        """高风险客户应该被拒"""
        app = LoanApplication(
            applicant_name="高风险", age=25, annual_income=80000,
            employment_status="无业", work_years=0, loan_amount=500000,
            loan_purpose="消费", credit_score=450, existing_debt=200000,
            down_payment=0,
        )
        result = LangGraphSupervisor(db_manager=self.db).run(app)
        assert result["final_decision"] == "rejected"
