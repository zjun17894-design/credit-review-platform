import { useState, useEffect } from "react";
import { getDocs, uploadDoc, deleteDoc, searchDocs } from "../api.js";

export default function DocsPage() {
  const [docs, setDocs] = useState([]);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState([]);

  const load = () => getDocs().then((d) => setDocs(d.docs || [])).catch(() => {});
  useEffect(load, []);

  const upload = () => {
    const inp = document.createElement("input");
    inp.type = "file";
    inp.accept = ".pdf,.docx,.doc,.txt,.md,.png,.jpg,.jpeg";
    inp.onchange = async () => {
      if (!inp.files?.[0]) return;
      await uploadDoc(inp.files[0]);
      load();
    };
    inp.click();
  };

  const remove = async (id) => {
    if (!confirm("确定删除此文档？")) return;
    await deleteDoc(id);
    load();
  };

  const search = async () => {
    if (!query.trim()) return;
    const data = await searchDocs(query);
    setResults(data.results || []);
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <h1 className="text-lg font-bold text-[#1d1d1f]">📄 文档管理</h1>
        <button onClick={upload} className="px-4 py-2 bg-[#007AFF] text-white rounded-xl text-sm font-semibold hover:bg-blue-600 transition shadow-sm">
          上传文档
        </button>
      </div>

      <div className="bg-white rounded-2xl shadow-sm border border-gray-100/50 overflow-hidden mb-5">
        {docs.length === 0 ? (
          <div className="p-8 text-center text-gray-400 text-sm">暂无文档</div>
        ) : (
          docs.map((d, i) => (
            <div key={i} className="flex items-center justify-between p-4 border-b border-gray-50 last:border-0 hover:bg-gray-50/50">
              <div className="flex items-center gap-3">
                <span className="text-sm font-medium text-[#1d1d1f]">{d.filename}</span>
                <span className="text-[10px] px-2 py-0.5 bg-gray-100 rounded-full text-gray-500 font-medium">{d.doc_type}</span>
                <span className="text-xs text-gray-400">{d.chunk_count} 分段</span>
              </div>
              <button onClick={() => remove(d.id)} className="text-xs text-rose-500 hover:text-rose-700 font-semibold">删除</button>
            </div>
          ))
        )}
      </div>

      <div className="bg-white rounded-2xl p-5 shadow-sm border border-gray-100/50">
        <h3 className="text-sm font-semibold text-[#1d1d1f] mb-3">🔍 检索测试</h3>
        <div className="flex gap-2">
          <input
            className="flex-1 px-4 py-2.5 bg-[#f5f5f7] rounded-xl text-sm outline-none focus:ring-2 focus:ring-[#007AFF]/20 transition-all"
            placeholder="输入查询内容..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && search()}
          />
          <button onClick={search} className="px-5 py-2.5 bg-[#007AFF] text-white rounded-xl text-sm font-semibold hover:bg-blue-600 transition">
            检索
          </button>
        </div>
        {results.length > 0 && (
          <div className="mt-4 space-y-2">
            {results.map((r, i) => (
              <div key={i} className="p-3 bg-[#f5f5f7] rounded-xl text-sm">
                <span className="text-[#007AFF] font-bold">[{(r.score * 100).toFixed(0)}%]</span> {r.text}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
