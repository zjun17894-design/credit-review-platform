"""Agent 抽象基类，定义 execute 模板方法（含监控埋点）"""
import time
from src.credit_review.models.schemas import LoanApplication, AgentOutput
from src.credit_review.config.settings import ConfigLoader
from src.credit_review.llm.client import LLMClient
from src.credit_review.logging.logger import Logger
from src.credit_review.monitor import monitor


class BaseAgent:
    """Agent 抽象基类，定义 execute 模板方法"""

    def __init__(self, agent_name: str, config_loader=None, llm_client=None, logger=None):
        self.agent_name = agent_name
        self.config_loader = config_loader or ConfigLoader()
        self.llm_client = llm_client
        self.logger = logger or Logger()

    def execute(self, application: LoanApplication) -> AgentOutput:
        """模板方法：校验 → 规则 → LLM → 组装（含监控埋点）"""
        start_time = time.time()

        # 监控：Agent 开始
        monitor.current() and monitor.current().start_agent(self.agent_name)

        # 1. Validate input
        if not self._validate_input(application):
            result = self._build_output(
                status="error", risk_level="high", score=0.0,
                summary="输入校验失败", details="",
                findings=["validation_failed"], confidence=0.0,
            )
            self._log_execution(start_time, result, error="输入校验失败")
            monitor.current() and monitor.current().end_agent(self.agent_name, "high", 0)
            return result

        # 2. Apply rules
        rule_result = self._apply_rules(application)

        # 3. Call LLM (optional) — 监控埋点在 _call_llm 内部
        llm_result = self._call_llm(application, rule_result)

        # 4. Build output
        if llm_result:
            summary = llm_result
            details = llm_result
            llm_risk = self._parse_llm_risk(llm_result)
            final_risk = self._higher_risk(rule_result["risk_level"], llm_risk) if llm_risk else rule_result["risk_level"]
        else:
            summary = self._generate_fallback_summary(rule_result["risk_level"], rule_result["findings"])
            details = summary
            final_risk = rule_result["risk_level"]

        final_score = rule_result["score"]
        if self._risk_score(final_risk) > self._risk_score(rule_result["risk_level"]):
            final_score = float(self._risk_score(final_risk))

        confidence = self._calculate_confidence(final_risk)

        result = self._build_output(
            status="success", risk_level=final_risk, score=final_score,
            summary=summary, details=details,
            findings=rule_result["findings"], confidence=confidence,
        )

        # 监控：Agent 结束
        monitor.current() and monitor.current().end_agent(self.agent_name, final_risk, final_score)

        self._log_execution(start_time, result)
        return result

    def _validate_input(self, application) -> bool:
        """校验输入，子类重写。默认返回 True"""
        return True

    def _apply_rules(self, application) -> dict:
        """规则引擎打分，子类重写。

        返回: {'risk_level': str, 'score': float, 'findings': list}
        """
        return {"risk_level": "low", "score": 0.0, "findings": []}

    def _call_llm(self, application, rule_result) -> str | None:
        """调用 LLM 生成分析。带 Token 计数监控。返回 None 则降级"""
        if self.llm_client is None:
            return None
        prompt = self._build_prompt(application, rule_result)
        messages = [{"role": "user", "content": prompt}]
        # 使用带用量统计的调用
        result = self.llm_client.chat_with_usage(messages, max_retries=2)
        monitor.current() and monitor.current().record_llm_call(
            agent_name=self.agent_name,
            usage={"prompt_tokens": result.get("prompt_tokens", 0),
                   "completion_tokens": result.get("completion_tokens", 0),
                   "total_tokens": result.get("total_tokens", 0)},
            duration_ms=result.get("duration_ms", 0),
        )
        return result.get("text")

    def _parse_llm_risk(self, llm_text: str) -> str | None:
        """从 LLM 回复中解析风险等级标记 [RISK: high|medium|low]，没有则返回 None"""
        import re
        m = re.search(r'\[RISK:\s*(high|medium|low)\]', llm_text, re.IGNORECASE)
        return m.group(1).lower() if m else None

    @staticmethod
    def _risk_score(level: str) -> int:
        """风险等级转分值，用于比较高低"""
        return {"low": 0, "medium": 10, "high": 25}.get(level, 0)

    @staticmethod
    def _higher_risk(a: str, b: str) -> str:
        """取两个风险等级中更高的那个"""
        if BaseAgent._risk_score(a) >= BaseAgent._risk_score(b):
            return a
        return b

    def _build_prompt(self, application, rule_result) -> str:
        """构建 LLM prompt，子类重写"""
        return ""

    def _generate_fallback_summary(self, risk_level, findings) -> str:
        """LLM 不可用时的降级摘要"""
        findings_str = "、".join(findings) if findings else "无"
        return f"规则评分：风险等级={risk_level}，发现={findings_str}"

    def _calculate_confidence(self, risk_level) -> float:
        """low=0.9, medium=0.75, high=0.85"""
        mapping = {"low": 0.9, "medium": 0.75, "high": 0.85}
        return mapping.get(risk_level, 0.5)

    def _build_output(
        self, status, risk_level, score, summary, details, findings, confidence
    ) -> AgentOutput:
        """组装 AgentOutput"""
        return AgentOutput(
            agent_name=self.agent_name,
            status=status,
            risk_level=risk_level,
            score=score,
            summary=summary,
            details=details,
            findings=findings,
            confidence=confidence,
        )

    def get_agent_config(self) -> dict:
        """读取本 Agent 的配置"""
        return self.config_loader.get_agent_config(self.agent_name)

    def _log_execution(self, start_time, result, error=None):
        """记录执行耗时和日志"""
        duration_ms = (time.time() - start_time) * 1000
        self.logger.log_agent_execution(
            agent_name=self.agent_name,
            status=result["status"],
            duration_ms=duration_ms,
            input_summary="",
            output_summary=result.get("summary", ""),
            retry_count=0,
            error=error,
        )
