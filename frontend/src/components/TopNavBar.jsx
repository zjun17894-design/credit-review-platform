export default function TopNavBar({ activeTab, onTabChange }) {
  const links = [
    { key: "review", label: "申请审核" },
    { key: "history", label: "历史记录" },
    { key: "docs", label: "文档管理" },
    { key: "monitor", label: "监控" },
    { key: "chat", label: "咨询" },
  ];
  return (
    <header className="fixed top-0 left-0 w-full z-50 flex justify-between items-center px-5 md:px-10 h-16 glass-panel border-b border-outline-variant/30 shadow-apple-sm">
      <div className="flex items-center gap-6">
        <span className="text-lg font-bold text-on-surface">信贷审核</span>
        <nav className="hidden md:flex gap-4 items-center">
          {links.map((l) => (
            <button key={l.key} onClick={() => onTabChange?.(l.key)}
              className={`text-sm cursor-pointer transition-colors ${activeTab === l.key ? "text-primary font-semibold border-b-2 border-primary pb-1" : "text-on-surface-variant hover:text-on-surface"}`}>
              {l.label}
            </button>
          ))}
        </nav>
      </div>
      <div className="flex items-center gap-3">
        <button className="p-2 rounded-full hover:bg-black/5 transition-colors text-on-surface">
          <span className="material-symbols-outlined font-light text-xl">notifications</span>
        </button>
        <button className="p-2 rounded-full hover:bg-black/5 transition-colors text-on-surface">
          <span className="material-symbols-outlined font-light text-xl">account_circle</span>
        </button>
      </div>
    </header>
  );
}
