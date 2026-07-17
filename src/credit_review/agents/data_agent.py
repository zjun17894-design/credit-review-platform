"""申请资料验证 Agent — 验证贷款申请数据的完整性和合理性"""
from src.credit_review.agents.base import BaseAgent
from src.credit_review.models.schemas import LoanApplication


class DataAgent(BaseAgent):
    """申请资料验证 Agent

    规则（阈值从 scoring.yaml 读取）：
    - 年龄 < 20 或 > 65 → high risk，findings 添加 "age_out_of_range"
    - 收入 < 月供 × 3 → high risk，findings 添加 "income_too_low"
      - 月供简化计算：等额本息，年利率 5%，期限 30 年
    - 就业状态为"无业" → medium risk，findings 添加 "unemployed"

    风险分值：high=25, medium=10, low=0
    """

    def __init__(self, **kwargs):
        super().__init__(agent_name="data_agent", **kwargs)

    def _apply_rules(self, application: LoanApplication) -> dict:
        """评分规则引擎"""
        findings = []
        risk_level = "low"

        # ── 读取阈值 ──────────────────────────────────────────
        age_min = int(self.config_loader.get_threshold("data_agent", "age_min"))
        age_max = int(self.config_loader.get_threshold("data_agent", "age_max"))
        ratio = self.config_loader.get_threshold(
            "data_agent", "income_monthly_payment_ratio"
        )

        # ── 规则 1：年龄校验 ──────────────────────────────────
        age = application["age"]
        if age < age_min or age > age_max:
            findings.append("age_out_of_range")
            risk_level = self._max_risk(risk_level, "high")

        # ── 规则 2：收入校验 ──────────────────────────────────
        monthly_payment = self._estimate_monthly_payment(application["loan_amount"])
        monthly_income = application["annual_income"] / 12.0
        if monthly_income < monthly_payment * ratio:
            findings.append("income_too_low")
            risk_level = self._max_risk(risk_level, "high")

        # ── 规则 3：就业状态校验 ──────────────────────────────
        if application["employment_status"] == "无业":
            findings.append("unemployed")
            risk_level = self._max_risk(risk_level, "medium")

        # ── 计算分值 ──────────────────────────────────────────
        score_mapping = {"low": 0, "medium": 10, "high": 25}
        score = float(score_mapping[risk_level])

        return {"risk_level": risk_level, "score": score, "findings": findings}

    @staticmethod
    def _max_risk(current: str, new: str) -> str:
        """返回两个风险等级中较高的那个"""
        order = {"low": 0, "medium": 1, "high": 2}
        return current if order[current] >= order[new] else new

    @staticmethod
    def _estimate_monthly_payment(
        loan_amount: float, annual_rate: float = 0.05, years: int = 30
    ) -> float:
        """等额本息月供计算

        M = P × [r(1+r)^n] / [(1+r)^n - 1]

        P: 贷款本金
        r: 月利率（年利率 / 12）
        n: 还款月数（年 × 12）
        """
        if loan_amount <= 0:
            return 0.0
        monthly_rate = annual_rate / 12.0
        n_months = years * 12
        factor = (1 + monthly_rate) ** n_months
        return loan_amount * (monthly_rate * factor) / (factor - 1)

    def _build_prompt(self, application: LoanApplication, rule_result: dict) -> str:
        """构建 LLM prompt：请分析数据质量"""
        findings_str = "、".join(rule_result["findings"]) if rule_result["findings"] else "无"
        prompt = (
            f"请分析以下贷款申请的数据质量，重点关注数据完整性和异常值。\n\n"
            f"申请人：{application['applicant_name']}\n"
            f"年龄：{application['age']}\n"
            f"年收入：{application['annual_income']} 元\n"
            f"就业状态：{application['employment_status']}\n"
            f"工作年限：{application['work_years']} 年\n"
            f"贷款金额：{application['loan_amount']} 元\n"
            f"贷款用途：{application['loan_purpose']}\n"
            f"征信分数：{application['credit_score']}\n"
            f"现有负债：{application['existing_debt']} 元\n"
            f"首付金额：{application['down_payment']} 元\n\n"
            f"规则引擎发现：{findings_str}\n\n"
            f"请对数据质量做出综合评估。\n"
            f"最后一行用 [RISK: high|medium|low] 标明你的风险判断。"
        )
        return prompt
