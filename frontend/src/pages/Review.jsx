import { useState } from "react";
import { ChevronDown } from "lucide-react";

const AGENTS = ["data_agent","credit_agent","risk_agent","fraud_agent","policy_agent","decision_agent"];
const LABELS = ["申请资料","征信分析","风险评估","反欺诈","贷款政策","审批决策"];
const RISK_CN = { low: "低风险", medium: "中风险", high: "高风险" };

const PRESETS = {
  approved: { applicant_name:"张三", age:32, annual_income:600000, employment_status:"受雇", work_years:5, loan_amount:1500000, loan_purpose:"购房", credit_score:780, existing_debt:200000, down_payment:500000, id_number:"110101199003071234" },
  rejected: { applicant_name:"李四", age:25, annual_income:120000, employment_status:"受雇", work_years:1, loan_amount:800000, loan_purpose:"消费", credit_score:520, existing_debt:300000, down_payment:0, id_number:"320101199001010011" },
  manual: { applicant_name:"王五", age:45, annual_income:300000, employment_status:"自雇", work_years:3, loan_amount:1000000, loan_purpose:"购车", credit_score:650, existing_debt:500000, down_payment:200000, id_number:"" },
};

export default function ReviewPage() {
  const [form, setForm] = useState({ ...PRESETS.approved });
  const [running, setRunning] = useState(false);
  const [progress, setProgress] = useState(AGENTS.map(()=>0));
  const [results, setResults] = useState([]);
  const [decision, setDecision] = useState(null);
  const [expanded, setExpanded] = useState(null);

  const update = (k, v) => setForm(f => ({ ...f, [k]: v }));

  const startAudit = async () => {
    // 检查身份证是否已使用
    if (form.id_number && form.id_number.length >= 15) {
      try {
        const r = await fetch("http://localhost:8000/check-id/" + form.id_number);
        const d = await r.json();
        if (d.exists) {
          alert("该身份证号（" + form.id_number + "）已提交过审核，每个身份证只能提交一次");
          setRunning(false);
          return;
        }
      } catch(e) {}
    }
    setRunning(true);
    setResults([]);
    setDecision(null);
    setProgress(AGENTS.map(()=>0));

    try {
      const res = await fetch('http://localhost:8000/review', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(form),
      });
      if (!res.ok) {
        const err = await res.json();
        const msg = err.detail ? (typeof err.detail === 'string' ? err.detail : JSON.stringify(err.detail)) : '请求失败';
        alert('数据校验失败: ' + msg);
        setRunning(false);
        return;
      }
      const result = await res.json();
      
      AGENTS.forEach((name) => {
        const key = name.replace('_agent', '_result');
        if (result[key]) {
          setResults(r => [...r, { node: name, result: result[key] }]);
        }
        const idx = AGENTS.indexOf(name);
        if (idx >= 0) {
          setProgress(p => { const n = [...p]; n[idx] = 100; return n; });
        }
      });
      
      setDecision(result.final_decision || 'manual_review');
      setRunning(false);
    } catch(e) {
      console.error('Review failed:', e);
      setRunning(false);
    }
  };

  const fillPreset = (key) => {
    setForm({ ...PRESETS[key] });
    setTimeout(startAudit, 300);
  };

  const riskStyle = (r) =>
    r === "low" ? "text-emerald-600 bg-emerald-50 border-emerald-100" :
    r === "medium" ? "text-amber-600 bg-amber-50 border-amber-100" :
    r === "high" ? "text-rose-600 bg-rose-50 border-rose-100" : "";

  return (
    <div className="flex gap-5" style={{ height: "100%" }}>
      {/* 左侧表单 */}
      <div className="w-[340px] shrink-0 bg-white rounded-2xl p-5 shadow-sm border border-gray-100/50 flex flex-col" style={{ height: "fit-content" }}>
        <h2 className="text-base font-bold text-[#1d1d1f] mb-4">审核申请信息</h2>
        <div className="grid grid-cols-2 gap-3 text-sm flex-1">
          {[
            { label: "客户姓名", k: "applicant_name", col: 2 },
            { label: "年龄", k: "age" },
            { label: "工作年限", k: "work_years" },
            { label: "年收入（元）", k: "annual_income", col: 2 },
            { label: "贷款金额（元）", k: "loan_amount", col: 2 },
            { label: "贷款用途", k: "loan_purpose", options: ["购房","购车","消费","教育"] },
            { label: "就业状态", k: "employment_status", options: ["受雇","自雇","退休","无业"] },
            { label: "信用分数", k: "credit_score" },
            { label: "首付金额", k: "down_payment" },
            { label: "现有负债（元）", k: "existing_debt", col: 2 },
            { label: "身份证号", k: "id_number", col: 2 },
          ].map((f) => (
            <div key={f.k} className={f.col ? "col-span-2" : ""}>
              <label className="text-[10px] font-semibold text-gray-400 uppercase tracking-wider">{f.label}</label>
              {f.options ? (
                <select className="w-full mt-1 px-3 py-2.5 bg-[#f5f5f7] rounded-xl text-sm font-medium text-[#1d1d1f] border-0 outline-none focus:ring-2 focus:ring-[#007AFF]/20 transition-all" value={form[f.k] ?? ""} onChange={e => update(f.k, e.target.value)}>
                  {f.options.map(o => <option key={o} value={o}>{o}</option>)}
                </select>
              ) : (
                <input
                  type={["age","work_years","credit_score","annual_income","loan_amount","existing_debt","down_payment"].includes(f.k) ? "number" : "text"}
                  min={["age","work_years","credit_score","annual_income","loan_amount","existing_debt","down_payment"].includes(f.k) ? (f.k === "age" ? 18 : f.k === "credit_score" ? 300 : 0) : undefined}
                  max={["age","work_years","credit_score","annual_income","loan_amount","existing_debt","down_payment"].includes(f.k) ? (f.k === "age" ? 70 : f.k === "credit_score" ? 850 : f.k === "work_years" ? 50 : 999999999) : undefined}
                  className="w-full mt-1 px-3 py-2 bg-[#f5f5f7] rounded-xl text-sm font-medium text-[#1d1d1f] border-0 outline-none focus:ring-2 focus:ring-[#007AFF]/20 transition-all"
                  value={form[f.k] ?? ""}
                  onChange={(e) => { const numFields = ["age","work_years","credit_score","annual_income","loan_amount","existing_debt","down_payment"]; update(f.k, numFields.includes(f.k) ? Number(e.target.value.replace(/,/g,"")) : e.target.value); }}
                />
              )}
            </div>
          ))}
        </div>

        <button
          onClick={startAudit}
          disabled={running}
          className="w-full mt-4 py-3 bg-[#007AFF] text-white rounded-2xl font-semibold text-base shadow-lg shadow-[#007AFF]/20 hover:bg-blue-600 active:scale-[0.98] transition-all disabled:opacity-50"
        >
          {running ? "审核中..." : "🚀 提交审核"}
        </button>

        <div className="grid grid-cols-3 gap-2 mt-3">
          <button onClick={() => fillPreset("approved")}
            className="py-2.5 text-xs font-semibold rounded-xl border border-emerald-200 bg-emerald-50/50 text-emerald-600 hover:bg-emerald-100/80 transition">优质客户</button>
          <button onClick={() => fillPreset("rejected")}
            className="py-2.5 text-xs font-semibold rounded-xl border border-rose-200 bg-rose-50/50 text-rose-600 hover:bg-rose-100/80 transition">高风险</button>
          <button onClick={() => fillPreset("manual")}
            className="py-2.5 text-xs font-semibold rounded-xl border border-amber-200 bg-amber-50/50 text-amber-600 hover:bg-amber-100/80 transition">人工复核</button>
        </div>
      </div>

      {/* 右侧结果区 */}
      <div className="flex-1 space-y-3">
        {/* 进度条 — 完成也不消失 */}
        {(running || progress.some(p => p > 0)) && (
          <div className="bg-white/80 backdrop-blur-xl rounded-2xl p-5 border border-white/50 shadow-sm">
            <div className="flex items-center gap-2 mb-4">
              <span className={`w-2 h-2 rounded-full ${running ? "bg-[#007AFF] animate-pulse" : "bg-emerald-500"}`}></span>
              <span className="text-sm font-semibold text-[#1d1d1f]">{running ? "AI 审核引擎运行中..." : "审核完成"}</span>
            </div>
            <div className="grid grid-cols-2 gap-x-6 gap-y-3">
              {AGENTS.map((a, i) => (
                <div key={a}>
                  <div className="flex justify-between text-[10px] font-semibold text-gray-400 uppercase tracking-wider mb-1">
                    <span>{LABELS[i]}</span>
                    <span className="text-[#007AFF]">{progress[i]}%</span>
                  </div>
                  <div className="h-1.5 bg-gray-100 rounded-full overflow-hidden">
                    <div
                      className="h-full bg-[#007AFF] rounded-full transition-all duration-500 ease-out"
                      style={{ width: progress[i] + "%" }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Agent 卡片网格 */}
        <div className="grid grid-cols-2 gap-3">
          {results.filter(r => r.node !== "__end__" && AGENTS.includes(r.node)).map((ev, i) => {
            const result = ev.result || {};
            const risk = result.risk_level || "";
            const score = result.score ?? "-";
            const findings = result.findings || [];
            const label = LABELS[AGENTS.indexOf(ev.node)] || ev.node;
            const isDecision = ev.node === "decision_agent";

            return (
              <div
                key={i}
                onClick={() => setExpanded(expanded === i ? null : i)}
                className="bg-white/70 backdrop-blur-md rounded-2xl p-4 border border-white/50 shadow-sm cursor-pointer hover:shadow-md transition-all"
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-sm text-[#1d1d1f]">{label}</span>
                    {risk && (
                      <span className={`text-[10px] px-2 py-0.5 rounded-full font-semibold border ${riskStyle(risk)}`}>
                        {RISK_CN[risk] || risk}
                      </span>
                    )}
                  </div>
                  <div className="flex items-center gap-2">
                    {isDecision ? (
                      <span className="text-base font-bold">{result.final_decision === "approved" ? "✅ 通过" : result.final_decision === "rejected" ? "⛔ 拒绝" : "⚠️ 人工审核"}</span>
                    ) : (
                      <span className="text-lg font-bold text-[#1d1d1f]">{score}<span className="text-xs text-gray-400 font-medium ml-0.5">/100</span></span>
                    )}
                    <ChevronDown className={`w-4 h-4 text-gray-300 transition-transform duration-200 ${expanded === i ? "rotate-180" : ""}`} />
                  </div>
                </div>
                {expanded === i && (
                  <div className="mt-3 pt-3 border-t border-gray-100 space-y-2">
                    {result.summary && (
                      <div>
                        <p className="text-[10px] font-semibold text-gray-400 uppercase mb-1">LLM 分析</p>
                        <p className="text-xs text-gray-600 leading-relaxed">{result.summary}</p>
                      </div>
                    )}
                    {findings.length > 0 && (
                      <div>
                        <p className="text-[10px] font-semibold text-gray-400 uppercase mb-1">关键发现</p>
                        <div className="flex flex-wrap gap-1.5">
                          {findings.map((f, j) => (
                            <span key={j} className="text-[10px] px-2 py-0.5 bg-gray-100 rounded-full text-gray-600">{f}</span>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>

        {/* 决策横幅 */}
        {decision && (
          <div className={`p-5 rounded-2xl text-center border shadow-sm ${
            decision === "approved" ? "bg-emerald-50 border-emerald-200/50 text-emerald-800" :
            decision === "rejected" ? "bg-rose-50 border-rose-200/50 text-rose-800" :
            "bg-amber-50 border-amber-200/50 text-amber-800"
          }`}>
            <div className="text-2xl font-black">
              {decision === "approved" ? "✅ 审核通过" : decision === "rejected" ? "⛔ 审核拒绝" : "⚠️ 需人工审核"}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
