"""征信分析 Agent — 分析个人信用记录和负债情况"""
from src.credit_review.agents.base import BaseAgent
from src.credit_review.models.schemas import LoanApplication


class CreditAgent(BaseAgent):
    """征信分析 Agent

    规则（阈值从 scoring.yaml 读取）：
    1. 信用分检查：
       - 有信用分且 >= 750 → low
       - 有信用分且 650-749 → medium，findings 添加 "credit_score_mid"
       - 有信用分且 < 650 → high，findings 添加 "credit_score_low"
       - 无信用分 → medium，findings 添加 "no_credit_record"

    2. DTI（负债收入比）检查：
       - 月负债 = existing_debt / 12
       - 月收入 = annual_income / 12
       - DTI <= 36% → low
       - DTI 36%-49% → medium，findings 添加 "dti_mid"
       - DTI >= 50% → high，findings 添加 "dti_high"

    综合风险 = max(信用分等级, DTI等级)
    风险分值：high=25, medium=10, low=0
    """

    def __init__(self, **kwargs):
        super().__init__(agent_name="credit_agent", **kwargs)

    def _apply_rules(self, application: LoanApplication) -> dict:
        """评分规则引擎"""
        findings = []
        risk_level = "low"

        # ── 读取阈值 ──────────────────────────────────────────
        credit_score_low = int(
            self.config_loader.get_threshold("credit_agent", "credit_score_low")
        )
        credit_score_high = int(
            self.config_loader.get_threshold("credit_agent", "credit_score_high")
        )
        dti_low = self.config_loader.get_threshold("credit_agent", "dti_low")
        dti_high = self.config_loader.get_threshold("credit_agent", "dti_high")

        # ── 规则 1：信用分检查 ────────────────────────────────
        credit_score = application.get("credit_score")
        if credit_score is not None:
            if credit_score >= credit_score_high:
                credit_risk = "low"
            elif credit_score >= credit_score_low:
                credit_risk = "medium"
                findings.append("credit_score_mid")
            else:
                credit_risk = "high"
                findings.append("credit_score_low")
        else:
            credit_risk = "medium"
            findings.append("no_credit_record")

        risk_level = self._max_risk(risk_level, credit_risk)

        # ── 规则 2：DTI 检查 ──────────────────────────────────
        monthly_debt = application["existing_debt"] / 12.0
        monthly_income = application["annual_income"] / 12.0
        dti_ratio = monthly_debt / monthly_income if monthly_income > 0 else float("inf")
        dti_percent = dti_ratio * 100

        if dti_percent >= dti_high:
            dti_risk = "high"
            findings.append("dti_high")
        elif dti_percent > dti_low:
            dti_risk = "medium"
            findings.append("dti_mid")
        else:
            dti_risk = "low"

        risk_level = self._max_risk(risk_level, dti_risk)

        # ── 计算分值 ──────────────────────────────────────────
        score_mapping = {"low": 0, "medium": 10, "high": 25}
        score = float(score_mapping[risk_level])

        return {"risk_level": risk_level, "score": score, "findings": findings}

    @staticmethod
    def _max_risk(current: str, new: str) -> str:
        """返回两个风险等级中较高的那个"""
        order = {"low": 0, "medium": 1, "high": 2}
        return current if order[current] >= order[new] else new

    def _build_prompt(self, application: LoanApplication, rule_result: dict) -> str:
        """构建 LLM prompt：请分析信用风险"""
        findings_str = "、".join(rule_result["findings"]) if rule_result["findings"] else "无"
        prompt = (
            f"请分析以下贷款申请的信用风险，重点关注征信记录和负债情况。\n\n"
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
            f"请对信用风险做出综合评估。\n"
            f"最后一行用 [RISK: high|medium|low] 标明你的风险判断。"
        )
        return prompt
