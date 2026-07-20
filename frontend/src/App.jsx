import { useState } from "react";
import TopNavBar from "./components/TopNavBar.jsx";
import SideNavBar from "./components/SideNavBar.jsx";
import ReviewPage from "./pages/Review.jsx";
import HistoryPage from "./pages/History.jsx";
import DocsPage from "./pages/Docs.jsx";
import MonitorPage from "./pages/Monitor.jsx";
import ChatPage from "./pages/Chat.jsx";

export default function App() {
  const [page, setPage] = useState("review");
  const Pages = { review: ReviewPage, history: HistoryPage, docs: DocsPage, monitor: MonitorPage, chat: ChatPage };
  const Page = Pages[page] || ReviewPage;

  return (
    <div className="min-h-screen" style={{ background: "linear-gradient(135deg, #FBFBFD 0%, #F5F5F7 100%)" }}>
      <TopNavBar activeTab={page} onTabChange={setPage} />
      <div className="flex min-h-screen pt-16">
        <SideNavBar activeTab={page} onTabChange={setPage} />
        <main className="ml-0 lg:ml-56 flex-1 p-5 md:p-8 max-w-7xl mx-auto w-full overflow-y-auto" style={{ height: "calc(100vh - 64px)" }}>
          <Page />
        </main>
      </div>
    </div>
  );
}
