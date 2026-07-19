import { useState, useRef, useEffect } from "react";
import { sendChat } from "../api.js";

const QUICK_QUESTIONS = [
  "房贷首付比例最低多少？",
  "消费贷最高额度多少？",
  "LTV是什么意思？",
  "车贷期限最长几年？",
];

export default function ChatPage() {
  const [msgs, setMsgs] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [msgs]);

  const send = async (text) => {
    const q = text || input;
    if (!q.trim() || loading) return;
    setInput("");
    setMsgs((m) => [...m, { role: "user", content: q }]);
    setLoading(true);
    try {
      const data = await sendChat(q);
      setMsgs((m) => [...m, { role: "assistant", content: data.answer || "暂无回复" }]);
    } catch {
      setMsgs((m) => [...m, { role: "assistant", content: "服务暂时不可用，请稍后重试" }]);
    }
    setLoading(false);
  };

  return (
    <div className="max-w-2xl mx-auto">
      <h1 className="text-lg font-bold text-[#1d1d1f] mb-4">💬 贷款政策咨询</h1>

      <div className="bg-white rounded-2xl shadow-sm border border-gray-100/50 flex flex-col" style={{ height: "calc(100vh - 160px)", maxHeight: "calc(100vh - 160px)" }}>
        {/* 消息列表 */}
        <div className="flex-1 overflow-y-auto p-5 space-y-3">
          {msgs.length === 0 && (
            <div className="text-center text-gray-400 mt-16">
              <p className="text-3xl mb-2">🏦</p>
              <p className="text-sm font-medium">问我关于贷款政策的问题</p>
            </div>
          )}
          {msgs.map((m, i) => (
            <div key={i} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
              <div
                className={`max-w-[70%] px-4 py-3 rounded-2xl text-sm leading-relaxed ${
                  m.role === "user"
                    ? "bg-[#007AFF] text-white"
                    : "bg-[#f5f5f7] text-[#1d1d1f]"
                }`}
              >
                {m.content}
              </div>
            </div>
          ))}
          {loading && (
            <div className="flex justify-start">
              <div className="bg-[#f5f5f7] rounded-2xl px-4 py-3 text-sm text-gray-400">
                <span className="animate-pulse">思考中...</span>
              </div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {/* 快捷问题 */}
        <div className="px-5 pb-3 flex gap-2 flex-wrap">
          {QUICK_QUESTIONS.map((q, i) => (
            <button
              key={i}
              onClick={() => send(q)}
              disabled={loading}
              className="text-xs px-3 py-1.5 bg-[#f5f5f7] text-[#007AFF] rounded-full border border-gray-200 hover:bg-gray-100 transition font-medium disabled:opacity-50"
            >
              {q}
            </button>
          ))}
        </div>

        {/* 输入区 */}
        <div className="p-4 border-t border-gray-100 flex gap-2">
          <input
            className="flex-1 px-4 py-2.5 bg-[#f5f5f7] rounded-xl text-sm outline-none focus:ring-2 focus:ring-[#007AFF]/20 transition-all"
            placeholder="输入你的问题..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && send()}
          />
          <button
            onClick={() => send()}
            disabled={loading}
            className="px-5 py-2.5 bg-[#007AFF] text-white rounded-xl text-sm font-semibold hover:bg-blue-600 transition disabled:opacity-50"
          >
            发送
          </button>
        </div>
      </div>
    </div>
  );
}
