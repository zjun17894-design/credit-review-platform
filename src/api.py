"""FastAPI 入口 — 多智能体信贷审核 REST API（异步）"""
import sys, os, asyncio, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel, Field
from typing import Optional

from src.credit_review.agents.supervisor import LangGraphSupervisor
from src.credit_review.llm.client import LLMClient
from src.credit_review.config.settings import ConfigLoader

app = FastAPI(title="AI 信贷审核系统 API", version="0.2.0")


# ---------- 请求/响应模型 ----------

class LoanRequest(BaseModel):
    applicant_name: str = Field(..., description="申请人姓名")
    age: int = Field(..., ge=18, le=70, description="年龄")
    annual_income: float = Field(..., ge=0, description="年收入（元）")
    employment_status: str = Field(..., pattern="^(受雇|自雇|退休|无业)$")
    work_years: int = Field(..., ge=0, le=50)
    loan_amount: float = Field(..., ge=0, description="贷款金额（元）")
    loan_purpose: str = Field(..., pattern="^(购房|购车|消费|教育)$")
    credit_score: Optional[int] = Field(None, ge=300, le=850)
    existing_debt: float = Field(0, ge=0)
    down_payment: float = Field(0, ge=0)
    id_number: Optional[str] = Field(None, description="身份证号（用于工具查询）")


class ChatRequest(BaseModel):
    question: str = Field(..., description="用户问题")
    history: list[dict] = Field(default_factory=list)


class AgentResult(BaseModel):
    agent_name: str
    status: str
    risk_level: str
    score: float
    summary: str
    findings: list[str]


class ReviewResponse(BaseModel):
    final_decision: str
    data_result: Optional[AgentResult] = None
    credit_result: Optional[AgentResult] = None
    risk_result: Optional[AgentResult] = None
    fraud_result: Optional[AgentResult] = None
    policy_result: Optional[AgentResult] = None
    errors: list[str] = []


# ---------- 初始化 ----------

supervisor: LangGraphSupervisor | None = None
llm_client: LLMClient | None = None


@app.on_event("startup")
async def startup():
    global supervisor, llm_client
    config_loader = ConfigLoader()
    app_config = config_loader.load_app_config()
    llm_client = LLMClient.from_config(app_config.get("llm", {}))
    # 耗时初始化放到线程池，不阻塞启动
    loop = asyncio.get_event_loop()
    supervisor = await loop.run_in_executor(
        None, lambda: LangGraphSupervisor(llm_client=llm_client)
    )


# ---------- API 端点 ----------

@app.get("/")
async def root():
    return {"service": "AI 信贷审核系统", "version": "0.2.0", "status": "async"}


@app.get("/chat", response_class=HTMLResponse)
async def chat_page():
    return """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>贷款政策咨询</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: -apple-system, sans-serif; background: #f5f7fa; display: flex; justify-content: center; padding: 20px; }
        .chat-box { width: 600px; background: white; border-radius: 12px; box-shadow: 0 2px 12px rgba(0,0,0,0.1); display: flex; flex-direction: column; height: 90vh; }
        .header { padding: 20px; border-bottom: 1px solid #eee; }
        .header h1 { font-size: 18px; color: #1a1a2e; }
        .header p { font-size: 13px; color: #666; margin-top: 4px; }
        .messages { flex: 1; overflow-y: auto; padding: 20px; display: flex; flex-direction: column; gap: 12px; }
        .msg { max-width: 80%; padding: 12px 16px; border-radius: 12px; font-size: 14px; line-height: 1.6; }
        .user { background: #e3f2fd; align-self: flex-end; }
        .bot { background: #f0f0f0; align-self: flex-start; white-space: pre-wrap; }
        .input-area { padding: 16px; border-top: 1px solid #eee; display: flex; gap: 8px; }
        .input-area input { flex: 1; padding: 10px 14px; border: 1px solid #ddd; border-radius: 8px; font-size: 14px; outline: none; }
        .input-area input:focus { border-color: #1976d2; }
        .input-area button { padding: 10px 20px; background: #1976d2; color: white; border: none; border-radius: 8px; cursor: pointer; font-size: 14px; }
        .input-area button:hover { background: #1565c0; }
        .input-area button:disabled { background: #ccc; }
        .loading::after { content: '...'; animation: dots 1.5s steps(3) infinite; }
        @keyframes dots { 0% { content: '.'; } 33% { content: '..'; } 66% { content: '...'; } }
        .suggestions { display: flex; gap: 6px; flex-wrap: wrap; padding: 0 20px 12px; }
        .suggestions button { padding: 6px 12px; background: #e8f0fe; border: 1px solid #c5d9f2; border-radius: 16px; font-size: 12px; color: #1976d2; cursor: pointer; }
        .suggestions button:hover { background: #d0e3fc; }
    </style>
</head>
<body>
<div class="chat-box">
    <div class="header">
        <h1>🏦 贷款政策咨询</h1>
        <p>问我关于贷款政策的问题</p>
    </div>
    <div class="messages" id="messages"></div>
    <div class="suggestions" id="suggestions">
        <button onclick="ask('房贷首付比例最低多少？')">房贷首付比例</button>
        <button onclick="ask('消费贷最高额度多少？')">消费贷额度</button>
        <button onclick="ask('LTV是什么意思？')">什么是LTV</button>
        <button onclick="ask('车贷期限最长几年？')">车贷期限</button>
    </div>
    <div class="input-area">
        <input id="input" placeholder="输入你的问题..." onkeydown="if(event.key==='Enter') send()">
        <button id="sendBtn" onclick="send()">发送</button>
    </div>
</div>
<script>
const msgBox = document.getElementById('messages');
const input = document.getElementById('input');
const btn = document.getElementById('sendBtn');
function addMsg(role, text) {
    const div = document.createElement('div');
    div.className = 'msg ' + role;
    div.textContent = text;
    msgBox.appendChild(div);
    msgBox.scrollTop = msgBox.scrollHeight;
}
async function ask(q) { input.value = q; send(); }
async function send() {
    const q = input.value.trim();
    if (!q) return;
    input.value = '';
    addMsg('user', q);
    btn.disabled = true;
    const loadingDiv = document.createElement('div');
    loadingDiv.className = 'msg bot loading';
    loadingDiv.textContent = '思考';
    msgBox.appendChild(loadingDiv);
    try {
        const res = await fetch('/chat', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({question: q})});
        const data = await res.json();
        loadingDiv.remove();
        addMsg('bot', data.answer || '暂时不可用');
    } catch(e) {
        loadingDiv.remove();
        addMsg('bot', '网络错误');
    }
    btn.disabled = false;
}
</script>
</body>
</html>"""


@app.post("/review", response_model=ReviewResponse)
async def review_application(req: LoanRequest):
    """提交贷款申请，执行完整审核流程（异步）"""
    if supervisor is None:
        raise HTTPException(status_code=503, detail="服务未初始化")

    application = req.model_dump()

    # 耗时操作放到线程池
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(None, supervisor.run, application)

    def _to_agent(r):
        if not r:
            return None
        return AgentResult(
            agent_name=r.get("agent_name", ""),
            status=r.get("status", ""),
            risk_level=r.get("risk_level", ""),
            score=r.get("score", 0),
            summary=r.get("summary", ""),
            findings=r.get("findings", []),
        )

    return ReviewResponse(
        final_decision=result.get("final_decision", "error"),
        data_result=_to_agent(result.get("data_result")),
        credit_result=_to_agent(result.get("credit_result")),
        risk_result=_to_agent(result.get("risk_result")),
        fraud_result=_to_agent(result.get("fraud_result")),
        policy_result=_to_agent(result.get("policy_result")),
        errors=result.get("errors", []),
    )


@app.post("/review/stream")
async def review_application_stream(req: LoanRequest):
    """提交贷款申请，流式返回每个 Agent 的完成事件（SSE）"""
    import threading

    if supervisor is None:
        raise HTTPException(status_code=503, detail="服务未初始化")

    application = req.model_dump()

    async def event_stream():
        loop = asyncio.get_event_loop()
        queue = asyncio.Queue()

        def _run():
            try:
                for event in supervisor.run_stream(application):
                    asyncio.run_coroutine_threadsafe(queue.put(event), loop)
            finally:
                asyncio.run_coroutine_threadsafe(queue.put(None), loop)

        threading.Thread(target=_run, daemon=True).start()

        while True:
            event = await queue.get()
            if event is None:
                break
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/chat")
async def chat(req: ChatRequest):
    """贷款政策咨询对话（异步）"""
    if llm_client is None:
        raise HTTPException(status_code=503, detail="LLM 未初始化")

    # 异步加载 RAG
    from src.credit_review.rag.vector_store import VectorStore
    loop = asyncio.get_event_loop()
    vs = await loop.run_in_executor(None, lambda: VectorStore())

    try:
        await loop.run_in_executor(None, vs.initialize)
        policies = await loop.run_in_executor(None, vs.search, req.question, 3)
    except Exception:
        policies = [p["content"] for p in VectorStore.get_default_policies()[:3]]

    policy_text = "\n\n".join(policies)
    system_prompt = (
        f"你是一个专业的贷款政策顾问。请根据以下贷款政策条款回答用户问题。\n"
        f"回答简洁准确。\n\n【贷款政策条款】\n{policy_text}"
    )

    messages = [{"role": "system", "content": system_prompt}]
    for msg in req.history:
        messages.append(msg)
    messages.append({"role": "user", "content": req.question})

    result = await loop.run_in_executor(None, llm_client.chat, messages)
    return {"answer": result or "服务暂时不可用"}


@app.get("/health")
async def health():
    return {"status": "ok", "version": "0.2.0"}
