"""监控模块 — 记录每次审核的 Token 消耗和延迟"""
import time
import json
import os
from datetime import datetime
from typing import Any


class ReviewMetrics:
    """单次审核的完整监控数据"""

    def __init__(self, review_id: str):
        self.review_id = review_id
        self.applicant = ""
        self.decision = ""
        self.start_time = datetime.now()
        self.end_time: datetime | None = None
        self.agents: dict[str, dict] = {}
        self.errors: list[str] = []

    def set_applicant(self, name: str):
        self.applicant = name

    def record_llm_call(self, agent_name: str, usage: dict | None, duration_ms: float):
        """记录一次 LLM 调用的 Token 消耗"""
        if agent_name not in self.agents:
            self.agents[agent_name] = {
                "llm_calls": 0,
                "total_tokens": 0,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_llm_ms": 0.0,
                "start_time": None,
                "end_time": None,
            }
        a = self.agents[agent_name]
        a["llm_calls"] += 1
        if usage:
            a["total_tokens"] += usage.get("total_tokens", 0)
            a["prompt_tokens"] += usage.get("prompt_tokens", 0)
            a["completion_tokens"] += usage.get("completion_tokens", 0)
        a["total_llm_ms"] += duration_ms

    def start_agent(self, agent_name: str):
        if agent_name not in self.agents:
            self.agents[agent_name] = {
                "llm_calls": 0, "total_tokens": 0,
                "prompt_tokens": 0, "completion_tokens": 0,
                "total_llm_ms": 0.0,
                "start_time": None, "end_time": None,
            }
        self.agents[agent_name]["start_time"] = time.time()

    def end_agent(self, agent_name: str, risk_level: str = "", score: float = 0):
        if agent_name in self.agents:
            a = self.agents[agent_name]
            a["end_time"] = time.time()
            a["duration_ms"] = round((a["end_time"] - (a["start_time"] or a["end_time"])) * 1000, 1)
            a["risk_level"] = risk_level
            a["score"] = score

    def finish(self, decision: str):
        self.decision = decision
        self.end_time = datetime.now()
        # 持久化
        if hasattr(self, '_monitor') and self._monitor:
            self._monitor._save()

    def add_error(self, error: str):
        self.errors.append(error)

    def to_dict(self) -> dict:
        total_ms = ((self.end_time or datetime.now()) - self.start_time).total_seconds() * 1000
        total_tokens = sum(a.get("total_tokens", 0) for a in self.agents.values())
        total_llm_ms = sum(a.get("total_llm_ms", 0) for a in self.agents.values())
        llm_calls = sum(a.get("llm_calls", 0) for a in self.agents.values())

        return {
            "review_id": self.review_id,
            "applicant": self.applicant,
            "decision": self.decision,
            "timestamp": self.start_time.isoformat(),
            "total_duration_ms": round(total_ms, 1),
            "total_llm_duration_ms": round(total_llm_ms, 1),
            "total_tokens": total_tokens,
            "total_llm_calls": llm_calls,
            "estimated_cost": round(total_tokens * 0.0000005, 4),  # DeepSeek ~¥0.5/1M tokens
            "agents": self.agents,
            "errors": self.errors,
        }


class Monitor:
    """全局监控 — 收集所有审核的指标数据（持久化到 data/reviews.json）"""

    def __init__(self):
        self._reviews: dict[str, ReviewMetrics] = {}
        self._current: ReviewMetrics | None = None
        self._data_path = os.path.join(os.path.dirname(__file__), "..", "..", "data", "reviews.json")
        self._load()

    def _save(self):
        """保存到文件"""
        try:
            os.makedirs(os.path.dirname(self._data_path), exist_ok=True)
            data = {k: v.to_dict() for k, v in self._reviews.items() if v.decision}
            with open(self._data_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _load(self):
        """从文件加载"""
        try:
            if os.path.exists(self._data_path):
                with open(self._data_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                for k, v in data.items():
                    m = ReviewMetrics(k)
                    m.applicant = v.get("applicant", "")
                    m.decision = v.get("decision", "")
                    m.start_time = datetime.fromisoformat(v.get("timestamp", datetime.now().isoformat()))
                    m.agents = v.get("agents", {})
                    m.errors = v.get("errors", [])
                    self._reviews[k] = m
        except Exception:
            pass

    def start_review(self, review_id: str) -> ReviewMetrics:
        metrics = ReviewMetrics(review_id)
        metrics._monitor = self
        self._reviews[review_id] = metrics
        self._current = metrics
        return metrics

    def current(self) -> ReviewMetrics | None:
        return self._current

    def get_review(self, review_id: str) -> ReviewMetrics | None:
        return self._reviews.get(review_id)

    def get_stats(self) -> dict[str, Any]:
        """汇总统计：平均延迟、Token 消耗、决策分布"""
        reviews = [r.to_dict() for r in self._reviews.values() if r.decision]
        if not reviews:
            return {"total_reviews": 0}

        durations = [r["total_duration_ms"] for r in reviews]
        tokens = [r["total_tokens"] for r in reviews]
        decisions = {}
        for r in reviews:
            d = r["decision"]
            decisions[d] = decisions.get(d, 0) + 1

        durations.sort()
        tokens.sort()

        return {
            "total_reviews": len(reviews),
            "avg_duration_ms": round(sum(durations) / len(durations), 1),
            "p50_duration_ms": durations[len(durations) // 2],
            "p95_duration_ms": durations[int(len(durations) * 0.95)],
            "avg_tokens": round(sum(tokens) / len(tokens), 0),
            "total_tokens": sum(tokens),
            "total_cost": round(sum(r["estimated_cost"] for r in reviews), 4),
            "decision_distribution": decisions,
            "recent_reviews": [
                {"id": r["review_id"], "applicant": r["applicant"],
                 "decision": r["decision"], "tokens": r["total_tokens"],
                 "duration_ms": r["total_duration_ms"]}
                for r in reviews[-10:]
            ][::-1],
        }

    def get_agent_stats(self) -> list[dict]:
        """按 Agent 汇总"""
        agg: dict[str, list] = {}
        for r in self._reviews.values():
            for name, data in r.agents.items():
                if name not in agg:
                    agg[name] = []
                agg[name].append(data)

        result = []
        for name, records in agg.items():
            durations = [r.get("duration_ms", 0) for r in records if r.get("duration_ms")]
            tokens = [r.get("total_tokens", 0) for r in records]
            llm_ms = [r.get("total_llm_ms", 0) for r in records if r.get("total_llm_ms")]
            result.append({
                "agent": name,
                "total_calls": len(records),
                "avg_duration_ms": round(sum(durations) / len(durations), 1) if durations else 0,
                "avg_llm_ms": round(sum(llm_ms) / len(llm_ms), 1) if llm_ms else 0,
                "avg_tokens": round(sum(tokens) / len(tokens), 0) if tokens else 0,
            })
        return result


monitor = Monitor()
