export default function StatsFooter({ totalDocs, totalChunks }) {
  return (
    <div className="flex flex-wrap items-center justify-center md:justify-start gap-6 py-5 border-t border-outline-variant/30 text-on-surface-variant mt-6">
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-full bg-black/5 flex items-center justify-center">
          <span className="material-symbols-outlined text-on-surface-variant font-light">inventory_2</span>
        </div>
        <div>
          <p className="text-xs uppercase font-semibold text-outline mb-0.5">总文档数</p>
          <p className="text-lg font-bold tracking-tight text-on-surface">{(totalDocs || 0).toLocaleString()}</p>
        </div>
      </div>
      <div className="w-px h-10 bg-outline-variant/30 hidden md:block" />
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-full bg-black/5 flex items-center justify-center">
          <span className="material-symbols-outlined text-on-surface-variant font-light">segment</span>
        </div>
        <div>
          <p className="text-xs uppercase font-semibold text-outline mb-0.5">总切片段落</p>
          <p className="text-lg font-bold tracking-tight text-on-surface">{(totalChunks || 0).toLocaleString()}</p>
        </div>
      </div>
      <div className="w-px h-10 bg-outline-variant/30 hidden md:block" />
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-full bg-emerald-50 flex items-center justify-center">
          <span className="material-symbols-outlined text-emerald-600 font-light">check_circle</span>
        </div>
        <div>
          <p className="text-xs uppercase font-semibold text-outline mb-0.5">索引状态</p>
          <p className="text-lg font-bold tracking-tight text-emerald-600">同步完成</p>
        </div>
      </div>
    </div>
  );
}
