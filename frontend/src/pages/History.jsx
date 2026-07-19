import { useState, useEffect } from "react";
import { getStats, getHistory } from "../api.js";

export default function HistoryPage() {
  const [stats, setStats] = useState(null);
  const [reviews, setReviews] = useState([]);
  const [expandedRows, setExpandedRows] = useState([]);
  const [page, setPage] = useState(1);
  const pageSize = 10;
  const totalPages = Math.ceil(reviews.length / pageSize);
  const paged = reviews.slice((page - 1) * pageSize, page * pageSize);

  useEffect(() => {
    getStats().then(setStats).catch(() => {});
    getHistory().then((d) => setReviews(d.reviews || [])).catch(() => {});
  }, []);

  const toggleExpand = (id) => {
    setExpandedRows((prev) =>
      prev.includes(id) ? prev.filter((r) => r !== id) : [...prev, id]
    );
  };

  const statusStyle = (d) => {
    if (d === "approved") return "bg-emerald-50 text-emerald-700 border-emerald-100";
    if (d === "rejected") return "bg-rose-50 text-rose-700 border-rose-100";
    return "bg-amber-50 text-amber-700 border-amber-100";
  };

  return (
    <div>
      <header className="mb-6">
        <h1 className="text-2xl md:text-3xl font-bold text-on-surface tracking-tight">审计记录总览</h1>
        <p className="text-on-surface-variant mt-1 text-sm">实时监控信贷审核流程、决策分布及模型效能指标。</p>
      </header>

      {stats && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
          {[
            { icon: "📊", bg: "bg-primary/10", label: "总申请量", value: (stats.total_reviews || 0).toLocaleString() },
            { icon: "✅", bg: "bg-emerald-100/50", label: "已批准", value: stats.decision_distribution?.approved ?? "0" },
            { icon: "❌", bg: "bg-rose-100/50", label: "已拒绝", value: stats.decision_distribution?.rejected ?? "0" },
            { icon: "⏳", bg: "bg-amber-100/50", label: "人工审核", value: stats.decision_distribution?.manual_review ?? "0" },
          ].map((s) => (
            <div key={s.label} className="glass-panel p-5 rounded-3xl shadow-apple border border-white/50">
              <div className={`text-2xl ${s.bg} w-10 h-10 rounded-2xl flex items-center justify-center mb-3`}>{s.icon}</div>
              <p className="text-on-surface-variant text-xs font-medium">{s.label}</p>
              <p className="text-3xl font-bold text-on-surface tracking-tight mt-1">{s.value}</p>
            </div>
          ))}
        </div>
      )}

      <div className="glass-panel rounded-3xl shadow-apple border border-white/50 overflow-hidden mb-6">
        <div className="p-4 md:p-5 border-b border-outline-variant/30 flex flex-col md:flex-row md:items-center justify-between gap-3 bg-white/30">
          <h2 className="text-lg font-semibold tracking-tight">最新审计流水</h2>
          <div className="flex gap-2">
            <div className="relative">
              <span className="absolute left-3 top-1/2 -translate-y-1/2 text-outline text-sm">🔍</span>
              <input className="pl-9 pr-4 py-2 bg-white/50 border border-outline-variant/30 rounded-2xl text-sm w-full md:w-64 focus:ring-2 focus:ring-primary/20 focus:border-primary outline-none transition-all shadow-sm" placeholder="搜索申请人..." type="text" />
            </div>
            <button className="flex items-center gap-1 px-4 py-2 bg-white/50 border border-outline-variant/30 rounded-2xl hover:bg-black/5 transition-colors shadow-sm text-xs font-medium">
              <span>⚙️</span>
              <span>筛选</span>
            </button>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead className="bg-black/5 text-on-surface-variant text-xs uppercase tracking-wider">
              <tr>
                <th className="px-4 md:px-5 py-3 font-semibold">申请人</th>
                <th className="px-4 md:px-5 py-3 font-semibold">决策状态</th>
                <th className="px-4 md:px-5 py-3 font-semibold text-right">Token 消耗</th>
                
                <th className="px-4 md:px-5 py-3 font-semibold hidden md:table-cell">时间戳</th>
                <th className="px-4 md:px-5 py-3 w-12"></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-outline-variant/20 bg-white/20">
              {reviews.length === 0 ? (
                <tr><td colSpan={5} className="px-5 py-8 text-center text-on-surface-variant text-sm">暂无审核记录</td></tr>
              ) : paged.map((r, i) => {
                const exp = expandedRows.includes(i);
                const emoji = r.decision === "approved" ? "✅" : r.decision === "rejected" ? "❌" : "⏳";
                return [
                  <tr key={i} className="cursor-pointer group hover:bg-white/40 transition-colors" onClick={() => toggleExpand(i)}>
                    <td className="px-4 md:px-5 py-3">
                      <div className="flex items-center gap-2">
                        <div className={`w-8 h-8 rounded-full ${r.decision === "approved" ? "bg-emerald-100 text-emerald-600" : r.decision === "rejected" ? "bg-rose-100 text-rose-600" : "bg-amber-100 text-amber-600"} flex items-center justify-center font-bold text-sm`}>
                          {(r.applicant || "?").charAt(0)}
                        </div>
                        <span className="font-medium text-sm">{r.applicant || "未知"}</span>
                      </div>
                    </td>
                    <td className="px-4 md:px-5 py-3">
                      <span className={`inline-flex items-center gap-1 px-3 py-1 rounded-full font-medium text-xs border ${statusStyle(r.decision)}`}>
                        <span>{emoji}</span>
                        {r.decision === "approved" ? "自动批准" : r.decision === "rejected" ? "模型拒绝" : "人工复核"}
                      </span>
                    </td>
                    <td className="px-4 md:px-5 py-3 text-right font-mono text-sm">{r.total_tokens?.toLocaleString() || "-"}</td>
                    
                    <td className="px-4 md:px-5 py-3 text-on-surface-variant font-mono text-sm hidden md:table-cell">{r.timestamp ? r.timestamp.slice(5, 16) : "-"}</td>
                    <td className="px-4 md:px-5 py-3 text-center">
                      <span className={`text-outline group-hover:text-primary transition-all inline-block text-sm ${exp ? "rotate-180" : ""}`}>▼</span>
                    </td>
                  </tr>,
                  exp ? (
                    <tr key={"e-" + i} className="bg-black/5">
                      <td colSpan={5} className="px-5 py-4">
                        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                          <div className="p-3 bg-white/60 rounded-2xl border border-white/50">
                            <p className="text-[10px] text-on-surface-variant uppercase font-bold mb-1">审核结果</p>
                            <p className="font-medium text-sm">{r.decision === "approved" ? "✅ 自动批准" : r.decision === "rejected" ? "❌ 模型拒绝" : "⏳ 人工复核"}</p>
                          </div>
                          <div className="p-3 bg-white/60 rounded-2xl border border-white/50">
                            <p className="text-[10px] text-on-surface-variant uppercase font-bold mb-1">Token</p>
                            <p className="font-medium text-sm">{r.total_tokens?.toLocaleString() || "-"}</p>
                          </div>
                          <div className="p-3 bg-white/60 rounded-2xl border border-white/50">
                            <p className="text-[10px] text-on-surface-variant uppercase font-bold mb-1">时间</p>
                            <p className="font-medium text-sm">{r.timestamp || "-"}</p>
                          </div>
                        </div>
                      </td>
                    </tr>
                  ) : null
                ];
              })}
            </tbody>
          </table>
        </div>

        {reviews.length > 0 && (
          <div className="px-5 py-3 bg-white/30 flex flex-col sm:flex-row items-center justify-between gap-3 border-t border-outline-variant/30">
            <span className="text-xs text-on-surface-variant font-medium">显示 1-{Math.min(20, reviews.length)} 条，共 {reviews.length} 条</span>
            <div className="flex items-center gap-1">
              <button onClick={() => setPage(Math.max(1, page - 1))} disabled={page === 1} className="w-8 h-8 flex items-center justify-center rounded-xl text-xs hover:bg-black/5 text-outline disabled:opacity-30">◀</button>
              {Array.from({length: Math.min(totalPages, 5)}, (_, i) => {
                const p = i + 1;
                return <button key={p} onClick={() => setPage(p)} className={`w-8 h-8 flex items-center justify-center rounded-xl text-xs font-bold ${p === page ? "bg-primary text-white shadow-sm" : "hover:bg-black/5 text-on-surface"}`}>{p}</button>;
              })}
              <button onClick={() => setPage(Math.min(totalPages, page + 1))} disabled={page === totalPages} className="w-8 h-8 flex items-center justify-center rounded-xl text-xs hover:bg-black/5 text-outline disabled:opacity-30">▶</button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
