"""反欺诈 Agent — 检测异常模式和潜在欺诈信号（集成工具查询）"""
from src.credit_review.agents.base import BaseAgent
from src.credit_review.models.schemas import LoanApplication
from src.credit_review.tools import call_tool


class FraudAgent(BaseAgent):
    """反欺诈 Agent（工具增强）"""

    def __init__(self, **kwargs):
        super().__init__(agent_name="fraud_agent", **kwargs)

    def _call_tools(self, application: LoanApplication) -> dict:
        """调用工具获取外部数据，增强反欺诈判断"""
        tool_results = {}

        if application.get("id_number"):
            tool_results["blacklist"] = call_tool(
                "check_blacklist", id_number=application["id_number"]
            )
            tool_results["multi_loan"] = call_tool(
                "check_multi_loan", id_number=application["id_number"]
            )

        if application.get("applicant_name") and application.get("id_number"):
            tool_results["identity"] = call_tool(
                "verify_identity",
                name=application["applicant_name"],
                id_number=application["id_number"],
            )

        tool_results["income"] = call_tool(
            "check_income",
            annual_income=application.get("annual_income", 0),
            employment_status=application.get("employment_status", ""),
            work_years=application.get("work_years", 0),
        )

        return tool_results

    def _call_llm(self, application, rule_result) -> str | None:
        """重写：调用工具后，将结果传入 LLM prompt（含 Token 监控）"""
        if self.llm_client is None:
            return None
        tool_data = self._call_tools(application)
        prompt = self._build_prompt(application, rule_result, tool_data)
        messages = [{"role": "user", "content": prompt}]
        result = self.llm_client.chat_with_usage(messages, max_retries=2)
        from src.credit_review.monitor import monitor
        monitor.current() and monitor.current().record_llm_call(
            agent_name=self.agent_name,
            usage={"prompt_tokens": result.get("prompt_tokens", 0),
                   "completion_tokens": result.get("completion_tokens", 0),
                   "total_tokens": result.get("total_tokens", 0)},
            duration_ms=result.get("duration_ms", 0),
        )
        return result.get("text")

    def _build_prompt(self, application, rule_result, tool_data: dict | None = None) -> str:
        """构建 LLM prompt：规则发现 + 工具查询结果"""
        findings_str = "、".join(rule_result["findings"]) if rule_result["findings"] else "无"

        tool_section = "\n## 外部数据查询结果\n"
        if tool_data:
            for key, val in tool_data.items():
                if isinstance(val, dict):
                    items = " | ".join(f"{k}={v}" for k, v in val.items())
                    tool_section += f"- {key}: {items}\n"
        else:
            tool_section += "- 无外部数据\n"

        return (
            f"请分析以下贷款申请的欺诈风险，重点关注异常模式、潜在欺诈信号和外部数据源。\n\n"
            f"## 申请数据\n"
            f"申请人：{application['applicant_name']}\n"
            f"年龄：{application['age']}\n"
            f"年收入：{application['annual_income']} 元\n"
            f"贷款金额：{application['loan_amount']} 元\n"
            f"贷款用途：{application['loan_purpose']}\n"
            f"现有负债：{application['existing_debt']} 元\n\n"
            f"## 规则引擎发现\n{findings_str}\n"
            f"{tool_section}\n"
            f"请对欺诈风险做出综合评估，结合外部数据判断是否存在欺诈嫌疑。\n"
            f"最后一行用 [RISK: high|medium|low] 标明你的风险判断。"
        )

    def _apply_rules(self, application: LoanApplication) -> dict:
        """反欺诈规则引擎"""
        findings = []

        age_income_age_max = int(self.config_loader.get_threshold("fraud_agent", "age_income_age_max"))
        age_income_income_min = float(self.config_loader.get_threshold("fraud_agent", "age_income_income_min"))
        if application["age"] < age_income_age_max and application["annual_income"] > age_income_income_min:
            findings.append("age_income_mismatch")

        monthly_income = application["annual_income"] / 12
        monthly_debt = application["existing_debt"] / 12 if application["existing_debt"] > 0 else 0
        debt_income_ratio = float(self.config_loader.get_threshold("fraud_agent", "debt_income_ratio"))
        if monthly_income > 0 and monthly_debt > 0 and (monthly_debt / monthly_income) > debt_income_ratio:
            findings.append("income_debt_reversal")

        loan_income_ratio_high = float(self.config_loader.get_threshold("fraud_agent", "loan_income_ratio_high"))
        if application["annual_income"] > 0 and (application["loan_amount"] / application["annual_income"]) > loan_income_ratio_high:
            findings.append("loan_amount_abnormal")

        downpayment_ratio_min = float(self.config_loader.get_threshold("fraud_agent", "downpayment_ratio_min"))
        if application["loan_purpose"] == "购房" and application["down_payment"] > 0 and application["loan_amount"] > 0:
            if (application["down_payment"] / application["loan_amount"]) < downpayment_ratio_min:
                findings.append("downpayment_too_low")

        multi_loan_ratio = float(self.config_loader.get_threshold("fraud_agent", "multi_loan_ratio"))
        if application["annual_income"] > 0 and (application["existing_debt"] / application["annual_income"]) > multi_loan_ratio:
            findings.append("multi_loan_signal")

        if application["age"] > 60:
            findings.append("high_age_long_term")

        trigger_count = len(findings)
        if trigger_count >= 2:
            risk_level, score = "high", 25
        elif trigger_count >= 1:
            risk_level, score = "medium", 10
        else:
            risk_level, score = "low", 0

        return {"risk_level": risk_level, "score": float(score), "findings": findings}
