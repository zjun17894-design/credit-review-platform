"""LangGraph 编排器 — 基于 StateGraph 的 6 Agent 审核工作流

支持人机协同（Human-in-the-Loop）：
- 通过 enable_checkpointer=True 启用 MemorySaver 检查点
- run_with_human_review() 在 manual_review 决策时挂起
- resume_from_human_review() 恢复挂起的流程
"""
import os
import uuid
from langgraph.checkpoint.memory import MemorySaver
from src.credit_review.models.schemas import LoanApplication
from src.credit_review.config.settings import ConfigLoader
from src.credit_review.llm.client import LLMClient
from src.credit_review.logging.logger import Logger
from src.credit_review.db.database import DatabaseManager
from src.credit_review.rag.vector_store import VectorStore
from src.credit_review.agents.graph_builder import build_graph


class LangGraphSupervisor:
    """基于 LangGraph 的 Supervisor，行为与原有 SupervisorAgent 一致

    使用 StateGraph 维护串行执行顺序，依赖从 build_graph() 注入。
    """

    def __init__(self, config_loader=None, llm_client=None, logger=None,
                 vector_store=None, db_manager=None, db_path=None,
                 enable_checkpointer=False):
        self.config_loader = config_loader or ConfigLoader()
        self.llm_client = llm_client
        self.logger = logger or Logger()
        self.vector_store = vector_store
        self.enable_checkpointer = enable_checkpointer

        # 人机协同：启用 MemorySaver 检查点
        self.checkpointer = MemorySaver() if enable_checkpointer else None

        # 初始化数据库（保持与 SupervisorAgent 相同的逻辑）
        if db_manager is not None:
            self.db_manager = db_manager
        else:
            if db_path is None:
                project_root = os.path.abspath(os.path.join(
                    os.path.dirname(__file__), "..", "..", ".."
                ))
                db_path = os.path.join(project_root, "data", "credit_review.db")
            self.db_manager = DatabaseManager(db_path)
        self.db_manager.init_db()

        # 构建 LangGraph
        self.graph = build_graph(
            config_loader=self.config_loader,
            llm_client=self.llm_client,
            logger=self.logger,
            vector_store=self.vector_store,
            db_manager=self.db_manager,
            checkpointer=self.checkpointer,
        )

    def run_stream(self, application: LoanApplication):
        """流式运行审核流程，逐步 yield 每个节点的完成事件

        Args:
            application: 贷款申请数据

        Yields:
            dict: {"node": str, "result": dict, "status": str}
                示例: {"node": "data_agent", "result": {"risk_level": "low", "score": 0, ...}, "status": "success"}
                最终以 {"node": "__end__", "result": {"final_decision": ..., "errors": [...]}, "status": "complete"} 结束

        使用方式：
        for event in supervisor.run_stream(application):
            print(f"{event['node']} 完成: {event['result']}")
        """
        app_id = self.db_manager.save_application(**application)
        self.logger.info(f"申请已保存，ID={app_id}")

        from src.credit_review.agents.graph_builder import ReviewState
        initial_state = ReviewState(
            application=application,
            errors=[],
            app_id=app_id,
            data_result=None,
            credit_result=None,
            risk_result=None,
            fraud_result=None,
            policy_result=None,
            final_decision=None,
        )

        # 累积所有节点输出的最终状态
        final_state: dict = {}

        # 使用 stream() + stream_mode="updates" 逐节点输出
        # 在 LangGraph 1.1.4 中，"updates" 模式的 event 格式为 {node_name: output_dict}
        # output_dict 是节点函数返回的部分状态字典；返回 {} 的节点会输出 None
        for event in self.graph.stream(initial_state, stream_mode="updates"):
            for node_name, output in event.items():
                if output is None:
                    # 空输出节点（如 synchronizer 返回 {}）也 yield 但 result 为空
                    yield {
                        "node": node_name,
                        "result": {},
                        "status": "complete",
                    }
                    continue

                # 累积状态（errors 通过 operator.add 追加，需要特殊处理）
                if isinstance(output, dict):
                    for k, v in output.items():
                        if k == "errors" and isinstance(v, list):
                            final_state.setdefault("errors", [])
                            final_state["errors"].extend(v)
                        else:
                            final_state[k] = v

                # 提取该节点的业务结果用于 yield
                node_result = {}
                if isinstance(output, dict):
                    for field in ["data_result", "credit_result", "risk_result",
                                  "fraud_result", "policy_result", "final_decision"]:
                        if field in output and output[field] is not None:
                            node_result = output[field]

                yield {
                    "node": node_name,
                    "result": node_result,
                    "status": "complete",
                }

        # 最终 __end__ 事件
        yield {
            "node": "__end__",
            "result": {
                "final_decision": final_state.get("final_decision"),
                "errors": final_state.get("errors", []),
            },
            "status": "complete",
        }

    def run(self, application: LoanApplication) -> dict:
        """运行审核流程，返回 ReviewState（保持与原有接口兼容）

        1. 保存申请到数据库 -> app_id
        2. 初始化 LangGraph 状态
        3. 按串行顺序执行 6 个 Agent
        4. 返回完整的 ReviewState
        """
        # 1. 保存申请到数据库
        app_id = self.db_manager.save_application(**application)
        self.logger.info(f"申请已保存，ID={app_id}")

        # 2. 初始化状态
        from src.credit_review.agents.graph_builder import ReviewState
        initial_state = ReviewState(
            application=application,
            errors=[],
            app_id=app_id,
            data_result=None,
            credit_result=None,
            risk_result=None,
            fraud_result=None,
            policy_result=None,
            final_decision=None,
        )

        # 3. 执行 LangGraph
        # 启用 checkpointer 时需要 thread_id
        if self.checkpointer is not None:
            config = {"configurable": {"thread_id": str(uuid.uuid4())}}
            result = self.graph.invoke(initial_state, config=config)
        else:
            result = self.graph.invoke(initial_state)

        return result

    def run_with_human_review(self, application: LoanApplication,
                               thread_id: str | None = None) -> dict:
        """运行审核流程，支持 manual_review 时挂起等待人工审核

        Args:
            application: 贷款申请数据
            thread_id: 会话 ID，用于恢复挂起的流程

        Returns:
            dict: {"status": "approved"|"rejected"|"pending_review"|"error",
                   "final_decision": ...,
                   "thread_id": ...,
                   "state": ...}

        当决策为 manual_review 且启用 checkpointer 时，流程挂起，
        返回 pending_review 状态。人工处理后调用 resume_from_human_review() 继续。
        """
        thread_id = thread_id or str(uuid.uuid4())

        # 保存申请
        app_id = self.db_manager.save_application(**application)
        self.logger.info(f"申请已保存，ID={app_id}")

        # 构建初始状态
        from src.credit_review.agents.graph_builder import ReviewState
        initial_state = ReviewState(
            application=application,
            errors=[],
            app_id=app_id,
            data_result=None,
            credit_result=None,
            risk_result=None,
            fraud_result=None,
            policy_result=None,
            final_decision=None,
        )

        # 配置 thread_id
        config = {"configurable": {"thread_id": thread_id}}

        try:
            # 执行图
            result = self.graph.invoke(initial_state, config=config)

            decision = result.get("final_decision")

            if decision == "manual_review" and self.enable_checkpointer:
                # 挂起，等待人工审核
                return {
                    "status": "pending_review",
                    "final_decision": "manual_review",
                    "thread_id": thread_id,
                    "state": result,
                    "message": "申请已挂起，等待人工审核",
                }

            return {
                "status": "completed",
                "final_decision": decision,
                "thread_id": thread_id,
                "state": result,
            }

        except Exception as e:
            self.logger.error(f"审核流程异常: {e}")
            return {
                "status": "error",
                "final_decision": "manual_review",
                "thread_id": thread_id,
                "error": str(e),
            }

    def resume_from_human_review(self, thread_id: str,
                                  approved: bool,
                                  reviewer_note: str = "") -> dict:
        """人工审核后继续流程

        Args:
            thread_id: 会话 ID
            approved: 人工审核是否通过
            reviewer_note: 审核备注

        Returns:
            dict: 更新后的状态
        """
        config = {"configurable": {"thread_id": thread_id}}

        # 更新状态
        new_decision = "approved" if approved else "rejected"
        update = {"final_decision": new_decision}

        try:
            self.graph.update_state(config, update)

            # 获取更新后的状态
            state = self.graph.get_state(config)

            # 记录人工审核结果到数据库
            values = state.values if hasattr(state, 'values') else {}
            app_id = values.get("app_id")
            if app_id and hasattr(self, 'db_manager'):
                self.db_manager.save_decision(
                    application_id=app_id,
                    decision=new_decision,
                    confidence=100 if approved else 0,
                    key_factors=[f"人工审核: {reviewer_note}"] if reviewer_note else ["人工审核"],
                    report=f"人工审核结果: {new_decision}\n备注: {reviewer_note}",
                    reviewed_by="human_reviewer",
                )

            return {
                "status": "completed",
                "final_decision": new_decision,
                "thread_id": thread_id,
                "message": f"人工审核完成: {new_decision}",
            }

        except Exception as e:
            self.logger.error(f"人工审核恢复失败: {e}")
            return {
                "status": "error",
                "error": str(e),
            }

    def get_thread_state(self, thread_id: str) -> dict | None:
        """获取指定线程的当前状态"""
        config = {"configurable": {"thread_id": thread_id}}
        try:
            state = self.graph.get_state(config)
            if state and hasattr(state, 'values'):
                return state.values
            return None
        except Exception:
            return None

    def export_mermaid(self, output_path: str | None = None) -> str:
        """导出 LangGraph 流程图（Mermaid 格式）

        Args:
            output_path: 可选，保存到文件

        Returns:
            str: Mermaid 格式的流程图文本
        """
        mermaid_str = self.graph.get_graph().draw_mermaid()

        if output_path:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(mermaid_str)
            self.logger.info(f"流程图已保存到: {output_path}")

        return mermaid_str

    def print_ascii_graph(self):
        """打印 ASCII 格式的流程图到控制台"""
        try:
            ascii_str = self.graph.get_graph().draw_ascii()
            print(ascii_str)
            return ascii_str
        except Exception as e:
            self.logger.warning(f"ASCII 图生成失败: {e}")
            return None
