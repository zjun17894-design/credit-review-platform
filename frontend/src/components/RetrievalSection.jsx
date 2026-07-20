import { useState } from "react";
import { searchDocs } from "../api.js";

export default function RetrievalSection() {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState([]);

  const handleSearch = () => {
    if (!query.trim()) return;
    searchDocs(query).then((data) => setResults(data.results || [])).catch(() => {});
  };

  return (
    <section className="mb-6">
      <button className="w-full flex items-center justify-between p-5 glass-panel rounded-3xl shadow-apple hover:shadow-apple-hover transition-all" onClick={() => setOpen(!open)}>
        <div className="flex items-center gap-3">
          <div className="w-12 h-12 bg-primary/10 rounded-full flex items-center justify-center text-primary">
            <span className="material-symbols-outlined font-light text-2xl">search_insights</span>
          </div>
          <div className="text-left">
            <h2 className="text-base font-semibold text-on-surface">检索测试区域</h2>
            <p className="text-xs text-on-surface-variant mt-1">验证文档切片索引的搜索准确度与相关性</p>
          </div>
        </div>
        <span className={`material-symbols-outlined transition-transform duration-300 font-light ${open ? "rotate-180" : ""}`}>expand_more</span>
      </button>

      {open && (
        <div className="glass-panel border-t-0 border border-outline-variant/30 rounded-b-3xl -mt-6 pt-10 px-5 py-6">
          <div className="flex gap-3">
            <div className="flex-1">
              <label className="block text-xs font-medium text-on-surface-variant mb-2">测试查询</label>
              <div className="flex gap-3">
                <input className="flex-1 px-4 py-3 bg-white/50 border border-outline-variant/30 rounded-2xl focus:ring-2 focus:ring-primary/20 focus:border-primary outline-none shadow-apple-sm transition-all text-sm" placeholder="输入审核相关问题..." value={query} onChange={e => setQuery(e.target.value)} onKeyDown={e => e.key === "Enter" && handleSearch()} />
                <button onClick={handleSearch} className="bg-primary text-white px-5 py-3 rounded-2xl font-semibold hover:bg-blue-600 transition-all flex items-center gap-2 shadow-sm">
                  <span className="material-symbols-outlined font-light text-sm">saved_search</span>检索
                </button>
              </div>
            </div>
          </div>

          {results.length > 0 && (
            <div className="mt-5 space-y-3">
              {results.map((r, i) => (
                <div key={i} className="p-4 rounded-2xl border border-outline-variant/30 hover:border-primary/50 transition-colors shadow-apple-sm bg-white/60">
                  <div className="flex items-center justify-between mb-2">
                    <span className="px-3 py-1 rounded-full text-xs font-semibold border bg-emerald-50 text-emerald-700 border-emerald-100">{i === 0 ? "Top Match" : "Match " + (i + 1)}</span>
                    <span className="text-xs text-on-surface-variant">Similarity: <span className="font-semibold text-emerald-600">{(r.score * 100).toFixed(1)}%</span></span>
                  </div>
                  <p className="text-sm text-on-surface italic border-l-4 border-emerald-400 pl-4 py-1">{r.text}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
