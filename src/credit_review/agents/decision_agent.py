"""审批决策 Agent — 纯规则加权汇总，不调用 LLM

汇总前 5 个 Agent 的输出，计算加权总分，输出最终决策。
不继承 BaseAgent（不调 LLM）。
"""
from src.credit_review.models.schemas import AgentOutput
from src.credit_review.config.settings import ConfigLoader
from src.credit_review.logging.logger import Logger


class DecisionAgent:
    """审批决策 Agent（纯规则汇总，不调用 LLM）"""

    def __init__(self, config_loader=None, logger=None):
        self.config_loader = config_loader or ConfigLoader()
        self.logger = logger or Logger()
        self.agent_name = "decision_agent"

    def make_decision(self, agent_outputs: dict[str, AgentOutput],
                      application=None) -> dict:
        """汇总各 Agent 输出，计算加权总分，返回最终决策。

        Args:
            agent_outputs: 前5个Agent的输出 {agent_name: AgentOutput}
            application: 可选，原始申请数据

        计算逻辑：
        1. 如果有任何 Agent status == "error" → 直接 manual_review
        2. 否则计算加权总分：
           总分 = Σ(风险分值 × Agent权重)
           风险分映射：low=0, medium=10, high=25
           权重从 scoring.yaml 读取
        3. 决策阈值（从 scoring.yaml 读取）：
           ≤ 30 → approved
           31-60 → manual_review
           ≥ 61 → rejected
        4. 收集所有 findings 作为 key_factors

        返回：
        {
            "decision": "approved" | "rejected" | "manual_review",
            "confidence": int (0-100),
            "key_factors": list[str],
            "report": str (汇总报告文本)
        }
        """
        # 1. 检查是否有 Agent 错误
        has_error = any(
            output["status"] == "error"
            for output in agent_outputs.values()
        )

        if has_error:
            error_agents = [
                name for name, out in agent_outputs.items()
                if out["status"] == "error"
            ]
            key_factors = [f"Agent {name} 执行出错" for name in error_agents]
            report = self._generate_report(agent_outputs, final_score=None, decision="manual_review")
            return self._build_decision("manual_review", confidence=0, key_factors=key_factors, report=report)

        # 2. 计算加权总分
        risk_score_mapping = self.config_loader.get_risk_score_mapping()
        total_score = 0.0
        key_factors = []

        for agent_name, output in agent_outputs.items():
            weight = self.config_loader.get_agent_weight(agent_name)
            risk_level = output["risk_level"]
            risk_score = risk_score_mapping.get(risk_level, 0)
            total_score += risk_score * weight
            key_factors.extend(output.get("findings", []))

        # 3. 决策判断
        thresholds = self.config_loader.get_decision_thresholds()
        if total_score <= thresholds["approve_max_score"]:
            decision = "approved"
        elif total_score <= thresholds["manual_review_max_score"]:
            decision = "manual_review"
        else:
            decision = "rejected"

        # 4. 计算置信度
        max_possible_score = 25.0 * sum(
            self.config_loader.get_agent_weight(name)
            for name in agent_outputs
        )
        if max_possible_score > 0:
            confidence = max(0, min(100, int(100 - (total_score / max_possible_score) * 100)))
        else:
            confidence = 100

        report = self._generate_report(agent_outputs, final_score=total_score, decision=decision)
        return self._build_decision(decision, confidence=confidence, key_factors=key_factors, report=report)

    def _build_decision(self, decision, confidence, key_factors, report) -> dict:
        """组装决策结果"""
        return {
            "decision": decision,
            "confidence": confidence,
            "key_factors": key_factors,
            "report": report,
        }

    def _generate_report(self, agent_outputs, final_score=None, decision=None) -> str:
        """生成文本格式的汇总报告"""
        lines = []
        lines.append("=" * 50)
        lines.append("          审批决策汇总报告")
        lines.append("=" * 50)
        lines.append("")

        for agent_name, output in agent_outputs.items():
            lines.append(f"【{agent_name}】")
            lines.append(f"  状态: {output['status']}")
            lines.append(f"  风险等级: {output['risk_level']}")
            lines.append(f"  评分: {output['score']}")
            findings = output.get("findings", [])
            if findings:
                lines.append(f"  发现: {', '.join(findings)}")
            lines.append(f"  置信度: {output['confidence']}")
            lines.append("")

        if final_score is not None:
            lines.append(f"加权总分: {final_score:.1f}")
        lines.append(f"最终决策: {decision}")
        lines.append("=" * 50)

        return "\n".join(lines)
