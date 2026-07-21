"""FastAPI 入口 — 多智能体信贷审核 REST API（异步）"""
import sys, os, asyncio, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, HTTPException, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel, Field
from typing import Optional

from src.credit_review.docs_manager import doc_manager

from src.credit_review.agents.supervisor import LangGraphSupervisor
from src.credit_review.llm.client import LLMClient
from src.credit_review.config.settings import ConfigLoader
from src.credit_review.monitor import monitor

app = FastAPI(title="AI 信贷审核系统 API", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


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



@app.get("/check-id/{id_number}")
async def check_id_number(id_number: str):
    """检查身份证号是否已被使用"""
    import sqlite3
    db_path = os.path.join(os.path.dirname(__file__), "..", "data", "credit_review.db")
    if os.path.exists(db_path):
        try:
            conn = sqlite3.connect(db_path)
            c = conn.execute("SELECT COUNT(*) FROM loan_applications WHERE id_number=?", (id_number,))
            count = c.fetchone()[0]
            conn.close()
            return {"exists": count > 0, "count": count}
        except Exception as e:
            stats["error"] = str(e)
    return {"exists": False, "count": 0}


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
            if event.get("node") == "__end__":
                metrics.finish(event.get("result", {}).get("final_decision", "manual_review"))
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

    # 使用 DocManager 检索
    from src.credit_review.docs_manager import doc_manager
    loop = asyncio.get_event_loop()
    results = await loop.run_in_executor(None, doc_manager.search, req.question, 3)
    policies = [r.text for r in results] if results else ["暂无相关政策文档"]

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


# ---------- 审核历史查询（SQLite）----------


@app.get("/reviews")
async def get_reviews():
    """从 SQLite + monitor 获取审核历史"""
    import sqlite3
    reviews = []
    db_path = os.path.join(os.path.dirname(__file__), "..", "data", "credit_review.db")
    if os.path.exists(db_path):
        try:
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.execute("SELECT a.id, a.applicant_name, d.decision, d.created_at FROM review_decisions d JOIN loan_applications a ON a.id = d.application_id ORDER BY d.id DESC LIMIT 50")
            for r in cursor.fetchall():
                cur2 = conn.execute("SELECT SUM(LENGTH(COALESCE(summary,''))) as t, SUM(duration_ms) as d FROM agent_results WHERE application_id=?", (r["id"],))
                ar = cur2.fetchone()
                tokens = ar["t"] if ar["t"] else 0
                duration = ar["d"] if ar["d"] else 0
                reviews.append({"id": r["id"], "applicant": r["applicant_name"], "decision": r["decision"], "timestamp": r["created_at"], "total_tokens": tokens, "total_duration_ms": duration})
            conn.close()
        except Exception as e:
            stats["error"] = str(e)
    for rev in reviews:
        m = monitor.get_review(str(rev["id"]))
        if m and m.decision:
            d = m.to_dict()
            rev["total_tokens"] = d.get("total_tokens", rev["total_tokens"])
            rev["total_duration_ms"] = d.get("total_duration_ms", 0)
    return {"reviews": reviews}


# ---------- 文档管理 ----------


@app.post("/documents/upload", response_model=UploadResponse)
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


@app.delete("/documents/{doc_id}")
async def delete_doc(doc_id: str):
    """删除文档"""
    loop = asyncio.get_event_loop()
    ok = await loop.run_in_executor(None, doc_manager.delete, doc_id)
    if not ok:
        raise HTTPException(404, "文档不存在")
    return {"message": "删除成功", "doc_id": doc_id}


@app.get("/documents/stats")
async def doc_stats():
    """索引统计"""
    return doc_manager.stats()


@app.get("/documents")
async def list_docs(page: int = 1, size: int = 20):
    """文档列表"""
    docs = doc_manager.list(page, size)
    return {"docs": [d.dict() for d in docs], "page": page, "size": size}


@app.post("/documents/search")
async def search_docs(data: dict):
    """检索测试：输入查询，返回 top-k 结果"""
    query = data.get("query", "")
    k = min(data.get("k", 3), 20)
    results = doc_manager.search(query, k)
    return {"results": [r.dict() for r in results]}


@app.post("/documents/reindex")
async def reindex():
    """重建 HNSW 索引"""
    result = doc_manager.reindex()
    return {"message": "重建完成", **result}


@app.get("/documents/{doc_id}")
async def get_doc(doc_id: str):
    """文档详情"""
    info = doc_manager.get(doc_id)
    if not info:
        raise HTTPException(404, "文档不存在")
    return info


# ---------- 监控仪表盘 ----------

@app.get("/monitor")
async def get_monitor():
    """获取所有审核的汇总统计（从 SQLite）"""
    import sqlite3
    db_path = os.path.join(os.path.dirname(__file__), "..", "data", "credit_review.db")
    stats = {"total_reviews": 0, "total_tokens": 0, "avg_tokens": 0, "total_cost": 0, "avg_duration_ms": 0, "decision_distribution": {}}
    if os.path.exists(db_path):
        try:
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            cur = conn.execute("SELECT COUNT(*) as c FROM review_decisions")
            total = cur.fetchone()["c"]
            cur = conn.execute("SELECT decision, COUNT(*) as c FROM review_decisions GROUP BY decision")
            dist = {r["decision"]: r["c"] for r in cur.fetchall()}
            cur = conn.execute("SELECT SUM(LENGTH(COALESCE(ar.summary,''))) as t FROM agent_results ar JOIN review_decisions d ON d.application_id = ar.application_id")
            row = cur.fetchone()
            tokens = row["t"] or 0
            cur2 = conn.execute("SELECT AVG(duration_ms) FROM agent_results WHERE duration_ms > 0")
            avg_dur = cur2.fetchone()[0] or 0
            conn.close()
            avg_tok = round(tokens / total, 0) if total > 0 else 0
            stats = {"total_reviews": total, "total_tokens": tokens, "avg_tokens": avg_tok, "total_cost": round(tokens * 0.0000005, 4), "avg_duration_ms": round(avg_dur, 1), "decision_distribution": dist}
        except Exception as e:
            stats["error"] = str(e)
    return stats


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
