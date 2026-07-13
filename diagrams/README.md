# 架构图

| 文件 | 说明 | 预览方式 |
|------|------|---------|
| [module-architecture.mmd](module-architecture.mmd) | 模块架构图 - 8 个模块的 package 依赖关系 | VS Code 安装 "Markdown Preview Mermaid Support" 扩展，或上传到 [mermaid.live](https://mermaid.live) |
| [class-diagram.mmd](class-diagram.mmd) | 类图 - BaseAgent 继承体系 + SupervisorAgent 组合关系 | 同上 |
| [langgraph-flow.mmd](langgraph-flow.mmd) | LangGraph 流程图 - 6 个 Agent 节点 + 条件路由 | 同上 |
| [component-interaction.mmd](component-interaction.mmd) | 序列图 - 启动生命周期 + 一次审核请求的完整调用链 | 同上 |

## 渲染说明

需要在本地渲染为 SVG/PNG 的话，需先安装 Bun：

```bash
BUN_VERSION="1.3.10"
curl -fsSL https://bun.sh/install | bash
cd ~/.claude/skills/gstack && bun install && bun run build
```

然后重新运行 `/gstack-diagram` 即可。
