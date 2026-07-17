"""反欺诈 Agent — 检测异常模式和潜在欺诈信号"""
from src.credit_review.agents.base import BaseAgent
from src.credit_review.models.schemas import LoanApplication


class FraudAgent(BaseAgent):
    """反欺诈 Agent

    6 条检测规则，每触发 1 条 +1 count：

    1. age_income_mismatch — 年龄 < 22 且 年收入 > 50万
    2. income_debt_reversal — 月负债 > 月收入 × 0.8
    3. loan_amount_abnormal — 贷款金额 / 年收入 > 10×
    4. downpayment_too_low — 购房场景，首付/贷款金额 < 10%
    5. multi_loan_signal — 现有负债 / 年收入 > 0.6
    6. high_age_long_term — 年龄 > 60 且贷款期限 > 10 年 (贷款期限按30年估算)

    综合判定：触发 0 项 → low, 触发 1 项 → medium, 触发 ≥2 项 → high
    风险分值：low=0, medium=10, high=25
    """

    def __init__(self, **kwargs):
        super().__init__(agent_name="fraud_agent", **kwargs)

    def _apply_rules(self, application: LoanApplication) -> dict:
        """反欺诈规则引擎"""
        findings = []

        # ── 读取阈值 ──────────────────────────────────────────
        age_income_age_max = int(
            self.config_loader.get_threshold("fraud_agent", "age_income_age_max")
        )
        age_income_income_min = self.config_loader.get_threshold(
            "fraud_agent", "age_income_income_min"
        )
        debt_income_ratio = self.config_loader.get_threshold(
            "fraud_agent", "debt_income_ratio"
        )
        loan_income_ratio_high = self.config_loader.get_threshold(
            "fraud_agent", "loan_income_ratio_high"
        )
        downpayment_ratio_min = self.config_loader.get_threshold(
            "fraud_agent", "downpayment_ratio_min"
        )
        multi_loan_ratio = self.config_loader.get_threshold(
            "fraud_agent", "multi_loan_ratio"
        )

        # ── 规则 1：年龄收入不匹配 ──────────────────────────
        # 年龄 < 22 且 年收入 > 50万
        if (
            application["age"] < age_income_age_max
            and application["annual_income"] > age_income_income_min
        ):
            findings.append("age_income_mismatch")

        # ── 规则 2：收入负债倒挂 ──────────────────────────────
        # 月负债 > 月收入 × 0.8
        monthly_income = application["annual_income"] / 12.0
        monthly_debt = application["existing_debt"] / 12.0
        if monthly_income > 0 and monthly_debt > monthly_income * debt_income_ratio:
            findings.append("income_debt_reversal")

        # ── 规则 3：贷款金额异常 ──────────────────────────────
        # 贷款金额 / 年收入 > 10×
        if (
            application["annual_income"] > 0
            and application["loan_amount"] / application["annual_income"]
            > loan_income_ratio_high
        ):
            findings.append("loan_amount_abnormal")

        # ── 规则 4：首付比例过低（购房场景）─────────────────
        # 购房场景，首付 / 贷款金额 < 10%
        if application["loan_purpose"] == "购房" and application["loan_amount"] > 0:
            downpayment_ratio = (
                application["down_payment"] / application["loan_amount"]
            )
            if downpayment_ratio < downpayment_ratio_min:
                findings.append("downpayment_too_low")

        # ── 规则 5：多头借贷信号 ──────────────────────────────
        # 现有负债 / 年收入 > 0.6
        if (
            application["annual_income"] > 0
            and application["existing_debt"] / application["annual_income"]
            > multi_loan_ratio
        ):
            findings.append("multi_loan_signal")

        # ── 规则 6：高龄长贷 ──────────────────────────────────
        # 年龄 > 60 且贷款期限 > 10 年 (贷款期限按30年估算)
        if application["age"] > 60:
            findings.append("high_age_long_term")

        # ── 综合判定 ──────────────────────────────────────────
        trigger_count = len(findings)

        if trigger_count == 0:
            risk_level = "low"
            score = 0.0
        elif trigger_count == 1:
            risk_level = "medium"
            score = 10.0
        else:
            risk_level = "high"
            score = 25.0

        return {"risk_level": risk_level, "score": score, "findings": findings}

    def _build_prompt(self, application: LoanApplication, rule_result: dict) -> str:
        """构建 LLM prompt：请分析反欺诈风险"""
        findings_str = "、".join(rule_result["findings"]) if rule_result["findings"] else "无"
        prompt = (
            f"请分析以下贷款申请的欺诈风险，重点关注异常模式和潜在欺诈信号。\n\n"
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
            f"请对欺诈风险做出综合评估。\n"
            f"最后一行用 [RISK: high|medium|low] 标明你的风险判断。"
        )
        return prompt
