import { useState, useEffect } from "react";
import { getDocs, uploadDoc, deleteDoc } from "../api.js";
import DocumentTable from "../components/DocumentTable.jsx";
import RetrievalSection from "../components/RetrievalSection.jsx";
import StatsFooter from "../components/StatsFooter.jsx";
import UploadModal from "../components/UploadModal.jsx";
import DeleteModal from "../components/DeleteModal.jsx";

export default function DocsPage() {
  const [docs, setDocs] = useState([]);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState(null);

  useEffect(() => {
    getDocs().then((d) => setDocs(d.docs || [])).catch(() => {});
  }, []);

  const handleUpload = (file) => {
    uploadDoc(file).then(() => {
      getDocs().then((d) => setDocs(d.docs || [])).catch(() => {});
    }).catch(() => {});
  };

  const handleDelete = () => {
    if (!deleteTarget) return;
    deleteDoc(deleteTarget).then(() => {
      setDeleteTarget(null);
      getDocs().then((d) => setDocs(d.docs || [])).catch(() => {});
    }).catch(() => {});
  };

  const totalChunks = docs.reduce((s, d) => s + (d.chunk_count || 0), 0);

  return (
    <>
      <header className="mb-6 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl md:text-3xl font-bold text-on-surface tracking-tight">文档管理</h1>
          <p className="text-sm text-on-surface-variant mt-1">管理审核所需的各种财务与身份证明文档</p>
        </div>
        <div className="flex items-center gap-3">
          <button onClick={() => setUploadOpen(true)} className="bg-primary text-white px-5 py-2.5 rounded-2xl flex items-center gap-2 text-sm font-semibold hover:bg-blue-600 transition-all shadow-sm">
            <span className="material-symbols-outlined text-sm font-light">upload_file</span>
            <span>上传文档</span>
          </button>
        </div>
      </header>

      <DocumentTable docs={docs} onDelete={(id) => setDeleteTarget(id)} />
      <RetrievalSection />
      <StatsFooter totalDocs={docs.length} totalChunks={totalChunks} />

      <UploadModal isOpen={uploadOpen} onClose={() => setUploadOpen(false)} onUpload={handleUpload} />
      <DeleteModal isOpen={!!deleteTarget} onClose={() => setDeleteTarget(null)} onConfirm={handleDelete} />
    </>
  );
}
