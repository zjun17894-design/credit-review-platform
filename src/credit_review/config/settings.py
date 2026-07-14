"""配置加载器 — 加载和管理 YAML 配置文件"""
import os
import yaml


class ConfigLoader:
    """加载和管理 YAML 配置文件

    默认自动从项目根目录下的 config/ 文件夹加载配置。
    也可通过 config_dir 参数指定配置目录。
    """

    def __init__(self, config_dir: str | None = None):
        if config_dir is None:
            # 从 __file__ 向上找 3 级到项目根，然后进入 config/
            # __file__: .../src/credit_review/config/settings.py
            # 向上: config/ → credit_review/ → src/ → 项目根
            # 然后: + config/ = 项目根/config/
            config_dir = os.path.join(
                os.path.dirname(__file__),  # src/credit_review/config/
                "..", "..", "..",           # 到项目根
                "config",
            )
        self.config_dir = os.path.abspath(config_dir)
        self._app_config: dict | None = None
        self._scoring_config: dict | None = None

    # ── 内部方法 ──────────────────────────────────────────

    def _load_yaml(self, filename: str) -> dict:
        """读取并解析指定 YAML 文件"""
        filepath = os.path.join(self.config_dir, filename)
        if not os.path.exists(filepath):
            raise FileNotFoundError(f"配置文件不存在: {filepath}")
        with open(filepath, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)

    # ── 公开方法 ──────────────────────────────────────────

    def load_app_config(self) -> dict:
        """加载 config/app_config.yaml"""
        if self._app_config is None:
            self._app_config = self._load_yaml("app_config.yaml")
        return self._app_config

    def load_scoring_config(self) -> dict:
        """加载 config/scoring.yaml"""
        if self._scoring_config is None:
            self._scoring_config = self._load_yaml("scoring.yaml")
        return self._scoring_config

    def get_threshold(self, agent_name: str, rule_name: str) -> float:
        """获取指定 Agent 的规则阈值

        例: get_threshold("credit_agent", "credit_score_low") → 650
        """
        scoring = self.load_scoring_config()
        return float(scoring["scoring"]["thresholds"][agent_name][rule_name])

    def get_agent_weight(self, agent_name: str) -> float:
        """获取指定 Agent 的权重

        例: get_agent_weight("risk_agent") → 2.0
        """
        scoring = self.load_scoring_config()
        return float(scoring["scoring"]["agents"][agent_name]["weight"])

    def get_risk_score_mapping(self) -> dict:
        """获取风险等级到数值的映射

        返回: {"low": 0, "medium": 10, "high": 25}
        """
        scoring = self.load_scoring_config()
        return dict(scoring["scoring"]["risk_score_mapping"])

    def get_decision_thresholds(self) -> dict:
        """获取决策阈值

        返回: {"approve_max_score": 30, "manual_review_max_score": 60, "reject_min_score": 61}
        """
        scoring = self.load_scoring_config()
        return dict(scoring["scoring"]["decision"])

    def get_agent_config(self, agent_name: str) -> dict:
        """获取单个 Agent 的完整配置（权重和规则）"""
        scoring = self.load_scoring_config()
        return dict(scoring["scoring"]["agents"][agent_name])
