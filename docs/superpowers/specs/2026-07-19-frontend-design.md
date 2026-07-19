# 前端设计规格 — 多智能体信贷审核平台

> 日期：2026-07-19
> 状态：已批准

---

## 1. 技术栈

| 项 | 选型 |
|----|------|
| 框架 | React 19 + Vite |
| 样式 | Tailwind CSS (CDN) |
| 图标 | lucide-react |
| API 调用 | fetch (浏览器原生) |
| SSE 处理 | fetch + ReadableStream |

## 2. 布局结构

```
┌─────────────────────────────────────────┐
│  🏦 信贷审核            🔔  👤         │  ← 顶栏（固定）
├──────┬──────────────────────────────────┤
│ 📝   │                                  │
│ 申请 │                                  │
│ 📋   │         页面内容区                │  ← 右侧主内容
│ 历史 │                                  │
│ 📄   │                                  │
│ 文档 │                                  │
│ 📊   │                                  │
│ 监控 │                                  │
│ 💬   │                                  │
│ 咨询 │                                  │
└──────┴──────────────────────────────────┘
   ↑                 ↑
  侧栏（固定宽度）   内容区（自适应）
```

## 3. 页面列表

| 路由 | 页面 | 说明 |
|------|------|------|
| `/review` | 审核申请 | 表单 + SSE 流式 + Agent 卡片 |
| `/history` | 审核记录 | 统计概览 + 记录列表 |
| `/docs` | 文档管理 | 上传/删除/检索 |
| `/monitor` | 监控面板 | Token/延迟统计 + Agent 性能 |
| `/chat` | 贷款咨询 | 对话界面 + 快捷问题 |

## 4. 审核申请页核心交互

```
用户填写表单
  → 点「提交审核」
  → 右侧顶部出现 7 个 Agent 进度条（并行）
  → 每个进度条 100% 时，下方出现对应 Agent 卡片
  → 全部 7 个卡片出现后，显示决策横幅（绿/红/橙）
  → 点击 Agent 卡片可展开/收起详细分析
```

## 5. API 对照

| 功能 | 端点 | 备注 |
|------|------|------|
| 流式审核 | `POST /review/stream` | SSE，逐 node 推送 |
| 监控统计 | `GET /monitor` | 统计卡片 |
| Agent 性能 | `GET /monitor/agents` | Agent 维度统计 |
| 历史记录 | `GET /monitor/reviews` | 最近审核 |
| 文档管理 | `GET /docs` `POST /docs/upload` `DELETE /docs/{id}` | CRUD |
| 检索测试 | `POST /docs/search` | 相似度搜索 |
| 贷款咨询 | `POST /chat` | RAG 问答 |

## 6. 文件结构

```
frontend/
├── index.html          # 入口，Tailwind CDN
├── vite.config.js
├── src/
│   ├── main.jsx        # React 挂载
│   ├── App.jsx         # 顶栏 + 侧栏 + 路由
│   ├── api.js          # API 封装
│   └── pages/
│       ├── Review.jsx  # 审核申请
│       ├── History.jsx # 审核记录
│       ├── Docs.jsx    # 文档管理
│       ├── Monitor.jsx # 监控面板
│       └── Chat.jsx    # 贷款咨询
```
