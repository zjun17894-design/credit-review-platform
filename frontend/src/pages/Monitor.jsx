import { useState, useEffect } from "react";
import { getStats, getAgentStats } from "../api.js";

export default function MonitorPage() {
  const [stats, setStats] = useState(null);
  const [agents, setAgents] = useState([]);

  const load = () => {
    getStats().then(setStats).catch(() => {});
    getAgentStats().then(setAgents).catch(() => {});
  };
  useEffect(load, []);

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <h1 className="text-lg font-bold text-[#1d1d1f]">📊 监控面板</h1>
        <button onClick={load} className="px-3 py-1.5 bg-gray-100 rounded-xl text-xs font-semibold text-gray-500 hover:bg-gray-200 transition">
          刷新
        </button>
      </div>

      {stats && (
        <div className="grid grid-cols-4 gap-3 mb-5">
          {[
            { label: "总审核", value: stats.total_reviews || 0 },
            { label: "总 Token", value: (stats.total_tokens || 0).toLocaleString() },
            { label: "平均耗时", value: (stats.avg_duration_ms || 0).toFixed(0) + "ms" },
            { label: "总花费", value: "¥" + (stats.total_cost || 0).toFixed(4) },
          ].map((s) => (
            <div key={s.label} className="bg-white rounded-xl p-4 shadow-sm border border-gray-100/50">
              <div className="text-xl font-bold text-[#1d1d1f]">{s.value}</div>
              <div className="text-xs text-gray-400 font-medium mt-1">{s.label}</div>
            </div>
          ))}
        </div>
      )}

      <div className="bg-white rounded-2xl shadow-sm border border-gray-100/50 overflow-hidden mb-5">
        <table className="w-full text-sm">
          <thead>
            <tr className="bg-gray-50 text-left text-gray-400 text-xs uppercase tracking-wider">
              <th className="p-4 font-semibold">Agent</th>
              <th className="p-4 font-semibold">调用</th>
              <th className="p-4 font-semibold">平均耗时</th>
              <th className="p-4 font-semibold">平均 Token</th>
            </tr>
          </thead>
          <tbody>
            {agents.map((a, i) => (
              <tr key={i} className="border-t border-gray-50 hover:bg-gray-50/50">
                <td className="p-4 font-medium text-[#1d1d1f]">{a.agent}</td>
                <td className="p-4 text-gray-500">{a.total_calls}</td>
                <td className="p-4 text-gray-500">{a.avg_duration_ms?.toFixed(0)}ms</td>
                <td className="p-4 text-gray-500">{a.avg_tokens?.toFixed(0)}</td>
              </tr>
            ))}
            {agents.length === 0 && (
              <tr><td colSpan={4} className="p-8 text-center text-gray-400">暂无数据</td></tr>
            )}
          </tbody>
        </table>
      </div>

      {stats?.decision_distribution && (
        <div className="bg-white rounded-2xl p-5 shadow-sm border border-gray-100/50">
          <h3 className="text-sm font-semibold text-[#1d1d1f] mb-3">决策分布</h3>
          <div className="flex gap-6">
            {Object.entries(stats.decision_distribution).map(([k, v]) => (
              <div key={k} className="flex items-center gap-2">
                <span className={`w-3 h-3 rounded-full ${k === "approved" ? "bg-emerald-500" : k === "rejected" ? "bg-rose-500" : "bg-amber-500"}`} />
                <span className="text-sm text-gray-600">{k}: {v}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
