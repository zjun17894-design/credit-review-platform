# 前端实现计划

> **面向 AI 代理的工作者：** 使用 subagent-driven-development 逐任务实现此计划。步骤使用复选框（`- [ ]`）语法跟踪进度。

**目标：** 实现苹果风格的信贷审核前端，包含 5 个页面，通过 API 对接后端。

**架构：** React 19 + Vite，Tailwind CSS（CDN），lucide-react 图标，fetch 调用后端 API，SSE 用 ReadableStream。

**技术栈：** React 19, Vite 8, Tailwind CSS, lucide-react

---

## 文件结构

```
frontend/
├── index.html                  # Tailwind CDN + 入口
├── vite.config.js
├── src/
│   ├── main.jsx                # React 挂载
│   ├── App.jsx                 # 顶栏 + 侧栏 + 页面路由
│   ├── api.js                  # 所有 API 调用封装
│   └── pages/
│       ├── Review.jsx          # 审核申请（表单 + SSE + Agent 卡片）
│       ├── History.jsx         # 审核记录（统计 + 列表）
│       ├── Docs.jsx            # 文档管理（上传/删除/检索）
│       ├── Monitor.jsx         # 监控面板（统计 + Agent 性能）
│       └── Chat.jsx            # 贷款咨询（对话界面）
```

---

### 任务 1：项目脚手架

**文件：**
- 创建：`frontend/index.html`
- 创建：`frontend/vite.config.js`
- 创建：`frontend/package.json`

**步骤：**
```bash
mkdir -p frontend/src/pages
cd frontend
npm init -y
npm install react react-dom lucide-react
npm install -D vite @vitejs/plugin-react
```

**index.html：**
```html
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>AI 信贷审核系统</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
    body { font-family: 'Inter', -apple-system, sans-serif; background: #f5f5f7; }
  </style>
</head>
<body>
  <div id="root"></div>
  <script type="module" src="/src/main.jsx"></script>
</body>
</html>
```

**vite.config.js：**
```js
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
export default defineConfig({ plugins: [react()] })
```

---

### 任务 2：入口 + 布局（App.jsx + main.jsx）

**文件：**
- 创建：`frontend/src/main.jsx`
- 创建：`frontend/src/App.jsx`

**main.jsx：**
```jsx
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App.jsx";
createRoot(document.getElementById("root")).render(
  <StrictMode><App /></StrictMode>
);
```

**App.jsx：**
```jsx
import { useState } from "react";
import { ShieldCheck, Bell, UserCircle, FileText, History, FolderOpen, BarChart3, MessageSquare } from "lucide-react";
import ReviewPage from "./pages/Review.jsx";
import HistoryPage from "./pages/History.jsx";
import DocsPage from "./pages/Docs.jsx";
import MonitorPage from "./pages/Monitor.jsx";
import ChatPage from "./pages/Chat.jsx";

const NAV = [
  { key: "review", label: "申请审核", icon: FileText },
  { key: "history", label: "历史记录", icon: History },
  { key: "docs", label: "文档管理", icon: FolderOpen },
  { key: "monitor", label: "监控", icon: BarChart3 },
  { key: "chat", label: "咨询", icon: MessageSquare },
];

export default function App() {
  const [page, setPage] = useState("review");
  const Page = { review: ReviewPage, history: HistoryPage, docs: DocsPage, monitor: MonitorPage, chat: ChatPage }[page];

  return (
    <div className="min-h-screen bg-[#f5f5f7]">
      {/* 顶栏 */}
      <header className="fixed top-0 left-0 right-0 z-50 h-12 bg-white/80 backdrop-blur-xl border-b border-gray-200/50 flex items-center justify-between px-5">
        <div className="flex items-center gap-2 font-bold text-base">
          <ShieldCheck className="w-5 h-5 text-[#007AFF]" />
          <span>信贷审核</span>
        </div>
        <div className="flex items-center gap-4">
          <Bell className="w-4 h-4 text-gray-400" />
          <UserCircle className="w-5 h-5 text-gray-400" />
        </div>
      </header>

      {/* 侧栏 + 内容 */}
      <div className="flex pt-12">
        <aside className="fixed left-0 top-12 bottom-0 w-48 bg-white/50 border-r border-gray-200/50 p-2">
          {NAV.map((n) => (
            <button key={n.key} onClick={() => setPage(n.key)}
              className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all mb-0.5 ${
                page === n.key ? "bg-[#007AFF] text-white shadow-sm" : "text-gray-500 hover:bg-white/80"
              }`}>
              <n.icon className="w-4 h-4" />
              {n.label}
            </button>
          ))}
        </aside>
        <main className="ml-48 flex-1 p-6 min-h-screen">
          <Page />
        </main>
      </div>
    </div>
  );
}
```

---

### 任务 3：API 封装（api.js）

**文件：**
- 创建：`frontend/src/api.js`

```js
const API = "http://localhost:8001";

export async function submitReviewStream(data, onEvent) {
  const res = await fetch(`${API}/review/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buf = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });
    for (const line of buf.split("\n")) {
      if (!line.startsWith("data: ")) continue;
      try { onEvent(JSON.parse(line.slice(6))); } catch {}
    }
    buf = "";
  }
}

export async function getStats() { const r = await fetch(`${API}/monitor`); return r.json(); }
export async function getAgentStats() { const r = await fetch(`${API}/monitor/agents`); return r.json(); }
export async function getHistory() { const r = await fetch(`${API}/monitor/reviews`); return r.json(); }
export async function getDocs() { const r = await fetch(`${API}/docs`); return r.json(); }
export async function uploadDoc(file) {
  const f = new FormData(); f.append("file", file);
  return (await fetch(`${API}/docs/upload`, { method: "POST", body: f })).json();
}
export async function deleteDoc(id) { return (await fetch(`${API}/docs/${id}`, { method: "DELETE" })).json(); }
export async function searchDocs(query) {
  return (await fetch(`${API}/docs/search`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ query, k: 3 }) })).json();
}
export async function sendChat(question) {
  return (await fetch(`${API}/chat`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question }) })).json();
}
```

---

### 任务 4：审核申请页（Review.jsx）

**交互流程：**
1. 左侧表单（姓名、年龄、收入、贷款金额、用途等字段）
2. 点「提交审核」按钮
3. 右侧出现 7 个 Agent 进度条（并行，SSE 推送）
4. 每个进度条到 100% → 页面显示对应 Agent 卡片
5. 全部完成后显示决策横幅
6. 点击卡片可展开/收起详情

```jsx
import { useState } from "react";
import { submitReviewStream } from "../api.js";

const AGENTS = ["data_agent","credit_agent","risk_agent","fraud_agent","policy_agent","decision_agent"];
const LABELS = ["申请资料","征信分析","风险评估","反欺诈","贷款政策","审批决策"];

export default function ReviewPage() {
  const [form, setForm] = useState({applicant_name:"张三",age:32,annual_income:600000,employment_status:"受雇",work_years:5,loan_amount:1500000,loan_purpose:"购房",credit_score:780,existing_debt:200000,down_payment:500000,id_number:""});
  const [running, setRunning] = useState(false);
  const [progress, setProgress] = useState(AGENTS.map(()=>0));
  const [results, setResults] = useState([]);
  const [decision, setDecision] = useState(null);
  const [expanded, setExpanded] = useState(null);

  const startAudit = async () => {
    setRunning(true); setResults([]); setDecision(null); setProgress(AGENTS.map(()=>0));
    let idx = 0;
    await submitReviewStream(form, (ev) => {
      if (ev.node==="__end__") { setDecision(ev.result?.final_decision); setRunning(false); return; }
      setResults(r=>[...r,ev]);
      const i = AGENTS.indexOf(ev.node);
      if (i>=0) setProgress(p=>{const n=[...p];n[i]=100;return n;});
    });
  };

  const riskColor = r => r==="low"?"text-emerald-600 bg-emerald-50":r==="medium"?"text-amber-600 bg-amber-50":"text-rose-600 bg-rose-50";

  return (
    <div className="flex gap-6 h-full">
      {/* 表单 */}
      <div className="w-[360px] shrink-0 bg-white rounded-2xl p-6 shadow-sm">
        <h2 className="text-base font-bold mb-4">审核申请信息</h2>
        <div className="grid grid-cols-2 gap-3 text-sm">
          {[
            {label:"姓名",k:"applicant_name",col:2},{label:"年龄",k:"age"},{label:"工作年限",k:"work_years"},
            {label:"年收入",k:"annual_income",col:2},{label:"贷款金额",k:"loan_amount",col:2},
            {label:"用途",k:"loan_purpose"},{label:"就业",k:"employment_status"},
            {label:"信用分",k:"credit_score"},{label:"首付",k:"down_payment"},
          ].map(f=>(
            <div key={f.k} className={f.col?"col-span-2":""}>
              <label className="text-[10px] font-semibold text-gray-400 uppercase">{f.label}</label>
              <input className="w-full mt-1 px-3 py-2 bg-gray-50 rounded-lg text-sm border-0 outline-none focus:ring-2 focus:ring-[#007AFF]/20" value={form[f.k]} onChange={e=>setForm(p=>({...p,[f.k]:e.target.value}))} />
            </div>
          ))}
        </div>
        <button onClick={startAudit} disabled={running}
          className="w-full mt-4 py-3 bg-[#007AFF] text-white rounded-xl font-semibold shadow-md hover:bg-blue-600 transition disabled:opacity-50">
          {running?"审核中...":"提交审核"}
        </button>
        <div className="flex gap-2 mt-3">
          <button onClick={()=>{setForm({...form,applicant_name:"张三",age:32,annual_income:600000,loan_amount:1500000});setTimeout(startAudit,200)}}
            className="flex-1 py-2 text-xs font-semibold rounded-lg border border-emerald-200 text-emerald-600 bg-emerald-50/50">优质客户</button>
          <button onClick={()=>{setForm({...form,applicant_name:"李四",age:25,annual_income:120000,loan_amount:800000});setTimeout(startAudit,200)}}
            className="flex-1 py-2 text-xs font-semibold rounded-lg border border-rose-200 text-rose-600 bg-rose-50/50">高风险</button>
          <button onClick={()=>{setForm({...form,applicant_name:"王五",age:45,annual_income:300000,loan_amount:1000000});setTimeout(startAudit,200)}}
            className="flex-1 py-2 text-xs font-semibold rounded-lg border border-amber-200 text-amber-600 bg-amber-50/50">人工审核</button>
        </div>
      </div>

      {/* 结果区 */}
      <div className="flex-1 space-y-3">
        {/* 进度条 */}
        {running && <div className="bg-white/80 backdrop-blur rounded-2xl p-5 border border-white/50 shadow-sm">
          <div className="flex items-center gap-2 mb-4"><span className="w-2 h-2 bg-[#007AFF] rounded-full animate-pulse" /><span className="text-sm font-semibold">AI 审核引擎运行中...</span></div>
          <div className="grid grid-cols-2 gap-x-6 gap-y-3">
            {AGENTS.map((a,i)=>(
              <div key={a}>
                <div className="flex justify-between text-[10px] font-semibold text-gray-400 uppercase mb-1"><span>{LABELS[i]}</span><span className="text-[#007AFF]">{progress[i]}%</span></div>
                <div className="h-1 bg-gray-100 rounded-full overflow-hidden"><div className="h-full bg-[#007AFF] rounded-full transition-all duration-500" style={{width:progress[i]+"%"}}/></div>
              </div>
            ))}
          </div>
        </div>}

        {/* Agent 卡片 */}
        <div className="grid grid-cols-2 gap-3">
          {results.filter(r=>r.node!=="__end__").map((ev,i)=>{
            const result=ev.result||{}; const risk=result.risk_level||"low";
            return <div key={i} onClick={()=>setExpanded(expanded===i?null:i)}
              className="bg-white/70 backdrop-blur rounded-2xl p-4 border border-white/50 shadow-sm cursor-pointer hover:shadow-md transition">
              <div className="flex items-center justify-between mb-2">
                <span className="font-semibold text-sm">{LABELS[AGENTS.indexOf(ev.node)]||ev.node}</span>
                <span className={`text-[10px] px-2 py-0.5 rounded-full font-semibold ${riskColor(risk)}`}>{risk}</span>
              </div>
              <div className="text-xl font-bold">{result.score??"-"}/100</div>
              {expanded===i&&result.findings?.length>0&&<div className="mt-2 pt-2 border-t border-gray-100 flex flex-wrap gap-1">
                {result.findings.map((f,j)=><span key={j} className="text-[10px] px-2 py-0.5 bg-gray-100 rounded-full">{f}</span>)}
              </div>}
            </div>
          })}
        </div>

        {/* 决策横幅 */}
        {decision&&<div className={`p-5 rounded-2xl text-center border ${
          decision==="approved"?"bg-emerald-50 border-emerald-200 text-emerald-700":
          decision==="rejected"?"bg-rose-50 border-rose-200 text-rose-700":
          "bg-amber-50 border-amber-200 text-amber-700"} shadow-sm`}>
          <div className="text-2xl font-bold">{decision==="approved"?"✅ 审核通过":decision==="rejected"?"⛔ 审核拒绝":"⚠️ 需人工审核"}</div>
        </div>}
      </div>
    </div>
  );
}
```

---

### 任务 5：审核记录页（History.jsx）

```jsx
import { useState, useEffect } from "react";
import { getStats, getHistory } from "../api.js";

export default function HistoryPage() {
  const [stats, setStats] = useState(null);
  const [reviews, setReviews] = useState([]);
  useEffect(()=>{getStats().then(setStats);getHistory().then(d=>setReviews(d.reviews||[]));},[]);

  return (<div>
    <h1 className="text-lg font-bold mb-4">历史记录</h1>
    {stats&&<div className="grid grid-cols-4 gap-3 mb-4">
      {[{l:"总审核",v:stats.total_reviews},{l:"总Token",v:stats.total_tokens},{l:"平均耗时",v:(stats.avg_duration_ms||0).toFixed(0)+"ms"},{l:"总花费",v:"¥"+(stats.total_cost||0).toFixed(4)}].map(s=>
        <div key={s.l} className="bg-white rounded-xl p-4 shadow-sm"><div className="text-xl font-bold">{s.v}</div><div className="text-xs text-gray-400 mt-1">{s.l}</div></div>
      )}
    </div>}
    <div className="bg-white rounded-2xl shadow-sm overflow-hidden">
      {reviews.slice(0,20).map((r,i)=><div key={i} className="flex items-center justify-between p-4 border-b border-gray-50 hover:bg-gray-50/50">
        <span>{r.applicant}</span><span className="text-sm text-gray-500">{r.total_tokens}t | {(r.total_duration_ms/1000).toFixed(1)}s</span>
      </div>)}
      {!reviews.length&&<div className="p-8 text-center text-gray-400 text-sm">暂无记录</div>}
    </div>
  </div>);
}
```

---

### 任务 6：文档管理页（Docs.jsx）

```jsx
import { useState, useEffect } from "react";
import { getDocs, uploadDoc, deleteDoc, searchDocs } from "../api.js";

export default function DocsPage() {
  const [docs, setDocs] = useState([]);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState([]);
  const load=()=>getDocs().then(d=>setDocs(d.docs||[]));
  useEffect(load,[]);
  const upload=()=>{const i=document.createElement("input");i.type="file";i.accept=".pdf,.docx,.txt,.md,.png,.jpg";i.onchange=async()=>{i.files[0]&&await uploadDoc(i.files[0])&&load()};i.click();};
  const remove=async id=>{if(!confirm("确定删除？"))return;await deleteDoc(id);load();};
  const search=async()=>{if(!query)return;setResults((await searchDocs(query)).results||[]);};

  return (<div>
    <div className="flex justify-between items-center mb-4"><h1 className="text-lg font-bold">文档管理</h1><button onClick={upload} className="px-4 py-2 bg-[#007AFF] text-white rounded-xl text-sm font-semibold">上传</button></div>
    <div className="bg-white rounded-2xl shadow-sm mb-4 overflow-hidden">
      {docs.map((d,i)=><div key={i} className="flex items-center justify-between p-4 border-b border-gray-50">
        <span className="text-sm font-medium">{d.filename}</span>
        <button onClick={()=>remove(d.id)} className="text-xs text-rose-500">删除</button>
      </div>)}
    </div>
    <div className="bg-white rounded-2xl p-4 shadow-sm">
      <h3 className="text-sm font-semibold mb-2">检索测试</h3>
      <div className="flex gap-2"><input className="flex-1 px-3 py-2 bg-gray-50 rounded-lg text-sm outline-none" value={query} onChange={e=>setQuery(e.target.value)} onKeyDown={e=>e.key==="Enter"&&search()}/><button onClick={search} className="px-4 py-2 bg-[#007AFF] text-white rounded-lg text-sm">检索</button></div>
      {results.map((r,i)=><div key={i} className="mt-2 p-2 bg-gray-50 rounded-lg text-sm"><span className="text-[#007AFF] font-semibold">[{(r.score*100).toFixed(0)}%]</span> {r.text}</div>)}
    </div>
  </div>);
}
```

---

### 任务 7：监控面板页（Monitor.jsx）

```jsx
import { useState, useEffect } from "react";
import { getStats, getAgentStats } from "../api.js";

export default function MonitorPage() {
  const [stats, setStats] = useState(null);
  const [agents, setAgents] = useState([]);
  useEffect(()=>{getStats().then(setStats);getAgentStats().then(setAgents);},[]);

  return (<div>
    <h1 className="text-lg font-bold mb-4">监控面板</h1>
    {stats&&<div className="grid grid-cols-4 gap-3 mb-4">
      {[{l:"总审核",v:stats.total_reviews},{l:"总Token",v:stats.total_tokens?.toLocaleString()},{l:"平均耗时",v:(stats.avg_duration_ms||0).toFixed(0)+"ms"},{l:"总花费",v:"¥"+(stats.total_cost||0).toFixed(4)}].map(s=>
        <div key={s.l} className="bg-white rounded-xl p-4 shadow-sm"><div className="text-xl font-bold">{s.v}</div><div className="text-xs text-gray-400 mt-1">{s.l}</div></div>
      )}
    </div>}
    <div className="bg-white rounded-2xl shadow-sm overflow-hidden">
      <table className="w-full text-sm"><thead><tr className="bg-gray-50 text-left text-gray-400"><th className="p-3 font-semibold">Agent</th><th className="p-3 font-semibold">调用</th><th className="p-3 font-semibold">耗时</th><th className="p-3 font-semibold">Token</th></tr></thead>
      <tbody>{agents.map((a,i)=><tr key={i} className="border-t border-gray-50"><td className="p-3 font-medium">{a.agent}</td><td className="p-3">{a.total_calls}</td><td className="p-3">{a.avg_duration_ms?.toFixed(0)}ms</td><td className="p-3">{a.avg_tokens?.toFixed(0)}</td></tr>)}</tbody></table>
    </div>
  </div>);
}
```

---

### 任务 8：贷款咨询页（Chat.jsx）

```jsx
import { useState, useRef, useEffect } from "react";
import { sendChat } from "../api.js";

export default function ChatPage() {
  const [msgs, setMsgs] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const bottom = useRef(null);
  useEffect(()=>{bottom.current?.scrollIntoView({behavior:"smooth"});},[msgs]);
  const send=async q=>{
    const t=q||input;if(!t.trim()||loading)return;
    setInput("");setMsgs(m=>[...m,{role:"user",content:t}]);setLoading(true);
    try{const d=await sendChat(t);setMsgs(m=>[...m,{role:"assistant",content:d.answer||"暂无回复"}]);}catch{}
    setLoading(false);
  };

  return (<div className="max-w-2xl mx-auto">
    <h1 className="text-lg font-bold mb-4">贷款政策咨询</h1>
    <div className="bg-white rounded-2xl shadow-sm flex flex-col h-[60vh]">
      <div className="flex-1 overflow-y-auto p-4 space-y-3">
        {msgs.map((m,i)=><div key={i} className={`flex ${m.role==="user"?"justify-end":"justify-start"}`}>
          <div className={`max-w-[70%] px-4 py-2.5 rounded-2xl text-sm ${m.role==="user"?"bg-[#007AFF] text-white":"bg-gray-100"}`}>{m.content}</div>
        </div>)}
        {loading&&<div className="flex justify-start"><div className="bg-gray-100 rounded-2xl px-4 py-2.5 text-sm text-gray-400">思考中...</div></div>}
        <div ref={bottom}/>
      </div>
      <div className="p-3 border-t border-gray-100 flex gap-2">
        <input className="flex-1 px-4 py-2.5 bg-gray-50 rounded-xl text-sm outline-none" placeholder="输入问题..." value={input} onChange={e=>setInput(e.target.value)} onKeyDown={e=>e.key==="Enter"&&send()}/>
        <button onClick={()=>send()} className="px-5 py-2.5 bg-[#007AFF] text-white rounded-xl text-sm font-semibold">发送</button>
      </div>
    </div>
  </div>);
}
```

---

### 任务 9：后端 CORS 配置

**修改：** `src/api.py`

添加 CORS 中间件：

```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```
