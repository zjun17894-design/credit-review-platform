const items = [
  { key: "review", icon: "assignment_turned_in", label: "申请审核" },
  { key: "history", icon: "history", label: "历史记录" },
  { key: "docs", icon: "folder_managed", label: "文档管理" },
  { key: "monitor", icon: "monitoring", label: "监控" },
  { key: "chat", icon: "chat", label: "咨询" },
];

export default function SideNavBar({ activeTab, onTabChange }) {
  return (
    <aside className="hidden lg:flex flex-col h-[calc(100vh-64px)] py-4 fixed left-0 w-56 glass-panel border-r border-outline-variant/30 z-40 bg-white/50">
      <div className="px-4 mb-6">
        <div className="flex items-center gap-3 p-3 rounded-2xl bg-white/60 shadow-apple-sm border border-white">
          <div className="w-12 h-12 rounded-full bg-primary flex items-center justify-center text-white font-bold shadow-sm">JD</div>
          <div>
            <div className="text-sm font-semibold text-on-surface">信贷审核平台</div>
            <div className="text-[10px] text-on-surface-variant mt-0.5">高级审计员</div>
          </div>
        </div>
      </div>
      <div className="flex flex-col gap-1 px-2">
        {items.map((item) => (
          <button key={item.key} onClick={() => onTabChange?.(item.key)}
            className={`flex items-center gap-3 px-4 py-3 rounded-2xl text-xs font-medium transition-all cursor-pointer ${activeTab === item.key ? "text-primary font-semibold bg-primary/10" : "text-on-surface-variant hover:bg-black/5 hover:text-on-surface"}`}>
            <span className="material-symbols-outlined font-light text-xl">{item.icon}</span>
            <span>{item.label}</span>
          </button>
        ))}
      </div>
    </aside>
  );
}
