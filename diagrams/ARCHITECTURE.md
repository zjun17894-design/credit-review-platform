# 多智能体信贷审核平台 — 架构图

## 1. 模块架构图

```mermaid
graph TD
    subgraph "src/ - 应用源码"
        main["main.py<br/>Streamlit 入口"]

        subgraph "config/"
            settings["settings.py<br/>ConfigLoader"]
        end

        subgraph "models/"
            schemas["schemas.py<br/>LoanApplication<br/>AgentOutput<br/>CreditReviewState"]
        end

        subgraph "agents/ - Agent 层"
            base["base.py<br/>BaseAgent(abstract)"]
            supervisor["supervisor.py<br/>SupervisorAgent"]
            agents_list["data_agent.py<br/>credit_agent.py<br/>risk_agent.py<br/>fraud_agent.py<br/>policy_agent.py<br/>decision_agent.py"]
        end

        subgraph "rag/"
            vector_store["vector_store.py<br/>ChromaDB封装"]
        end

        subgraph "db/"
            database["database.py<br/>SQLite连接/建表"]
            repository["repository.py<br/>CRUD操作"]
        end

        subgraph "llm/"
            client["client.py<br/>DeepSeek API调用"]
        end

        subgraph "logging/"
            logger["logger.py<br/>Loguru配置+轨迹"]
        end

        subgraph "ui/"
            form["form.py<br/>贷款表单组件"]
            results["results.py<br/>结果展示组件"]
        end
    end

    subgraph "配置文件"
        app_conf["app_config.yaml<br/>LLM/路径/日志/Streamlit"]
        scoring_conf["scoring.yaml<br/>权重/阈值/规则"]
    end

    main --> form
    main --> results
    main --> supervisor
    supervisor --> agents_list
    agents_list --> base
    agents_list --> settings
    agents_list --> client
    agents_list --> logger
    policy_agent --> vector_store
    supervisor --> repository
    repository --> database
    settings --> app_conf
    settings --> scoring_conf
```

## 2. 类图

```mermaid
classDiagram
    class ConfigLoader {
        +load_app_config() dict
        +load_scoring_config() dict
        +get_threshold(agent, rule) float
    }

    class BaseAgent {
        #config dict
        #llm LLMClient
        #logger Logger
        +execute(application) AgentOutput
        #_validate_input() bool
        #_apply_rules() dict
        #_call_llm(score) str|None
        #_build_output(score, text) AgentOutput
    }

    class DataAgent {
        +_validate_input() bool
        +_apply_rules() dict
    }

    class CreditAgent {
        +_validate_input() bool
        +_apply_rules() dict
    }

    class RiskAgent {
        +_validate_input() bool
        +_apply_rules() dict
    }

    class FraudAgent {
        +_validate_input() bool
        +_apply_rules() dict
    }

    class PolicyAgent {
        +_validate_input() bool
        +_apply_rules() dict
    }

    class DecisionAgent {
        +_apply_rules() dict
        +_call_llm(score) None
    }

    class SupervisorAgent {
        -agents dict[str, BaseAgent]
        -task_board dict
        +run(application) CreditReviewState
        -_build_graph() StateGraph
        -_init_task_board() dict
    }

    class LLMClient {
        +chat(messages, temp) str
        +with_retry(messages) str
    }

    class VectorStore {
        +add_policies(policies)
        +search(query, k) list[str]
    }

    class DatabaseManager {
        +init_db()
        +save_application(data) int
        +save_agent_result(app_id, output)
        +save_decision(app_id, decision)
    }

    class Logger {
        +log_agent_execution(agent, dur, status)
        +get_recent_logs(n) list
    }

    BaseAgent <|-- DataAgent : extends
    BaseAgent <|-- CreditAgent : extends
    BaseAgent <|-- RiskAgent : extends
    BaseAgent <|-- FraudAgent : extends
    BaseAgent <|-- PolicyAgent : extends
    BaseAgent <|-- DecisionAgent : extends
    SupervisorAgent *-- BaseAgent : holds 6 agents
    BaseAgent --> ConfigLoader : reads
    BaseAgent --> LLMClient : calls
    BaseAgent --> Logger : writes
    PolicyAgent --> VectorStore : RAG search
    SupervisorAgent --> DatabaseManager : persists
```

## 3. LangGraph 流程图

```mermaid
graph LR
    subgraph "审核流程"
        START((用户提交表单))
        START --> SG[SupervisorAgent<br/>_build_graph]
        SG --> GRAPH[StateGraph.invoke]

        GRAPH --> DN[data_node<br/>DataAgent.execute]
        DN --> CN[credit_node<br/>CreditAgent.execute]
        CN --> RN[risk_node<br/>RiskAgent.execute]
        RN --> FN[fraud_node<br/>FraudAgent.execute]
        FN --> PN[policy_node<br/>PolicyAgent.execute<br/>+ RAG检索]
        PN --> DECN[decision_node<br/>DecisionAgent.execute<br/>纯规则汇总]
        DECN --> DONE[Supervisor<br/>汇总结果]
    end

    subgraph "条件路由"
        DIR{{"当前Agent<br/>status=error?"}}
        DIR -- "是" --> MANUAL["manual_review<br/>跳过后续Agent"]
        DIR -- "否" --> NEXT["路由到下一个Agent"]
    end

    subgraph "持久化"
        DONE --> DB[(SQLite<br/>credit_review.db)]
    end

    subgraph "展示"
        DB --> UI[Streamlit<br/>results.py]
    end

    DN --> DIR
    CN --> DIR
    RN --> DIR
    FN --> DIR
    PN --> DIR
```

## 4. 组件交互序列图

```mermaid
sequenceDiagram
    participant User as 用户
    participant Streamlit as Streamlit UI
    participant Config as ConfigLoader
    participant Supervisor as SupervisorAgent
    participant Agent as 专业Agent(x6)
    participant RAG as ChromaDB
    participant LLM as DeepSeek API
    participant DB as SQLite
    participant Log as Logger

    rect rgb(240, 248, 255)
        Note over User,Log: 应用启动阶段
        Streamlit->>Config: 加载 app_config.yaml
        Streamlit->>Config: 加载 scoring.yaml
        Streamlit->>LLM: 初始化 LLMClient
        Streamlit->>DB: init_db() 建表
        Streamlit->>RAG: 初始化 VectorStore
        Streamlit->>Supervisor: 实例化 6 个 Agent
    end

    rect rgb(255, 248, 240)
        Note over User,Log: 一次审核请求
        User->>Streamlit: 填写贷款申请表
        Streamlit->>DB: save_application() -> id
        Streamlit->>Supervisor: run(application)
        Supervisor->>Supervisor: _build_graph()
        Supervisor->>Supervisor: graph.invoke(state)

        loop 每个 Agent
            Supervisor->>Agent: agent.execute(app)
            Agent->>Agent: _validate_input()
            Agent->>Agent: _apply_rules()
            alt 需要 LLM
                Agent->>LLM: _call_llm(score_data)
                LLM-->>Agent: narrative text
            else DecisionAgent
                Agent->>Agent: 跳过 LLM，纯规则汇总
            end
            Agent->>Agent: _build_output()
            Agent->>DB: save_agent_result()
            Agent->>Log: 记录执行轨迹
            Agent-->>Supervisor: AgentOutput
        end

        Supervisor->>Supervisor: 加权评分
        Supervisor->>Supervisor: 生成最终决策
        Supervisor->>DB: save_decision()
        Supervisor-->>Streamlit: CreditReviewState
    end

    rect rgb(240, 255, 240)
        Note over User,Log: 结果展示
        Streamlit->>User: 显示各 Agent 评分卡片
        Streamlit->>User: 显示最终决策结果
        Streamlit->>User: 人工审核提示(如需要)
    end
```
