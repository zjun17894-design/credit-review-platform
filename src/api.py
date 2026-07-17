"""FastAPI 入口 — 多智能体信贷审核 REST API"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import Optional

from src.credit_review.agents.supervisor import LangGraphSupervisor
from src.credit_review.llm.client import LLMClient
from src.credit_review.config.settings import ConfigLoader

app = FastAPI(title="AI 信贷审核系统 API", version="0.1.0")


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
    id_number: Optional[str] = Field(None, description="身份证号（用于 MCP 工具查询）")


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


@app.on_event("startup")
def startup():
    global supervisor
    config_loader = ConfigLoader()
    app_config = config_loader.load_app_config()
    llm_client = LLMClient.from_config(app_config.get("llm", {}))
    supervisor = LangGraphSupervisor(llm_client=llm_client)


# ---------- API 端点 ----------

@app.get("/")
def root():
    return {"service": "AI 信贷审核系统", "version": "0.1.0"}


@app.post("/review", response_model=ReviewResponse)
def review_application(req: LoanRequest):
    """提交贷款申请，执行完整审核流程"""
    if supervisor is None:
        raise HTTPException(status_code=503, detail="服务未初始化")

    application = req.model_dump()
    result = supervisor.run(application)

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
def review_application_stream(req: LoanRequest):
    """提交贷款申请，流式返回每个 Agent 的完成事件（SSE 格式）"""
    from fastapi.responses import StreamingResponse
    import json

    if supervisor is None:
        raise HTTPException(status_code=503, detail="服务未初始化")

    application = req.model_dump()

    async def event_stream():
        for event in supervisor.run_stream(application):
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/health")
def health():
    return {"status": "ok"}
