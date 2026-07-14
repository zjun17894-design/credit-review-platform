"""测试日志系统"""
import os
import json
import pytest
from loguru import logger as _loguru_logger
from src.credit_review.logging.logger import Logger


class TestLogger:
    def setup_method(self):
        """每个测试前清空 loguru 默认 handler"""
        _loguru_logger.remove()

    def teardown_method(self):
        """每个测试后清空 loguru handler"""
        _loguru_logger.remove()

    def test_init_default(self, tmp_path):
        """验证 Logger 初始化创建日志目录"""
        log_dir = tmp_path / "logs"
        logger = Logger(log_dir=str(log_dir))
        assert os.path.exists(log_dir)
        assert logger.level == "INFO"

    def test_init_with_agent_trace(self, tmp_path):
        """验证 agent_trace=True 时创建 agents/ 子目录"""
        log_dir = tmp_path / "logs"
        logger = Logger(log_dir=str(log_dir), agent_trace=True)
        assert os.path.exists(log_dir / "agents")

    def test_init_without_agent_trace(self, tmp_path):
        """验证 agent_trace=False 时不创建 agents/ 子目录"""
        log_dir = tmp_path / "logs"
        logger = Logger(log_dir=str(log_dir), agent_trace=False)
        assert not os.path.exists(log_dir / "agents")

    def test_log_agent_execution(self, tmp_path):
        """验证 log_agent_execution 写入 JSON 文件"""
        log_dir = tmp_path / "logs"
        logger = Logger(log_dir=str(log_dir), agent_trace=True)
        logger.log_agent_execution(
            agent_name="test_agent",
            status="success",
            duration_ms=150,
            input_summary="输入摘要",
            output_summary="输出摘要",
            retry_count=0,
        )
        agent_dir = log_dir / "agents"
        files = list(agent_dir.glob("*.json"))
        assert len(files) == 1
        with open(files[0], "r", encoding="utf-8") as f:
            record = json.load(f)
        assert record["agent_name"] == "test_agent"
        assert record["status"] == "success"
        assert record["duration_ms"] == 150

    def test_log_agent_execution_with_error(self, tmp_path):
        """验证包含错误信息的 Agent 执行日志"""
        log_dir = tmp_path / "logs"
        logger = Logger(log_dir=str(log_dir), agent_trace=True)
        logger.log_agent_execution(
            agent_name="error_agent",
            status="error",
            duration_ms=500,
            error="连接超时",
        )
        agent_dir = log_dir / "agents"
        files = list(agent_dir.glob("*.json"))
        assert len(files) == 1
        with open(files[0], "r", encoding="utf-8") as f:
            record = json.load(f)
        assert record["error"] == "连接超时"

    def test_log_agent_execution_no_trace_dir(self, tmp_path):
        """验证 agent_trace=False 时不写 Agent 轨迹"""
        log_dir = tmp_path / "logs"
        logger = Logger(log_dir=str(log_dir), agent_trace=False)
        logger.log_agent_execution(
            agent_name="ghost_agent",
            status="success",
            duration_ms=100,
        )
        agent_dir = log_dir / "agents"
        assert not os.path.exists(agent_dir)

    def test_log_levels(self, tmp_path):
        """验证 info/debug/warning/error 方法不抛异常"""
        log_dir = tmp_path / "logs"
        logger = Logger(log_dir=str(log_dir))
        logger.info("信息消息")
        logger.debug("调试消息")
        logger.warning("警告消息")
        logger.error("错误消息")

    def test_get_recent_logs(self, tmp_path):
        """验证 get_recent_logs 读取最近日志行"""
        log_dir = tmp_path / "logs"
        logger = Logger(log_dir=str(log_dir))
        for i in range(20):
            logger.info(f"日志第 {i+1} 行")

        logs = logger.get_recent_logs(n=5)
        assert len(logs) == 5
        assert "日志第 16 行" in logs[0]
        assert "日志第 20 行" in logs[-1]

    def test_get_recent_logs_empty(self, tmp_path):
        """验证日志文件不存在时返回空列表"""
        log_dir = tmp_path / "logs"
        logger = Logger(log_dir=str(log_dir))
        logs = logger.get_recent_logs(n=5)
        assert logs == []
