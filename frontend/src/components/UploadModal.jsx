export default function UploadModal({ isOpen, onClose, onUpload }) {
  if (!isOpen) return null;

  const handleFile = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    onUpload(file);
    onClose();
  };

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-black/20 backdrop-blur-sm" onClick={onClose} />
      <div className="relative glass-panel w-full max-w-lg rounded-3xl shadow-apple overflow-hidden">
        <div className="px-6 py-4 border-b border-outline-variant/30 flex justify-between items-center bg-white/40">
          <h3 className="text-base font-semibold text-on-surface">上传新文档</h3>
          <button className="p-2 rounded-full hover:bg-black/5 text-on-surface-variant hover:text-error transition-colors" onClick={onClose}>
            <span className="material-symbols-outlined font-light">close</span>
          </button>
        </div>
        <div className="p-6 bg-white/60">
          <label className="border-2 border-dashed border-outline-variant/50 rounded-3xl p-6 text-center hover:border-primary/50 transition-colors cursor-pointer block bg-white/50">
            <span className="material-symbols-outlined text-5xl text-outline-variant hover:text-primary transition-colors font-light mb-2 block">cloud_upload</span>
            <p className="text-base font-medium text-on-surface mt-4">拖入文件或点击上传</p>
            <p className="text-xs text-on-surface-variant mt-2">支持 PDF, DOCX, TXT, 图片 (最大 50MB)</p>
            <input type="file" className="hidden" accept=".pdf,.docx,.doc,.txt,.md,.png,.jpg,.jpeg" onChange={handleFile} />
          </label>
        </div>
        <div className="px-6 py-4 bg-white/40 border-t border-outline-variant/30 flex justify-end gap-3">
          <button className="px-5 py-2.5 text-on-surface-variant font-semibold hover:bg-black/5 rounded-2xl transition-colors" onClick={onClose}>取消</button>
        </div>
      </div>
    </div>
  );
}
