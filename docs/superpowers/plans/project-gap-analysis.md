# 多智能体信贷审核平台 — 功能差距分析与优化规划

> 本文档对比当前项目与行业主流 AI Agent 框架及信贷风控系统的差距，规划后续优化方向。

---

## 一、行业现状

### 1.1 AI Agent 框架格局（2025–2026）

| 框架 | 定位 | 特点 | 适用场景 |
|------|------|------|---------|
| **LangGraph** | 图状态机 | 显式 StateGraph、持久化 Checkpoint、时间旅行调试 | 复杂工作流、审批流 |
| **CrewAI** | 角色协作 | Agent/Task/Crew 三层抽象、低门槛 | 快速原型、角色分工明确的任务 |
| **MS Agent Framework** | 企业级 | 多模式编排、Azure 集成、Python + C# | 微软技术栈企业 |
| **OpenAI Agents SDK** | 轻量 | 内置工具调用、Handoff 机制 | 快速接入 OpenAI 生态 |

**当前项目选型：** LangGraph（正确），但仅用了最基础的 Node + Edge 功能。

### 1.2 信贷风控 AI 趋势

| 趋势 | 行业实践 | 当前项目 |
|------|---------|---------|
| 多源数据融合 | 整合税务、社保、电商流水、舆情等非传统数据 | ❌ 仅表单输入 |
| 实时决策 | 毫秒级响应 + 流式更新 | ⚠️ 流式输出已实现，但内部串行 |
| 可解释 AI | SHAP 值、特征归因、反事实解释 | ❌ 仅 LLM 文本解释 |
| 自动模型刷新 | 持续学习 + 在线评估 | ❌ 规则硬编码 |
| 公平性审计 | 性别/年龄/地域偏差检测 | ❌ 未实现 |
| 人工审核工作台 | 挂起、备注、历史追溯 | ⚠️ 基础版已实现 |

---

## 二、当前项目能力评估

### 2.1 已实现能力 ✅

| 模块 | 能力 | 成熟度 |
|------|------|--------|
| Agent 编排 | LangGraph StateGraph + 并行 + 条件路由 | ⭐⭐⭐⭐ |
| 流式输出 | `run_stream()` SSE 推送 | ⭐⭐⭐⭐ |
| 快速拒绝 | 5 条条件规则提前终止 | ⭐⭐⭐⭐ |
| 人机协同 | MemorySaver Checkpoint + 挂起/恢复 | ⭐⭐⭐ |
| LLM 集成 | DeepSeek API + 风险等级修正 | ⭐⭐⭐ |
| RAG 政策库 | ChromaDB + Embedding 检索 | ⭐⭐⭐ |
| REST API | FastAPI + Swagger 文档 | ⭐⭐⭐ |
| 持久化 | SQLite + Agent 轨迹日志 | ⭐⭐⭐ |

### 2.2 缺失关键能力 ❌

| 能力 | 重要性 | 说明 |
|------|--------|------|
| **Tool Calling** | 🔴 高 | Agent 无法调用外部工具（查询征信、验证身份、计算指标） |
| **记忆系统** | 🔴 高 | 无对话记忆和长期记忆，每次审核都是独立的 |
| **监控与可观测性** | 🔴 高 | 无 LLM Call Trace、Token 计数、延迟统计、失败分析 |
| **多轮对话** | 🟡 中 | 不能追问补充材料、不能修改申请条件看决策变化 |
| **测试覆盖** | 🟡 中 | 测试已删除，无回归保障 |
| **Docker 部署** | 🟡 中 | 无容器化配置 |
| **异步任务队列** | 🟡 中 | 审核是同步阻塞的，大量并发会耗尽连接池 |
| **缓存层** | 🟢 低 | 相同政策检索每次都调用 Embedding，无 LRU 缓存 |
| **权限与审计** | 🟢 低 | 无用户认证、无操作日志 |

---

## 三、分阶段优化路线图

### Phase 1：基础设施加固（1–2 天）

| 任务 | 文件 | 说明 |
|------|------|------|
| **Docker 化** | `Dockerfile` + `docker-compose.yml` | FastAPI + ChromaDB + SQLite 一键启动 |
| **异步改造** | `src/api.py` | `def` → `async def`，支持高并发 |
| **LLM Token 计数** | `src/llm/client.py` | 每次调用记录 token 消耗和延迟 |
| **请求日志追踪** | `src/logging/logger.py` | 每次审核绑定唯一 `request_id`，全链路追踪 |

### Phase 2：Agent 能力增强（2–3 天）

| 任务 | 说明 |
|------|------|
| **Tool Calling** | Agent 可调用外部函数：征信查询、身份验证、LTV 计算、收入核实 |
| **多轮对话** | 支持追问「请补充收入证明」「首付来源是哪里」|
| **记忆系统** | 短期（SQLite Checkpoint）+ 长期（ChromaDB 向量记忆）|
| **Agent 间通信** | 前序 Agent 发现疑点可标记给后续 Agent 重点关注 |

### Phase 3：前端与展示（2–3 天）

按你的计划选型新前端，对接 `POST /review` 和 `POST /review/stream` 接口。建议功能：

- 申请表单（带自动补全和校验）
- Agent 执行过程实时展示（类似当前 Streamlit 流式效果）
- 审核仪表盘（通过率、风险分布、平均耗时等统计）
- 历史记录查询 + 详情追溯
- PDF 报告导出

### Phase 4：生产化（2–3 天）

| 任务 | 说明 |
|------|------|
| **异步任务队列** | 引入 Celery / Arq，审核请求排队异步处理 |
| **缓存层** | Redis 缓存政策文档和 Embedding 结果 |
| **监控告警** | Prometheus 指标暴露 + Grafana 面板 |
| **压力测试** | Locust / k6 压测，确认并发瓶颈 |

---

## 四、建议优先级

```
第一优先（现在做）：
  ├── Tool Calling → Agent 真正干活，调外部工具
  ├── 测试覆盖 → 回归保障，改代码不怕改坏
  └── 异步 + 监控 → Token 计数、延迟追踪、可观测性

第二优先（核心功能完善后）：
  └── 新前端 — 对接 FastAPI 接口

最后（一切稳定后）：
  └── Docker 化 — docker compose up 一键启动
```

---

## 五、参考资源

- [LangGraph 官方文档](https://langchain-ai.github.io/langgraph/) — StateGraph、Checkpointer、Streaming 完整指南
- [CrewAI vs LangGraph vs AutoGen 2026 对比](https://futureagi.com/blog/crewai-vs-langgraph-vs-autogen-2026/)
- [Multi-Agent Credit Risk 论文 (IEEE 2026)](https://ieeexplore.ieee.org/abstract/document/11424679) — CR-Agents 架构参考
- [中文文案排版指北](https://github.com/sparanoid/chinese-copywriting-guidelines) — 中文文档排版规范
