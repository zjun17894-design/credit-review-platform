import { useState, useEffect, useRef, useCallback } from "react";
import { getStats, getAgentStats, getHistory } from "../api.js";

export default function MonitorPage() {
  const [stats, setStats] = useState(null);
  const [agents, setAgents] = useState([]);
  const [recent, setRecent] = useState([]);
  const tooltipRef = useRef(null);

  useEffect(() => {
    getStats().then(setStats).catch(() => {});
    getAgentStats().then(setAgents).catch(() => {});
    getHistory().then(d => setRecent((d.reviews || []).slice(0, 5))).catch(() => {});
  }, []);

  useEffect(() => {
    const tip = tooltipRef.current;
    if (!tip) return;
    const icons = document.querySelectorAll(".material-symbols-outlined");
    const onMove = (e) => {
      const t = e.currentTarget.textContent?.trim();
      if (t && tip) { tip.textContent = `操作: ${t}`; tip.style.left = (e.clientX + 12) + "px"; tip.style.top = (e.clientY + 12) + "px"; tip.classList.remove("hidden"); }
    };
    const onLeave = () => tip.classList.add("hidden");
    icons.forEach(i => { i.addEventListener("mousemove", onMove); i.addEventListener("mouseleave", onLeave); });
    return () => { icons.forEach(i => { i.removeEventListener("mousemove", onMove); i.removeEventListener("mouseleave", onLeave); }); };
  }, []);

  const handleRefresh = useCallback(() => {
    getStats().then(setStats);
    getAgentStats().then(setAgents);
  }, []);

  const statsData = [
    { icon: "fact_check", label: "总审核量", value: (stats?.total_reviews || 0).toLocaleString(), unit: "单", trend: "up", trendText: stats?.total_reviews > 0 ? "+" + stats.total_reviews : "0", color: "emerald" },
    { icon: "data_usage", label: "平均 Token", value: (stats?.avg_tokens || 0).toLocaleString(), unit: "TK", trend: "down", trendText: (stats?.avg_tokens || "0").toString(), color: "rose" },
    { icon: "timer", label: "平均延迟", value: (stats?.avg_duration_ms || 0).toFixed(0), unit: "ms", trend: "up", trendText: (stats?.avg_duration_ms?.toFixed(0) || "0") + "ms", color: "emerald" },
    { icon: "payments", label: "总预估成本", value: "¥" + (stats?.total_cost || 0).toFixed(2), unit: "", trend: "flat", trendText: "实时", color: "neutral" },
  ];

  const getTrendIcon = (t) => t === "up" ? "trending_up" : t === "down" ? "trending_down" : "trending_flat";

  const decisionConfig = { approved: { label: "通过", color: "emerald" }, rejected: { label: "拒绝", color: "rose" }, manual_review: { label: "人工审核", color: "outline" } };

  return (
    <div className="font-body-md text-on-surface tracking-wide">
      {/* 工具提示 */}
      <div ref={tooltipRef} className="fixed hidden pointer-events-none bg-black/80 backdrop-blur-md text-white px-3 py-1.5 rounded-lg text-xs z-50 shadow-apple-sm border border-white/10"></div>

      <div className="flex justify-between items-center mb-6">
        <div>
          <h1 className="text-2xl md:text-3xl font-bold text-on-surface tracking-tight">系统实时监控</h1>
          <p className="text-sm text-on-surface-variant mt-1">监控信贷审核系统的运行效能、成本分布及决策质量。</p>
        </div>
        <button onClick={handleRefresh} className="flex items-center gap-2 px-5 py-2.5 bg-primary text-white rounded-2xl text-sm font-semibold shadow-sm hover:bg-blue-600 transition-all active:scale-[0.98]">
          <span className="material-symbols-outlined font-light text-lg">refresh</span>刷新数据
        </button>
      </div>

      {/* 统计卡片 */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        {statsData.map((s, i) => (
          <div key={i} className="glass-panel p-5 rounded-3xl shadow-apple hover:shadow-apple-hover transition-all">
            <div className="flex justify-between items-start mb-3">
              <div className="w-10 h-10 rounded-full bg-primary/10 flex items-center justify-center text-primary">
                <span className="material-symbols-outlined font-light">{s.icon}</span>
              </div>
              <span className={`text-xs flex items-center gap-1 px-3 py-1 rounded-full border ${s.color === "emerald" ? "text-emerald-700 bg-emerald-50 border-emerald-100" : s.color === "rose" ? "text-rose-700 bg-rose-50 border-rose-100" : "text-on-surface-variant bg-black/5 border-outline-variant/30"}`}>
                <span className="material-symbols-outlined font-light text-sm">{getTrendIcon(s.trend)}</span>{s.trendText}
              </span>
            </div>
            <p className="text-xs text-on-surface-variant mb-1">{s.label}</p>
            <p className="text-3xl font-bold text-on-surface tracking-tight">{s.value}{s.unit && <span className="text-sm text-on-surface-variant font-normal"> {s.unit}</span>}</p>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 mb-6">
        {/* Agent 效能表 */}
        <div className="lg:col-span-8 glass-panel rounded-3xl shadow-apple overflow-hidden">
          <div className="p-5 border-b border-outline-variant/30"><h2 className="text-base font-semibold tracking-tight">代理人效能分析</h2></div>
          <div className="overflow-x-auto">
            <table className="w-full text-left">
              <thead className="bg-black/5 border-b border-outline-variant/30">
                <tr><th className="px-5 py-3 text-xs text-on-surface-variant uppercase tracking-wider font-semibold">Agent</th><th className="px-5 py-3 text-xs text-on-surface-variant uppercase tracking-wider font-semibold">调用</th><th className="px-5 py-3 text-xs text-on-surface-variant uppercase tracking-wider font-semibold">延迟</th><th className="px-5 py-3 text-xs text-on-surface-variant uppercase tracking-wider font-semibold">Token</th><th className="px-5 py-3 text-xs text-on-surface-variant uppercase tracking-wider font-semibold text-right">状态</th></tr>
              </thead>
              <tbody className="divide-y divide-outline-variant/30">
                {agents.map((a, i) => (
                  <tr key={i} className="hover:bg-white/50 transition-colors">
                    <td className="px-5 py-3 text-sm font-mono">{a.agent}</td>
                    <td className="px-5 py-3">{a.total_calls}</td>
                    <td className="px-5 py-3">{a.avg_duration_ms?.toFixed(0)}ms</td>
                    <td className="px-5 py-3">{a.avg_tokens?.toFixed(0)}</td>
                    <td className="px-5 py-3 text-right">
                      <span className={`inline-flex items-center px-3 py-1 rounded-full text-xs font-medium border ${(a.avg_duration_ms || 0) > 5000 ? "bg-rose-50 text-rose-700 border-rose-100" : "bg-emerald-50 text-emerald-700 border-emerald-100"}`}>
                        {(a.avg_duration_ms || 0) > 5000 ? "高延迟" : "正常"}
                      </span>
                    </td>
                  </tr>
                ))}
                {agents.length === 0 && <tr><td colSpan={5} className="px-5 py-8 text-center text-on-surface-variant text-sm">暂无数据</td></tr>}
              </tbody>
            </table>
          </div>
        </div>

        {/* 决策分布 */}
        <div className="lg:col-span-4 glass-panel rounded-3xl shadow-apple p-5 flex flex-col">
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-base font-semibold tracking-tight">决策分布</h2>
            <span className="material-symbols-outlined font-light text-on-surface-variant cursor-pointer">more_vert</span>
          </div>
          {stats?.decision_distribution ? (
            <div className="flex-1 flex flex-col items-center justify-center">
              <div className="relative w-48 h-48 rounded-full border-[24px] border-emerald-500" style={{ borderRightColor: "#ff3b30", borderBottomColor: "#86868b" }}>
                <div className="absolute inset-0 flex flex-col items-center justify-center">
                  <span className="text-3xl font-bold">{stats.total_reviews || 0}</span>
                  <span className="text-xs text-on-surface-variant">总决策量</span>
                </div>
              </div>
              <div className="mt-4 w-full space-y-3">
                {Object.entries(stats.decision_distribution).map(([k, v]) => (
                  <div key={k} className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <div className={`w-3 h-3 rounded-full ${k === "approved" ? "bg-emerald-500" : k === "rejected" ? "bg-rose-500" : "bg-outline"}`} />
                      <span className="text-xs text-on-surface-variant">{decisionConfig[k]?.label || k} ({stats.total_reviews ? (v / stats.total_reviews * 100).toFixed(0) : 0}%)</span>
                    </div>
                    <span className="text-sm font-mono font-medium">{v}</span>
                  </div>
                ))}
              </div>
            </div>
          ) : <div className="flex-1 flex items-center justify-center text-sm text-on-surface-variant">暂无数据</div>}
        </div>
      </div>

      {/* 延迟趋势 */}
      <div className="glass-panel rounded-3xl shadow-apple p-5 mb-6">
        <div className="flex justify-between items-center mb-4">
          <h2 className="text-base font-semibold tracking-tight">延迟趋势 (过去 24 小时)</h2>
          <div className="flex gap-2">
            <span className="px-3 py-1 bg-primary/10 text-primary text-xs font-semibold rounded-full border border-primary/20">实时</span>
            <span className="px-3 py-1 bg-black/5 text-on-surface-variant text-xs font-semibold rounded-full cursor-pointer hover:bg-black/10 transition-colors">历史</span>
          </div>
        </div>
        <div className="h-56 w-full relative">
          <svg className="absolute inset-0 w-full h-full" preserveAspectRatio="none" viewBox="0 0 1000 200">
            <path d="M0,150 Q100,140 200,160 T400,120 T600,150 T800,100 T1000,130" fill="none" stroke="#007AFF" strokeWidth="3" />
            <circle cx="200" cy="160" fill="#007AFF" r="4" /><circle cx="400" cy="120" fill="#007AFF" r="4" /><circle cx="600" cy="150" fill="#007AFF" r="4" /><circle cx="800" cy="100" fill="#007AFF" r="4" />
          </svg>
          <div className="absolute bottom-0 left-0 w-full flex justify-between px-4 pt-3 border-t border-outline-variant/30 text-[10px] text-on-surface-variant font-mono">
            <span>00:00</span><span>04:00</span><span>08:00</span><span>12:00</span><span>16:00</span><span>20:00</span><span>23:59</span>
          </div>
        </div>
      </div>

      {/* 最近审计动态 */}
      <div className="glass-panel rounded-3xl shadow-apple overflow-hidden mb-6">
        <div className="p-5 border-b border-outline-variant/30 flex justify-between items-center">
          <h2 className="text-base font-semibold tracking-tight">最近审计动态</h2>
          <a className="text-primary text-xs font-semibold flex items-center hover:opacity-80 transition-opacity cursor-pointer">查看全部 <span className="material-symbols-outlined font-light text-sm">chevron_right</span></a>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left">
            <thead className="bg-black/5 border-b border-outline-variant/30">
              <tr><th className="px-5 py-3 text-xs text-on-surface-variant uppercase tracking-wider font-semibold">申请人</th><th className="px-5 py-3 text-xs text-on-surface-variant uppercase tracking-wider font-semibold">决策</th><th className="px-5 py-3 text-xs text-on-surface-variant uppercase tracking-wider font-semibold">Token</th><th className="px-5 py-3 text-xs text-on-surface-variant uppercase tracking-wider font-semibold text-right">延迟</th></tr>
            </thead>
            <tbody className="divide-y divide-outline-variant/30">
              {recent.map((r, i) => {
                const d = r.decision === "approved" ? "批准通过" : r.decision === "rejected" ? "自动拒绝" : "转人工初审";
                const dColor = r.decision === "approved" ? "emerald" : r.decision === "rejected" ? "rose" : "amber";
                const icon = r.decision === "approved" ? "check_circle" : r.decision === "rejected" ? "cancel" : "pending";
                return (
                  <tr key={i} className="hover:bg-white/50 transition-colors">
                    <td className="px-5 py-3"><div className="flex flex-col"><span className="text-sm font-medium">{r.applicant || "未知"}</span><span className="text-[10px] text-on-surface-variant mt-0.5">{r.timestamp ? r.timestamp.slice(5, 16) : "-"}</span></div></td>
                    <td className="px-5 py-3"><span className={`inline-flex items-center gap-1 font-semibold px-3 py-1 rounded-full border text-xs ${dColor === "emerald" ? "text-emerald-700 bg-emerald-50 border-emerald-100" : dColor === "rose" ? "text-rose-700 bg-rose-50 border-rose-100" : "text-amber-700 bg-amber-50 border-amber-100"}`}><span className="material-symbols-outlined font-light text-sm">{icon}</span>{d}</span></td>
                    <td className="px-5 py-3 text-sm font-mono text-on-surface-variant">{r.total_tokens?.toLocaleString() || "-"} TK</td>
                    <td className="px-5 py-3 text-right text-sm font-mono text-on-surface-variant">{r.total_duration_ms ? (r.total_duration_ms / 1000).toFixed(1) + "s" : "-"}</td>
                  </tr>
                );
              })}
              {recent.length === 0 && <tr><td colSpan={4} className="px-5 py-8 text-center text-on-surface-variant text-sm">暂无数据</td></tr>}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
