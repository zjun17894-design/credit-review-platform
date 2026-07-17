"""审核结果展示组件"""
import streamlit as st


def render_streaming_results(events_generator):
    """流式展示审核进度和结果"""
    agent_names = {
        "data_agent": "📋 申请资料 Agent",
        "credit_agent": "📊 征信分析 Agent",
        "risk_agent": "⚖️ 风险评估 Agent",
        "fraud_agent": "🔍 反欺诈 Agent",
        "policy_agent": "📜 贷款政策 Agent",
        "decision_agent": "✅ 审批决策 Agent",
        "fast_reject_check": "🚫 快速拒绝检查",
        "synchronizer": "⏳ 同步中",
    }

    progress_bar = st.progress(0, text="正在初始化...")
    status_text = st.empty()
    results_container = st.container()

    completed_nodes = []
    results = {}
    final_decision = None

    with results_container:
        for event in events_generator:
            node = event["node"]
            result = event.get("result", {})

            if node == "__end__":
                final_decision = result.get("final_decision")
                break

            if node in agent_names:
                label = agent_names[node]
                completed_nodes.append(node)
                results[node] = result

                progress = min(len(completed_nodes) / 7, 1.0)
                progress_bar.progress(progress, text=f"{label} 完成")

                if result and isinstance(result, dict):
                    risk = result.get("risk_level", "unknown")
                    risk_emoji = {"low": "🟢", "medium": "🟡", "high": "🔴"}.get(risk, "⚪")
                    score = result.get("score", "?")
                    findings = result.get("findings", [])

                    st.markdown(f"**{label}** {risk_emoji} **{risk}** | 评分: **{score}**")
                    if findings:
                        st.caption(f"发现: {', '.join(findings)}")

    progress_bar.progress(1.0, text="审核完成")
    return final_decision, results


def render_decision_banner(decision: str):
    """显示决策横幅"""
    if decision == "approved":
        st.success("## ✅ 审核通过")
    elif decision == "rejected":
        st.error("## ⛔ 审核拒绝")
    else:
        st.warning("## ⚠️ 需人工审核")


def render_agent_details(results: dict):
    """显示每个 Agent 的详细分析"""
    st.markdown("---")
    st.markdown("### 📊 Agent 详细分析")

    agent_order = ["data_agent", "credit_agent", "risk_agent",
                   "fraud_agent", "policy_agent", "decision_agent"]
    agent_labels = {
        "data_agent": "📋 申请资料 Agent",
        "credit_agent": "📊 征信分析 Agent",
        "risk_agent": "⚖️ 风险评估 Agent",
        "fraud_agent": "🔍 反欺诈 Agent",
        "policy_agent": "📜 贷款政策 Agent",
        "decision_agent": "✅ 审批决策 Agent",
    }

    for agent in agent_order:
        result = results.get(agent)
        if not result:
            continue

        label = agent_labels.get(agent, agent)
        risk = result.get("risk_level", "unknown")
        risk_emoji = {"low": "🟢", "medium": "🟡", "high": "🔴"}.get(risk, "⚪")
        score = result.get("score", "?")
        summary = result.get("summary", "")
        findings = result.get("findings", [])
        confidence = result.get("confidence", 0)

        with st.expander(f"{risk_emoji} {label} — 评分: {score}/100", expanded=True):
            col1, col2 = st.columns([1, 3])
            with col1:
                st.markdown(f"**风险等级:** {risk}")
                st.markdown(f"**置信度:** {confidence:.0%}")
            with col2:
                st.markdown(f"**分析:** {summary}")
                if findings:
                    st.markdown("**关键发现:**")
                    for f in findings:
                        st.markdown(f"- `{f}`")
