# 多智能体个人信贷审核与决策辅助平台 — 实现规格

**日期:** 2026-07-13
**状态:** 已批准
**前置文档:** DESIGN.md（项目根目录完整设计）

---

## 1. 项目概述

从零到一实现一个多智能体信贷审核平台。用户上传贷款申请 → 6 个 AI Agent 像银行信贷团队一样协作分析 → 输出"批准/拒绝/人工审核"决策。单个项目，无需拆分。

## 2. 技术栈

| 层 | 选型 | 说明 |
|---|------|------|
| 语言 | Python 3.11+ | |
| 编排 | LangGraph 0.2.60 | StateGraph Supervisor 模式 |
| LLM | DeepSeek API | OpenAI 兼容接口，`deepseek-chat` 模型 |
| RAG | ChromaDB 1.5+ | 本地向量库，BAAI/bge-small-zh-v1.5 embedding |
| 持久化 | SQLite | 通过 `sqlite3` 标准库 |
| 前端 | Streamlit 1.28+ | 表单 + 结果展示 |
| 配置 | YAML + python-dotenv | |
| 日志 | loguru | 结构化日志 + Agent 轨迹 |

## 3. 核心架构

### 3.1 整体流程

```
用户表单 → Supervisor 编排 → 6 Agent 依次执行 → 加权评分 → 决策输出 → 持久化
```

### 3.2 Agent 执行顺序

1. **申请资料 Agent** — 验证数据完整性和合理性
2. **征信分析 Agent** — 分析信用记录和负债
3. **风险评估 Agent** — 综合还款能力评估
4. **反欺诈 Agent** — 异常模式检测
5. **贷款政策 Agent** — RAG 检索 + 政策合规判断
6. **审批决策 Agent** — 纯规则加权汇总

### 3.3 路由策略

- 正常：按顺序执行 1→2→3→4→5→6
- 错误：任一 Agent 返回 `status=error` → 跳过后续，直接人工审核
- Supervisor 通过 `stage` 字段追踪当前阶段

## 4. 数据模型

### 4.1 LoanApplication（用户输入）

| 字段 | 类型 | 说明 |
|------|------|------|
| applicant_name | str | 姓名 |
| age | int | 年龄 |
| annual_income | float | 年收入（元） |
| employment_status | str | 受雇/自雇/退休/无业 |
| work_years | int | 工作年限 |
| loan_amount | float | 贷款金额 |
| loan_purpose | str | 购房/购车/消费/教育 |
| credit_score | Optional[int] | 信用分 300-850 |
| existing_debt | float | 现有负债 |
| down_payment | float | 首付金额 |

### 4.2 AgentOutput（每个 Agent 的输出）

| 字段 | 类型 | 说明 |
|------|------|------|
| agent_name | str | Agent 名 |
| status | str | success/error/skipped |
| risk_level | str | low/medium/high |
| score | float | 0-100 |
| summary | str | LLM 分析摘要 |
| details | str | LLM 详细推理 |
| findings | list[str] | 关键发现 |
| confidence | float | 0-1 |

### 4.3 CreditReviewState（LangGraph 全局状态）

包含 `application`、`stage`、`errors`、每个 Agent 的 AgentOutput、最终决策。

### 4.4 SQLite 表结构

3 张表：`loan_applications`（申请记录）→ `agent_results`（Agent 输出）→ `review_decisions`（最终决策）

## 5. Agent 评分规则

所有阈值由 `config/scoring.yaml` 控制，而非硬编码。

### 5.1 风险分值映射

```
low = 0, medium = 10, high = 25
```

### 5.2 各 Agent 关键规则

| Agent | 高风险的触发条件 |
|-------|----------------|
| 申请资料 | 年龄<20或>65, 收入<月供×3 |
| 征信分析 | 信用分<650, DTI≥50% |
| 风险评估 | 还款能力指数<1.0, 贷款收入比>5× |
| 反欺诈 | 收入负债倒挂, 贷款金额异常 |
| 贷款政策 | LTV 超限, 期限超限, 首付不足 |

### 5.3 最终决策公式

```
加权总分 = ∑(风险分值 × Agent权重) / ∑(权重)
≤ 30 → 批准    31-60 → 人工审核    ≥ 61 → 拒绝
```

## 6. RAG 实现（贷款政策 Agent）

- **向量库:** ChromaDB，collection `loan_policies`
- **Embedding:** BAAI/bge-small-zh-v1.5（384 维）
- **文档:** 每个政策条款独立 chunk（100-200 tokens），含 `purpose`、`clause_type` metadata
- **检索:** 根据 `loan_purpose` 构建查询，top_k=3
- **降级:** 检索为空或相似度<0.3 → 硬编码兜底规则

## 7. 项目目录结构

```
credit_review/                # src/ 下的顶级包
├── config/
│   ├── __init__.py
│   └── settings.py           # ConfigLoader — 读取 YAML
├── models/
│   ├── __init__.py
│   └── schemas.py            # LoanApplication, AgentOutput, CreditReviewState
├── agents/
│   ├── __init__.py
│   ├── base.py               # BaseAgent 抽象类
│   ├── supervisor.py         # SupervisorAgent — 编排 + 路由
│   ├── data_agent.py
│   ├── credit_agent.py
│   ├── risk_agent.py
│   ├── fraud_agent.py
│   ├── policy_agent.py       # 集成 RAG
│   └── decision_agent.py
├── rag/
│   ├── __init__.py
│   └── vector_store.py       # ChromaDB 封装
├── db/
│   ├── __init__.py
│   ├── database.py           # SQLite 连接 + 建表
│   └── repository.py         # CRUD 操作
├── llm/
│   ├── __init__.py
│   └── client.py             # LLMClient — DeepSeek API 调用
├── logging/
│   ├── __init__.py
│   └── logger.py             # loguru 配置
├── ui/
│   ├── __init__.py
│   ├── form.py               # 贷款申请表单
│   └── results.py            # 结果展示组件
└── main.py                   # Streamlit 入口
```

## 8. 错误处理策略

| 场景 | 处理方式 |
|------|---------|
| LLM 超时 | 重试 1 次，超时则使用规则评分+默认文案 |
| LLM 格式错误 | 回退纯规则评分 |
| Agent 异常 | 标记 FAILED → 转入人工审核 |
| RAG 检索失败 | 降级纯规则判断 |
| API 429 限流 | 指数退避 + 抖动（0.5s→1s→2s，封顶 30s）|
| 整体异常 | Supervisor 捕获 → "系统错误，请重新提交" |

## 9. 测试种子数据

4 个测试案例（SQLite seed）：
1. **张三** — 优质客户 → 批准
2. **李四** — 高风险 → 拒绝
3. **王五** — 边缘案例 → 人工审核
4. **赵六** — 边界案例 → 人工审核/拒绝

## 10. 实现计划（6 步）

依据 DESIGN.md 的 Next Steps：

### Step 1: 项目脚手架
- 创建目录结构、`__init__.py`
- 创建 `main.py`
- 实现 `models/schemas.py` 数据模型

### Step 2: 配置加载
- 实现 `config/settings.py` ConfigLoader
- 实现 `db/database.py` + `db/repository.py`
- 实现种子数据 SQL

### Step 3: LLM + 日志 + RAG
- `llm/client.py` — DeepSeek API 调用
- `logging/logger.py` — loguru 配置
- `rag/vector_store.py` — ChromaDB 封装 + 政策文档

### Step 4: Agent 规则引擎（核心）
- `agents/base.py` — BaseAgent 抽象类
- 6 个 Agent 实现（data → credit → risk → fraud → policy → decision）

### Step 5: Supervisor + LangGraph
- `agents/supervisor.py` — StateGraph 编排 + 路由 + 错误处理

### Step 6: Streamlit 前端
- `ui/form.py` — 贷款申请表单
- `ui/results.py` — 结果展示组件
- `main.py` — 整合入口

### Step 7: 测试与 Git
- 运行 E2E 测试案例
- 编写 README
- Git 初始化
