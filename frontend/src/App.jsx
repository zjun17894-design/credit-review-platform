import { useState } from "react";
import { ClipboardCheck, History, FolderOpen, BarChart3, MessageSquare, Bell, UserCircle } from "lucide-react";
import ReviewPage from "./pages/Review.jsx";
import HistoryPage from "./pages/History.jsx";
import DocsPage from "./pages/Docs.jsx";
import MonitorPage from "./pages/Monitor.jsx";
import ChatPage from "./pages/Chat.jsx";

const NAV = [
  { key: "review", label: "申请审核", icon: ClipboardCheck },
  { key: "history", label: "历史记录", icon: History },
  { key: "docs", label: "文档管理", icon: FolderOpen },
  { key: "monitor", label: "监控", icon: BarChart3 },
  { key: "chat", label: "咨询", icon: MessageSquare },
];

export default function App() {
  const [page, setPage] = useState("review");
  const Pages = { review: ReviewPage, history: HistoryPage, docs: DocsPage, monitor: MonitorPage, chat: ChatPage };
  const PageComponent = Pages[page] || ReviewPage;

  return (
    <div className="min-h-screen bg-background text-on-surface font-sans tracking-wide">
      {/* Top Navigation Bar */}
      <header className="fixed top-0 left-0 w-full z-50 flex justify-between items-center px-5 md:px-10 h-16 glass-panel border-b border-outline-variant/30 shadow-apple-sm">
        <div className="flex items-center gap-6">
          <span className="text-xl font-bold text-on-surface tracking-tight">信贷审核</span>
          <nav className="hidden md:flex gap-4">
            {NAV.map((n) => (
              <button key={n.key} onClick={() => setPage(n.key)}
                className={`text-sm transition-all cursor-pointer ${page === n.key ? "text-primary font-semibold border-b-2 border-primary pb-1" : "text-on-surface-variant hover:text-on-surface"}`}>
                {n.label}
              </button>
            ))}
          </nav>
        </div>
        <div className="flex items-center gap-3">
          <button className="p-2 rounded-full hover:bg-black/5 transition-colors text-on-surface">
            <Bell className="w-5 h-5" />
          </button>
          <button className="p-2 rounded-full hover:bg-black/5 transition-colors text-on-surface">
            <UserCircle className="w-6 h-6" />
          </button>
        </div>
      </header>

      <div className="flex min-h-screen pt-16">
        {/* Side Navigation */}
        <aside className="hidden lg:flex flex-col py-4 fixed left-0 w-56 h-[calc(100vh-64px)] glass-panel border-r border-outline-variant/30 bg-white/50">
          {NAV.map((n) => {
            const Icon = n.icon;
            return (
              <button key={n.key} onClick={() => setPage(n.key)}
                className={`flex items-center gap-3 mx-2 px-4 py-3 rounded-2xl text-sm font-medium transition-all cursor-pointer ${page === n.key ? "text-primary bg-primary/10 font-semibold" : "text-on-surface-variant hover:bg-black/5 hover:text-on-surface"}`}>
                <Icon className="w-5 h-5" />
                <span>{n.label}</span>
              </button>
            );
          })}
        </aside>

        {/* Main Content */}
        <main className="flex-1 ml-0 lg:ml-56 p-5 md:p-8 max-w-7xl mx-auto w-full overflow-y-auto" style={{ height: "calc(100vh - 64px)" }}>
          <PageComponent />
        </main>
      </div>
    </div>
  );
}
