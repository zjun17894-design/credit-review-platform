# 多智能体信贷审核平台 — 架构图

## 1. 模块架构图

```mermaid
graph TD
    subgraph "src/ - 后端源码"
        api["api.py<br/>FastAPI 入口"]

        subgraph "config/"
            settings["settings.py<br/>ConfigLoader"]
        end

        subgraph "models/"
            schemas["schemas.py<br/>LoanApplication<br/>AgentOutput<br/>CreditReviewState"]
            docs_model["docs.py<br/>DocInfo<br/>SearchResult"]
        end

        subgraph "agents/ - Agent 层"
            base["base.py<br/>BaseAgent(abstract)"]
            supervisor["supervisor.py<br/>LangGraphSupervisor"]
            graph_builder["graph_builder.py<br/>StateGraph 定义"]
            agents_list["data_agent.py<br/>credit_agent.py<br/>risk_agent.py<br/>fraud_agent.py<br/>policy_agent.py<br/>decision_agent.py"]
        end

        subgraph "docs/ - 文档处理"
            parser["parser.py<br/>PDF/Word/TXT分析"]
            chunker["chunker.py<br/>智能分段"]
            indexer["indexer.py<br/>ChromaDB + HNSW"]
        end

        subgraph "db/"
            database["database.py<br/>SQLite"]
        end

        subgraph "llm/"
            client["client.py<br/>DeepSeek API"]
        end

        subgraph "logging/"
            logger["logger.py<br/>Loguru"]
        end

        monitor["monitor.py<br/>Token/延迟监控"]
        tools["tools.py<br/>黑名单/多头借贷工具"]
        docs_manager["docs_manager.py<br/>文档编排"]
    end

    subgraph "frontend/ - React 前端"
        react["React + Vite"]
        components["Apple 风格组件<br/>TopNavBar/SideNavBar"]
        pages["5 个页面<br/>审核/历史/文档/监控/咨询"]
    end

    subgraph "配置文件"
        app_conf["app_config.yaml"]
        scoring_conf["scoring.yaml"]
    end

    api --> supervisor
    supervisor --> graph_builder
    graph_builder --> agents_list
    agents_list --> base
    agents_list --> settings
    agents_list --> client
    agents_list --> logger
    agents_list --> tools
    policy_agent --> indexer
    supervisor --> database
    api --> docs_manager
    docs_manager --> parser
    docs_manager --> chunker
    docs_manager --> indexer
    settings --> app_conf
    settings --> scoring_conf
    react --> api
    api --> monitor
```

## 2. 类图

```mermaid
classDiagram
    class ConfigLoader {
        +load_app_config() dict
        +load_scoring_config() dict
        +get_threshold(agent, rule) float
        +get_agent_weight(name) float
    }

    class BaseAgent {
        #agent_name str
        #config_loader ConfigLoader
        #llm_client LLMClient
        #logger Logger
        +execute(application) AgentOutput
        #_validate_input() bool
        #_apply_rules() dict
        #_call_llm(app, rules) str|None
        #_build_prompt(app, rules) str
        #_build_output(status, risk, score, ...) AgentOutput
        #_parse_llm_risk(text) str|None
    }

    class DataAgent {
        +_apply_rules() dict
    }
    class CreditAgent {
        +_apply_rules() dict
    }
    class RiskAgent {
        +_apply_rules() dict
    }
    class FraudAgent {
        +_call_tools(app) dict
        +_apply_rules() dict
    }
    class PolicyAgent {
        +_search_policies(app) list[str]
        +_apply_rules() dict
    }
    class DecisionAgent {
        +make_decision(outputs, app) dict
    }

    class LangGraphSupervisor {
        -agents dict[str, BaseAgent]
        -graph StateGraph
        +run(application) ReviewState
        +run_stream(application) Generator
    }

    class LLMClient {
        +chat(messages, retry) str
        +chat_with_usage(messages) dict
    }

    class DatabaseManager {
        +init_db()
        +save_application(data) int
        +save_agent_result(id, name, ...) int
        +save_decision(id, decision, ...) int
    }

    class DocManager {
        +indexer Indexer
        +upload(filename, path) DocInfo
        +delete(doc_id) bool
        +list(page, size) list[DocInfo]
        +search(query, k) list[SearchResult]
    }

    class Monitor {
        +start_review(id) ReviewMetrics
        +get_stats() dict
        +get_agent_stats() list
    }

    BaseAgent <|-- DataAgent : extends
    BaseAgent <|-- CreditAgent : extends
    BaseAgent <|-- RiskAgent : extends
    BaseAgent <|-- FraudAgent : extends
    BaseAgent <|-- PolicyAgent : extends
    LangGraphSupervisor *-- BaseAgent : holds 6 agents
    BaseAgent --> ConfigLoader : reads
    BaseAgent --> LLMClient : calls
    BaseAgent --> Logger : writes
    FraudAgent --> tools : calls tools
    PolicyAgent --> DocManager : RAG search
    LangGraphSupervisor --> DatabaseManager : persists
    DocManager --> Indexer : vector search
```

## 3. LangGraph 流程图

```mermaid
graph TD
    START((用户提交表单)) --> SG[Supervisor<br/>graph.invoke]

    SG --> FN_parallel[前 4 个 Agent 并行]
    
    subgraph "并行执行"
        DA[data_agent] --> SYNC[synchronizer<br/>全部完成检查]
        CA[credit_agent] --> SYNC
        RA[risk_agent] --> SYNC
        FA[fraud_agent] --> SYNC
    end

    SYNC --> PA[policy_agent<br/>+ RAG 检索]

    PA --> FRC{fast_reject_check}
    FRC -->|LTV>100% 或 欺诈≥2 或<br/>政策分≥40 或 ≥2个high| REJ((拒绝))
    FRC -->|都不满足| DEC[decision_agent<br/>加权评分汇总]
    DEC --> DONE[返回结果]
    
    subgraph "快速拒绝规则"
        R1[购房 LTV>100%]
        R2[欺诈发现≥2条]
        R3[政策评分≥40]
        R4[≥2个Agent high]
    end
```

## 4. 组件交互序列图

```mermaid
sequenceDiagram
    participant User as 用户
    participant Frontend as React 前端
    participant API as FastAPI
    participant Supervisor as LangGraphSupervisor
    participant Agents as Agent(×6)
    participant LLM as DeepSeek
    participant DB as SQLite
    participant Chroma as ChromaDB
    participant Monitor as Monitor

    rect rgb(240, 248, 255)
        Note over User,Monitor: 应用启动
        API->>DB: init_db() 建表
        API->>Supervisor: 创建 6 个 Agent
    end

    rect rgb(255, 248, 240)
        Note over User,Monitor: 提交审核
        User->>Frontend: 填写表单
        Frontend->>API: POST /review/stream (SSE)
        API->>DB: save_application()
        API->>Supervisor: run(application)
        Supervisor->>Supervisor: graph.invoke(state)
        
        par 并行执行
            Supervisor->>DataAgent: execute()
            Supervisor->>CreditAgent: execute()
            Supervisor->>RiskAgent: execute()
            Supervisor->>FraudAgent: execute()
        end

        FraudAgent->>FraudAgent: _call_tools() 黑名单查询
        Supervisor->>PolicyAgent: execute()
        PolicyAgent->>Chroma: 检索政策文档
        Chroma-->>PolicyAgent: top-3 结果
        PolicyAgent->>LLM: 政策合规分析
        LLM-->>PolicyAgent: 分析结果

        Supervisor->>DecisionAgent: make_decision()
        DecisionAgent->>DecisionAgent: 加权评分
        DecisionAgent-->>Supervisor: 决策结果

        Supervisor->>DB: save_agent_result() ×6
        Supervisor->>DB: save_decision()
        Supervisor->>Monitor: 记录 Token/耗时

        API-->>Frontend: SSE 逐个推送 Agent 结果
        Frontend-->>User: 实时显示 Agent 卡片
    end
```
