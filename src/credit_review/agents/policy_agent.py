"""贷款政策 Agent（RAG 集成）"""
from src.credit_review.agents.base import BaseAgent
from src.credit_review.models.schemas import LoanApplication
from src.credit_review.rag.vector_store import VectorStore


class PolicyAgent(BaseAgent):
    """贷款政策 Agent（RAG 集成）

    通过 RAG 检索贷款政策条款，结合规则引擎判断贷款合规性。

    规则概要（阈值从 scoring.yaml 读取）：
    - 购房：LTV ≤ 70%、年龄+期限 ≤ 70、首付 ≥ 30%
    - 购车：LTV ≤ 80%、首付 ≥ 20%
    - 消费：金额 ≤ 50万、金额 ≤ 年收入 × 50%
    """

    def __init__(self, vector_store=None, **kwargs):
        super().__init__(agent_name="policy_agent", **kwargs)
        self.vector_store = vector_store

    def _search_policies(self, application) -> list[str]:
        """RAG 检索相关政策条款

        降级策略：
        1. 如果 self.vector_store 为 None，尝试懒初始化 VectorStore()
        2. 构建查询：f"{loan_purpose}贷款 {loan_amount}元 政策"
        3. 调用 self.vector_store.search(query, k=3)
        4. 全部失败 → 返回 VectorStore.get_default_policies()[:3] 的内容列表
        """
        # 1. 尝试懒初始化
        if self.vector_store is None:
            try:
                self.vector_store = VectorStore()
            except Exception:
                pass

        # 2. 构建查询
        loan_purpose = application.get("loan_purpose", "")
        loan_amount = application.get("loan_amount", 0)
        query = f"{loan_purpose}贷款 {loan_amount}元 政策"

        # 3. 执行检索
        if self.vector_store is not None:
            try:
                return self.vector_store.search(query, k=3)
            except Exception:
                pass

        # 4. 降级：返回默认政策文本
        return [p["content"] for p in VectorStore.get_default_policies()[:3]]

    def _apply_rules(self, application:LoanApplication) -> dict:
        """根据贷款用途检查合规性（阈值从 scoring.yaml 读取）

        购房规则：
        - LTV = 贷款金额 / (贷款金额 + 首付)
        - LTV > 70% → ltv_exceeded, 25分
        - 年龄 + 30 > 70 → term_exceeded, 15分
        - 首付比例 < 30% → downpayment_too_low, 10分

        购车规则（默认新车）：
        - LTV > 80% → ltv_exceeded, 25分
        - 首付比例 < 20% → downpayment_too_low, 10分

        消费贷规则：
        - 贷款金额 > 50万 → ltv_exceeded, 25分
        - 贷款金额 > 年收入 × 50% → ltv_exceeded, 15分

        风险等级：>=25→high, >=10→medium, <10→low
        """
        findings = []
        score = 0.0
        loan_purpose = application.get("loan_purpose", "")
        loan_amount = application.get("loan_amount", 0.0)
        down_payment = application.get("down_payment", 0.0)
        annual_income = application.get("annual_income", 0.0)
        age = application.get("age", 0)
        total_price = loan_amount + down_payment

        if loan_purpose == "购房":
            # -- LTV 检查 --
            ltv = loan_amount / total_price if total_price > 0 else 1.0
            ltv_threshold = self.config_loader.get_threshold(
                "policy_agent", "ltv_first_house"
            )
            if ltv > ltv_threshold:
                findings.append("ltv_exceeded")
                score += 25

            # -- 期限检查（年龄 + 最长贷款期限 > 70） --
            max_term = int(
                self.config_loader.get_threshold("policy_agent", "max_loan_term")
            )
            max_age_plus_term = int(
                self.config_loader.get_threshold("policy_agent", "max_age_plus_term")
            )
            if age + max_term > max_age_plus_term:
                findings.append("term_exceeded")
                score += 15

            # -- 首付比例检查 --
            downpayment_ratio = down_payment / total_price if total_price > 0 else 0.0
            downpayment_threshold = self.config_loader.get_threshold(
                "policy_agent", "downpayment_first_house"
            )
            if downpayment_ratio < downpayment_threshold:
                findings.append("downpayment_too_low")
                score += 10

        elif loan_purpose == "购车":
            # -- LTV 检查（新车） --
            ltv = loan_amount / total_price if total_price > 0 else 1.0
            ltv_threshold = self.config_loader.get_threshold(
                "policy_agent", "car_new_ltv"
            )
            if ltv > ltv_threshold:
                findings.append("ltv_exceeded")
                score += 25

            # -- 首付比例检查 --
            downpayment_ratio = down_payment / total_price if total_price > 0 else 0.0
            downpayment_threshold = self.config_loader.get_threshold(
                "policy_agent", "car_min_downpayment"
            )
            if downpayment_ratio < downpayment_threshold:
                findings.append("downpayment_too_low")
                score += 10

        elif loan_purpose in ("消费", "教育"):
            # -- 金额上限检查 --
            max_amount = self.config_loader.get_threshold(
                "policy_agent", "consumer_max_amount"
            )
            if loan_amount > max_amount:
                findings.append("ltv_exceeded")
                score += 25

            # -- 收入比例检查 --
            income_ratio = self.config_loader.get_threshold(
                "policy_agent", "consumer_income_ratio"
            )
            if annual_income > 0 and loan_amount > annual_income * income_ratio:
                findings.append("ltv_exceeded")
                score += 15

        # -- 综合评定 --
        if score >= 25:
            risk_level = "high"
        elif score >= 10:
            risk_level = "medium"
        else:
            risk_level = "low"

        return {"risk_level": risk_level, "score": score, "findings": findings}

    def _build_prompt(self, application, rule_result) -> str:
        """LLM prompt：展示检索到的政策条款 + 规则发现，让 LLM 判断合规性"""
        policies = self._search_policies(application)
        policies_str = "\n".join(f"- {p}" for p in policies)
        findings_str = (
            "、".join(rule_result["findings"]) if rule_result["findings"] else "无"
        )

        prompt = (
            f"请根据以下贷款政策条款和申请数据，判断该贷款申请是否符合政策规定。\n\n"
            f"## 相关政策条款\n{policies_str}\n\n"
            f"## 贷款申请数据\n"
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
            f"## 规则引擎发现\n{findings_str}\n\n"
            f"请对贷款政策的合规性做出综合评估。\n"
            f"最后一行用 [RISK: high|medium|low] 标明你的风险判断。"
        )
        return prompt
