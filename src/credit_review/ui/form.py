"""贷款申请表单组件"""
import streamlit as st
from src.credit_review.models.schemas import LoanApplication


def render_application_form() -> dict | None:
    """渲染贷款申请表单，提交时返回 LoanApplication dict"""
    with st.form("loan_application_form"):
        col1, col2 = st.columns(2)

        with col1:
            applicant_name = st.text_input("申请人姓名", value="张三")
            age = st.number_input("年龄", min_value=18, max_value=70, value=32)
            annual_income = st.number_input("年收入（元）", min_value=0.0, value=600000.0, step=10000.0, format="%.0f")
            employment_status = st.selectbox("就业状态", ["受雇", "自雇", "退休", "无业"])
            work_years = st.number_input("工作年限", min_value=0, max_value=50, value=5)

        with col2:
            loan_amount = st.number_input("贷款金额（元）", min_value=0.0, value=1500000.0, step=100000.0, format="%.0f")
            loan_purpose = st.selectbox("贷款用途", ["购房", "购车", "消费", "教育"])
            credit_score = st.number_input("信用分数", min_value=300, max_value=850, value=780, step=10)
            existing_debt = st.number_input("现有负债（元）", min_value=0.0, value=200000.0, step=10000.0, format="%.0f")
            down_payment = st.number_input("首付金额（元）", min_value=0.0, value=500000.0, step=10000.0, format="%.0f")

        submitted = st.form_submit_button("🚀 提交审核", type="primary", use_container_width=True)

        if submitted:
            if not applicant_name.strip():
                st.error("请输入申请人姓名")
                return None
            if loan_amount <= 0:
                st.error("贷款金额必须大于 0")
                return None
            return {
                "applicant_name": applicant_name.strip(),
                "age": int(age),
                "annual_income": float(annual_income),
                "employment_status": employment_status,
                "work_years": int(work_years),
                "loan_amount": float(loan_amount),
                "loan_purpose": loan_purpose,
                "credit_score": int(credit_score),
                "existing_debt": float(existing_debt),
                "down_payment": float(down_payment),
            }
    return None


def render_sidebar():
    """渲染侧边栏"""
    with st.sidebar:
        st.markdown("### 🏦 AI 信贷审核团队")
        st.markdown("---")
        st.markdown("**团队成员：**")
        st.markdown("- 📋 **申请资料 Agent** — 数据验证")
        st.markdown("- 📊 **征信分析 Agent** — 信用+负债")
        st.markdown("- ⚖️ **风险评估 Agent** — 还款能力")
        st.markdown("- 🔍 **反欺诈 Agent** — 异常检测")
        st.markdown("- 📜 **贷款政策 Agent** — RAG 合规")
        st.markdown("- ✅ **审批决策 Agent** — 汇总评分")
        st.markdown("---")
        st.markdown("### 📂 预设案例")
        if st.button("📌 案例 1：优质客户（批准）"):
            st.session_state.preset = "approved"
            st.rerun()
        if st.button("📌 案例 2：高风险（拒绝）"):
            st.session_state.preset = "rejected"
            st.rerun()
        if st.button("📌 案例 3：人工审核"):
            st.session_state.preset = "manual_review"
            st.rerun()
