export default function DeleteModal({ isOpen, onClose, onConfirm }) {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-black/20 backdrop-blur-sm" onClick={onClose} />
      <div className="relative glass-panel w-full max-w-sm rounded-3xl shadow-apple overflow-hidden bg-white/80">
        <div className="p-6 text-center">
          <div className="w-16 h-16 bg-red-50 rounded-full flex items-center justify-center text-error mx-auto mb-4 border border-red-100">
            <span className="material-symbols-outlined text-4xl font-light">warning</span>
          </div>
          <h3 className="text-lg font-bold text-on-surface tracking-tight">确定删除吗？</h3>
          <p className="text-sm text-on-surface-variant mt-3 leading-relaxed">此操作将永久删除文档及其所有已生成的切片索引，无法恢复。</p>
        </div>
        <div className="flex border-t border-outline-variant/30 bg-white/50">
          <button className="flex-1 py-4 text-on-surface-variant font-semibold hover:bg-black/5 transition-colors" onClick={onClose}>取消</button>
          <button className="flex-1 py-4 text-error font-semibold hover:bg-red-50/50 transition-colors border-l border-outline-variant/30" onClick={onConfirm}>确认删除</button>
        </div>
      </div>
    </div>
  );
}
