"""FastAPI 入口 — 多智能体信贷审核 REST API（异步）"""
import sys, os, asyncio, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, HTTPException, File, UploadFile
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel, Field
from typing import Optional

from src.credit_review.docs_manager import doc_manager

from src.credit_review.agents.supervisor import LangGraphSupervisor
from src.credit_review.llm.client import LLMClient
from src.credit_review.config.settings import ConfigLoader
from src.credit_review.monitor import monitor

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


class UploadResponse(BaseModel):
    doc_id: str
    filename: str
    chunk_count: int
    message: str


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
    """提交贷款申请，执行完整审核流程（异步，含监控）"""
    import uuid
    if supervisor is None:
        raise HTTPException(status_code=503, detail="服务未初始化")

    application = req.model_dump()
    review_id = str(uuid.uuid4())[:8]

    # 启动监控
    metrics = monitor.start_review(review_id)
    metrics.set_applicant(application.get("applicant_name", ""))

    loop = asyncio.get_event_loop()
    try:
        result = await loop.run_in_executor(None, supervisor.run, application)
        metrics.finish(result.get("final_decision", "error"))
    except Exception as e:
        metrics.add_error(str(e))
        metrics.finish("error")
        raise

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


# ---------- 文档管理 ----------


@app.post("/docs/upload", response_model=UploadResponse)
async def upload_doc(file: UploadFile = File(...)):
    """上传文档并入库。支持 PDF/Word/TXT/MD/图片"""
    if file.filename is None:
        raise HTTPException(400, "文件名不能为空")
    ext = os.path.splitext(file.filename)[1].lower()
    supported = (".pdf", ".docx", ".doc", ".txt", ".md", ".png", ".jpg", ".jpeg")
    if ext not in supported:
        raise HTTPException(400, f"不支持的文件类型: {ext}")

    import tempfile
    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        loop = asyncio.get_event_loop()
        info = await loop.run_in_executor(None, doc_manager.upload, file.filename, tmp_path)
        return UploadResponse(doc_id=info.id, filename=info.filename,
                              chunk_count=info.chunk_count, message="上传成功")
    except ValueError as e:
        raise HTTPException(400, str(e))
    finally:
        os.unlink(tmp_path)


@app.put("/docs/{doc_id}", response_model=UploadResponse)
async def update_doc(doc_id: str, file: UploadFile = File(...)):
    """更新文档（删旧 + 重新上传）"""
    if file.filename is None:
        raise HTTPException(400, "文件名不能为空")
    ext = os.path.splitext(file.filename)[1].lower()

    import tempfile
    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        loop = asyncio.get_event_loop()
        info = await loop.run_in_executor(None, doc_manager.update, doc_id, file.filename, tmp_path)
        if info is None:
            raise HTTPException(404, "文档不存在")
        return UploadResponse(doc_id=info.id, filename=info.filename,
                              chunk_count=info.chunk_count, message="更新成功")
    except ValueError as e:
        raise HTTPException(400, str(e))
    finally:
        os.unlink(tmp_path)


@app.delete("/docs/{doc_id}")
async def delete_doc(doc_id: str):
    """删除文档"""
    loop = asyncio.get_event_loop()
    ok = await loop.run_in_executor(None, doc_manager.delete, doc_id)
    if not ok:
        raise HTTPException(404, "文档不存在")
    return {"message": "删除成功", "doc_id": doc_id}


@app.get("/docs/stats")
async def doc_stats():
    """索引统计"""
    return doc_manager.stats()


@app.get("/docs")
async def list_docs(page: int = 1, size: int = 20):
    """文档列表"""
    docs = doc_manager.list(page, size)
    return {"docs": [d.dict() for d in docs], "page": page, "size": size}


@app.post("/docs/search")
async def search_docs(data: dict):
    """检索测试：输入查询，返回 top-k 结果"""
    query = data.get("query", "")
    k = min(data.get("k", 3), 20)
    results = doc_manager.search(query, k)
    return {"results": [r.dict() for r in results]}


@app.post("/docs/reindex")
async def reindex():
    """重建 HNSW 索引"""
    result = doc_manager.reindex()
    return {"message": "重建完成", **result}


@app.get("/docs/{doc_id}")
async def get_doc(doc_id: str):
    """文档详情"""
    info = doc_manager.get(doc_id)
    if not info:
        raise HTTPException(404, "文档不存在")
    return info


# ---------- 监控仪表盘 ----------

@app.get("/monitor")
async def get_monitor():
    """获取所有审核的汇总统计（Token 消耗、延迟、决策分布）"""
    return monitor.get_stats()


@app.get("/monitor/agents")
async def get_agent_stats():
    """按 Agent 维度汇总统计"""
    return monitor.get_agent_stats()


@app.get("/monitor/reviews")
async def get_reviews():
    """返回最近 50 次审核的明细"""
    reviews = [r.to_dict() for r in list(monitor._reviews.values())[-50:]]
    return {"reviews": reviews[::-1]}


@app.get("/monitor/html")
async def monitor_html():
    """监控仪表盘页面"""
    return HTMLResponse("""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>审核监控仪表盘</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: -apple-system, sans-serif; background: #f5f7fa; padding: 30px; color: #333; }
        .container { max-width: 1000px; margin: 0 auto; }
        h1 { font-size: 24px; margin-bottom: 8px; }
        .subtitle { color: #666; margin-bottom: 24px; }
        .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 16px; margin-bottom: 30px; }
        .card { background: white; border-radius: 12px; padding: 20px; box-shadow: 0 1px 6px rgba(0,0,0,0.06); }
        .card .value { font-size: 28px; font-weight: 700; color: #1976d2; }
        .card .label { font-size: 13px; color: #888; margin-top: 4px; }
        .card .green { color: #2e7d32; }
        .card .red { color: #c62828; }
        .card .orange { color: #e65100; }
        table { width: 100%; background: white; border-radius: 12px; overflow: hidden; box-shadow: 0 1px 6px rgba(0,0,0,0.06); }
        th { background: #f0f4f8; padding: 12px 16px; text-align: left; font-size: 13px; color: #555; }
        td { padding: 12px 16px; font-size: 14px; border-top: 1px solid #f0f0f0; }
        .refresh-btn { padding: 8px 16px; background: #1976d2; color: white; border: none; border-radius: 6px; cursor: pointer; margin-bottom: 16px; }
    </style>
</head>
<body>
<div class="container">
    <h1>🏦 审核监控仪表盘</h1>
    <p class="subtitle">Token 消耗、延迟分布、Agent 性能</p>
    <button class="refresh-btn" onclick="load()">🔄 刷新</button>
    <div id="app"></div>
</div>
<script>
async function load() {
    const res = await fetch('/monitor');
    const data = await res.json();
    const agents = await (await fetch('/monitor/agents')).json();
    const reviews = await (await fetch('/monitor/reviews')).json();

    let html = '<div class="grid">';
    html += '<div class="card"><div class="value">' + (data.total_reviews||0) + '</div><div class="label">总审核次数</div></div>';
    html += '<div class="card"><div class="value green">' + (data.avg_tokens||0) + '</div><div class="label">平均 Token/次</div></div>';
    html += '<div class="card"><div class="value">' + (data.avg_duration_ms||0).toFixed(0) + 'ms</div><div class="label">平均延迟</div></div>';
    html += '<div class="card"><div class="value orange">' + (data.total_cost||0).toFixed(4) + '</div><div class="label">总花费 (¥)</div></div>';
    html += '</div>';

    html += '<h3 style="margin-bottom:12px;">Agent 性能</h3><table><tr><th>Agent</th><th>调用次数</th><th>平均耗时</th><th>平均 Token</th></tr>';
    for (const a of agents) {
        html += '<tr><td>' + a.agent + '</td><td>' + a.total_calls + '</td><td>' + a.avg_duration_ms + 'ms</td><td>' + a.avg_tokens + '</td></tr>';
    }
    html += '</table>';

    html += '<h3 style="margin:24px 0 12px;">最近审核</h3><table><tr><th>ID</th><th>申请人</th><th>决策</th><th>Token</th><th>耗时</th></tr>';
    for (const r of (reviews.reviews||[]).slice(0,10)) {
        const emoji = r.decision==='approved'?'✅':'⛔';
        html += '<tr><td>' + r.review_id + '</td><td>' + r.applicant + '</td><td>' + emoji + ' ' + r.decision + '</td><td>' + r.total_tokens + '</td><td>' + r.total_duration_ms + 'ms</td></tr>';
    }
    html += '</table>';

    document.getElementById('app').innerHTML = html;
}
load();
</script>
</body>
</html>""")
