"""风险评估 Agent — 综合评估还款能力和收入稳定性"""
from src.credit_review.agents.base import BaseAgent
from src.credit_review.models.schemas import LoanApplication


class RiskAgent(BaseAgent):
    """风险评估 Agent

    4 个维度各占 25%，综合评分取平均：

    1. 收入负债比（25%）— 月负债 / 月收入
       - DTI ≤ 36% → 0分
       - DTI 36%-49% → 10分
       - DTI ≥ 50% → 25分

    2. 工作稳定性（25%）
       - 受雇 ≥ 2年 → 0分
       - 受雇 < 2年 → 10分（findings: "work_unstable"）
       - 自雇 → 10分（findings: "work_unstable"）
       - 退休/无业 → 25分（findings: "work_unstable"）

    3. 还款能力指数（25%）
       指数 = (年收入 × 0.4 - 年负债) / (月供 × 12)
       - ≥ 1.5 → 0分
       - 1.0-1.49 → 10分
       - < 1.0 → 25分（findings: "repayment_ability_low"）

    4. 贷款收入比（25%）— 贷款金额 / 年收入
       - ≤ 3× → 0分
       - 3-5× → 10分（findings: "loan_income_mid"）
       - > 5× → 25分（findings: "loan_income_high"）

    综合评分 = 4 个维度分的平均值
    risk_level：平均 < 10 → low, 10-24 → medium, ≥ 25 → high
    """

    def __init__(self, **kwargs):
        super().__init__(agent_name="risk_agent", **kwargs)

    def _apply_rules(self, application: LoanApplication) -> dict:
        """评分规则引擎"""
        findings = []
        dimension_scores = []

        # ── 读取阈值 ──────────────────────────────────────────
        # 还款能力指数阈值（risk_agent 自身配置）
        repayment_low = self.config_loader.get_threshold(
            "risk_agent", "repayment_ability_low"
        )
        repayment_high = self.config_loader.get_threshold(
            "risk_agent", "repayment_ability_high"
        )
        # 贷款收入比阈值（risk_agent 自身配置）
        loan_income_low = self.config_loader.get_threshold(
            "risk_agent", "loan_income_low"
        )
        loan_income_high = self.config_loader.get_threshold(
            "risk_agent", "loan_income_high"
        )
        # DTI 阈值（credit_agent 配置）
        dti_low = self.config_loader.get_threshold("credit_agent", "dti_low")
        dti_high = self.config_loader.get_threshold("credit_agent", "dti_high")

        # ── 维度 1：收入负债比（DTI）─────────────────────────
        monthly_income = application["annual_income"] / 12.0
        monthly_debt = application["existing_debt"] / 12.0

        if monthly_income > 0:
            dti_percent = (monthly_debt / monthly_income) * 100
        else:
            dti_percent = float("inf")

        if dti_percent >= dti_high:
            dti_score = 25
        elif dti_percent > dti_low:
            dti_score = 10
        else:
            dti_score = 0
        dimension_scores.append(dti_score)

        # ── 维度 2：工作稳定性 ──────────────────────────────
        status = application["employment_status"]
        work_years = application["work_years"]

        if status == "退休" or status == "无业":
            work_score = 25
            findings.append("work_unstable")
        elif status == "自雇":
            work_score = 10
            findings.append("work_unstable")
        elif status == "受雇" and work_years < 2:
            work_score = 10
            findings.append("work_unstable")
        else:
            work_score = 0  # 受雇 ≥ 2年
        dimension_scores.append(work_score)

        # ── 维度 3：还款能力指数 ──────────────────────────────
        monthly_payment = self._estimate_monthly_payment(application["loan_amount"])
        annual_debt = application["existing_debt"]
        annual_payment = monthly_payment * 12

        # 指数 = (年收入 × 0.4 - 年负债) / (月供 × 12)
        numerator = application["annual_income"] * 0.4 - annual_debt
        denominator = annual_payment

        if denominator > 0 and numerator >= 0:
            repayment_index = numerator / denominator
        elif denominator > 0 and numerator < 0:
            repayment_index = -1.0  # 负分子 → 肯定 < 1.0
        else:
            # 分母为 0（无贷款）→ 还款能力无限大
            repayment_index = float("inf")

        if repayment_index >= repayment_high:
            repayment_score = 0
        elif repayment_index >= repayment_low:
            repayment_score = 10
        else:
            repayment_score = 25
            findings.append("repayment_ability_low")
        dimension_scores.append(repayment_score)

        # ── 维度 4：贷款收入比 ──────────────────────────────
        annual_income = application["annual_income"]
        loan_amount = application["loan_amount"]

        if annual_income > 0:
            loan_income_ratio = loan_amount / annual_income
        else:
            loan_income_ratio = float("inf")

        if loan_income_ratio > loan_income_high:
            loan_income_score = 25
            findings.append("loan_income_high")
        elif loan_income_ratio > loan_income_low:
            loan_income_score = 10
            findings.append("loan_income_mid")
        else:
            loan_income_score = 0
        dimension_scores.append(loan_income_score)

        # ── 综合评分 ──────────────────────────────────────────
        avg_score = sum(dimension_scores) / len(dimension_scores)

        if avg_score >= 25:
            risk_level = "high"
        elif avg_score >= 10:
            risk_level = "medium"
        else:
            risk_level = "low"

        return {"risk_level": risk_level, "score": avg_score, "findings": findings}

    @staticmethod
    def _estimate_monthly_payment(
        loan_amount: float, annual_rate: float = 0.05, years: int = 30
    ) -> float:
        """等额本息月供计算（同 DataAgent 实现）

        M = P × [r(1+r)^n] / [(1+r)^n - 1]
        """
        if loan_amount <= 0:
            return 0.0
        monthly_rate = annual_rate / 12.0
        n_months = years * 12
        factor = (1 + monthly_rate) ** n_months
        return loan_amount * (monthly_rate * factor) / (factor - 1)

    def _build_prompt(self, application: LoanApplication, rule_result: dict) -> str:
        """构建 LLM prompt：请分析综合风险"""
        findings_str = "、".join(rule_result["findings"]) if rule_result["findings"] else "无"
        prompt = (
            f"请分析以下贷款申请的综合风险，重点关注还款能力和收入稳定性。\n\n"
            f"申请人：{application['applicant_name']}\n"
            f"年龄：{application['age']}\n"
            f"年收入：{application['annual_income']} 元\n"
            f"就业状态：{application['employment_status']}\n"
            f"工作年限：{application['work_years']} 年\n"
            f"贷款金额：{application['loan_amount']} 元\n"
            f"贷款用途：{application['loan_purpose']}\n"
            f"征信分数：{application.get('credit_score', '无')}\n"
            f"现有负债：{application['existing_debt']} 元\n"
            f"首付金额：{application['down_payment']} 元\n\n"
            f"规则引擎发现：{findings_str}\n\n"
            f"请对综合风险做出评估。\n"
            f"最后一行用 [RISK: high|medium|low] 标明你的风险判断。"
        )
        return prompt
