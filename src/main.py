"""多智能体信贷审核平台 — Streamlit 主入口"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
from dotenv import load_dotenv
load_dotenv()

from src.credit_review.models.schemas import LoanApplication
from src.credit_review.agents.supervisor import LangGraphSupervisor
from src.credit_review.ui.form import render_application_form, render_sidebar
from src.credit_review.ui.results import (
    render_streaming_results, render_decision_banner, render_agent_details
)

st.set_page_config(page_title="AI 信贷审核系统", page_icon="🏦", layout="wide")

@st.cache_resource
def init_supervisor():
    from src.credit_review.llm.client import LLMClient
    from src.credit_review.config.settings import ConfigLoader

    config_loader = ConfigLoader()
    app_config = config_loader.load_app_config()
    llm_config = app_config.get("llm", {})

    llm_client = LLMClient.from_config(llm_config)
    return LangGraphSupervisor(llm_client=llm_client)

def main():
    st.title("🏦 多智能体信贷审核系统")
    st.markdown("> 多个 AI 智能体像银行信贷团队一样协作分析 → 输出决策")

    render_sidebar()

    if "supervisor" not in st.session_state:
        st.session_state.supervisor = init_supervisor()
        st.session_state.history = []

    # 预设案例
    if "preset" in st.session_state:
        p = st.session_state.pop("preset")
        presets = {
            "approved": {"applicant_name":"张三","age":32,"annual_income":600000.0,"employment_status":"受雇","work_years":5,"loan_amount":1500000.0,"loan_purpose":"购房","credit_score":780,"existing_debt":200000.0,"down_payment":500000.0},
            "rejected": {"applicant_name":"李四","age":25,"annual_income":120000.0,"employment_status":"受雇","work_years":1,"loan_amount":800000.0,"loan_purpose":"消费","credit_score":520,"existing_debt":300000.0,"down_payment":0.0},
            "manual_review": {"applicant_name":"王五","age":45,"annual_income":300000.0,"employment_status":"自雇","work_years":3,"loan_amount":1000000.0,"loan_purpose":"购车","credit_score":650,"existing_debt":500000.0,"down_payment":200000.0},
        }
        if p in presets:
            run_review(presets[p])

    tab1, tab2 = st.tabs(["📝 提交申请", "📋 审核记录"])

    with tab1:
        application = render_application_form()
        if application:
            run_review(application)

    with tab2:
        st.markdown("### 审核历史记录")
        if st.session_state.history:
            for r in reversed(st.session_state.history[-20:]):
                e = {"approved":"✅","rejected":"⛔","manual_review":"⚠️"}.get(r["decision"],"❓")
                st.markdown(f"{e} **{r['applicant']}** — {r['decision']} ({r['time']})")
        else:
            st.info("暂无审核记录")


def run_review(application: dict):
    import datetime
    sup = st.session_state.supervisor
    st.markdown("---\n### 🔄 审核进行中...")
    events = sup.run_stream(LoanApplication(**application))
    decision, results = render_streaming_results(events)
    if decision:
        render_decision_banner(decision)
        render_agent_details(results)
        st.session_state.history.append({
            "applicant": application["applicant_name"],
            "decision": decision,
            "time": datetime.datetime.now().strftime("%H:%M:%S"),
        })

if __name__ == "__main__":
    main()
