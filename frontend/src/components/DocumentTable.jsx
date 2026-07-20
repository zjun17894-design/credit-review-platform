export default function DocumentTable({ docs, onDelete }) {
  return (
    <section className="glass-panel rounded-3xl shadow-apple overflow-hidden mb-6">
      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead className="bg-white/40 text-on-surface-variant text-xs uppercase tracking-wider border-b border-outline-variant/30">
            <tr>
              <th className="px-5 py-4 font-semibold">文件名</th>
              <th className="px-5 py-4 font-semibold">文件类型</th>
              <th className="px-5 py-4 font-semibold">分段数</th>
              <th className="px-5 py-4 font-semibold hidden md:table-cell">上传时间</th>
              <th className="px-5 py-4 text-right font-semibold">操作</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-outline-variant/30">
            {docs.length === 0 ? (
              <tr><td colSpan={5} className="px-5 py-12 text-center text-on-surface-variant text-sm">暂无文档</td></tr>
            ) : docs.map((doc, i) => (
              <tr key={doc.id || i} className="hover:bg-white/40 transition-colors group">
                <td className="px-5 py-4">
                  <div className="flex items-center gap-3">
                    <span className="material-symbols-outlined text-primary font-light text-xl">description</span>
                    <span className="text-sm font-semibold text-on-surface">{doc.filename}</span>
                  </div>
                </td>
                <td className="px-5 py-4">
                  <span className={`px-3 py-1 rounded-full text-xs font-medium border ${(doc.doc_type || "").toLowerCase() === "pdf" ? "bg-red-50 text-red-700 border-red-100" : "bg-blue-50 text-blue-700 border-blue-100"}`}>
                    {(doc.doc_type || "unknown").toUpperCase()}
                  </span>
                </td>
                <td className="px-5 py-4 text-sm text-on-surface-variant font-mono">{doc.chunk_count}</td>
                <td className="px-5 py-4 text-sm text-on-surface-variant hidden md:table-cell">{doc.created_at ? doc.created_at.slice(0, 10) : "-"}</td>
                <td className="px-5 py-4 text-right">
                  <button onClick={() => onDelete(doc.id)} className="material-symbols-outlined p-2 rounded-full hover:bg-black/5 text-on-surface-variant hover:text-error transition-colors font-light text-xl">delete</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
