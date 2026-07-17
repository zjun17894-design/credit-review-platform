"""MCP 客户端 — Agent 通过此模块调用 MCP 工具"""
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


class MCPClient:
    """MCP 工具调用客户端"""

    def __init__(self):
        self._session: ClientSession | None = None
        self._read = None
        self._write = None
        self._connected = False

    def _ensure_session(self):
        """确保已建立 MCP 会话"""
        if self._connected:
            return

        async def _connect():
            server_path = Path(__file__).parent / "server.py"
            params = StdioServerParameters(
                command=sys.executable,
                args=[str(server_path)],
            )
            async with stdio_client(params) as (read, write):
                self._read = read
                self._write = write
                session = ClientSession(read, write)
                await session.initialize()
                self._session = session
                self._connected = True
                # 保持连接
                while True:
                    await asyncio.sleep(3600)

        try:
            asyncio.run(_connect())
        except RuntimeError:
            # asyncio.run() can't be called from within an event loop
            # Create new event loop
            loop = asyncio.new_event_loop()
            try:
                loop.run_until_complete(_connect())
            finally:
                loop.close()

    def call_tool(self, tool_name: str, **kwargs) -> dict[str, Any]:
        """调用 MCP 工具，返回解析后的 JSON 结果"""
        if not self._connected:
            self._ensure_session()

        if not self._session:
            return {"error": "MCP session not available"}

        async def _call():
            try:
                result = await self._session.call_tool(tool_name, kwargs)
                if result.content:
                    for item in result.content:
                        if hasattr(item, "text"):
                            return json.loads(item.text)
                        elif isinstance(item, dict) and item.get("type") == "text":
                            return json.loads(item["text"])
                return {"error": "empty result"}
            except Exception as e:
                return {"error": str(e)}

        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(_call())
        finally:
            loop.close()


# 全局单例
mcp_client = MCPClient()
