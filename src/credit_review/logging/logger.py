"""应用日志管理器 — 基于 loguru"""
import os
import sys
import json
import glob
from datetime import datetime
from loguru import logger as _loguru_logger


class Logger:
    """应用日志管理器 — 基于 loguru"""

    def __init__(self, log_dir=None, level="INFO", agent_trace=True):
        if log_dir is None:
            log_dir = os.path.join(os.getcwd(), "logs")
        self.log_dir = os.path.abspath(log_dir)
        self.level = level.upper()
        self.agent_trace = agent_trace

        os.makedirs(self.log_dir, exist_ok=True)

        if agent_trace:
            self.agent_dir = os.path.join(self.log_dir, "agents")
            os.makedirs(self.agent_dir, exist_ok=True)
        else:
            self.agent_dir = None

        # 配置 loguru：输出到控制台 + 文件（自动轮转 7 天，保留 30 天）
        _loguru_logger.remove()

        _loguru_logger.add(
            sys.stderr,
            level=self.level,
            format=("<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
                    "<level>{level: <8}</level> | "
                    "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
                    "<level>{message}</level>"),
        )

        log_file = os.path.join(self.log_dir, "credit_review_{time:YYYY-MM-DD}.log")
        _loguru_logger.add(
            log_file,
            level=self.level,
            rotation="7 days",
            retention="30 days",
            format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
        )

        self._logger = _loguru_logger

    def log_agent_execution(self, agent_name, status, duration_ms,
                            input_summary="", output_summary="",
                            retry_count=0, error=None):
        """记录 Agent 执行轨迹为 JSON 文件"""
        if not self.agent_dir:
            return

        record = {
            "timestamp": datetime.now().isoformat(),
            "agent_name": agent_name,
            "status": status,
            "duration_ms": duration_ms,
            "input_summary": input_summary,
            "output_summary": output_summary,
            "retry_count": retry_count,
        }
        if error is not None:
            record["error"] = str(error)

        filename = f"{agent_name}_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        filepath = os.path.join(self.agent_dir, filename)
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(record, f, ensure_ascii=False, indent=2)

    def info(self, message):
        self._logger.info(message)

    def debug(self, message):
        self._logger.debug(message)

    def warning(self, message):
        self._logger.warning(message)

    def error(self, message):
        self._logger.error(message)

    def get_recent_logs(self, n=10):
        """读取最近 N 行日志"""
        pattern = os.path.join(self.log_dir, "credit_review_*.log")
        files = sorted(glob.glob(pattern), key=os.path.getmtime, reverse=True)
        if not files:
            return []
        with open(files[0], "r", encoding="utf-8") as f:
            lines = f.readlines()
        return lines[-n:]
