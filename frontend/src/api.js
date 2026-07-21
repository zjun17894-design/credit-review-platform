const API = "http://localhost:8000";

export async function submitReviewStream(data, onEvent) {
  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 90000);
    const res = await fetch(`${API}/review/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
      signal: controller.signal,
    });
    clearTimeout(timer);
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buf = "";
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buf += decoder.decode(value, { stream: true });
      const lines = buf.split("\n");
      for (const line of lines) {
        if (!line.startsWith("data: ")) continue;
        try { onEvent(JSON.parse(line.slice(6))); } catch {}
      }
      buf = "";
    }
  } catch (e) {
    console.warn("SSE timeout, falling back to regular endpoint:", e);
    try {
      const res = await fetch(`${API}/review`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data),
      });
      const result = await res.json();
      onEvent({ node: "__reset__" });
      const agents = ["data_agent","credit_agent","risk_agent","fraud_agent","policy_agent"];
      const keys = ["data_result","credit_result","risk_result","fraud_result","policy_result"];
      keys.forEach((k, i) => {
        if (result[k]) onEvent({ node: agents[i], result: result[k] });
      });
      onEvent({ node: "decision_agent", result: { final_decision: result.final_decision } });
      if (result.final_decision) {
        onEvent({ node: "__end__", result: { final_decision: result.final_decision } });
      }
    } catch (e2) {
      console.error("Fallback also failed:", e2);
      onEvent({ node: "__end__", result: { final_decision: "manual_review" } });
    }
  }
}

export async function getStats() {
  const r = await fetch(`${API}/monitor`);
  return r.json();
}

export async function getAgentStats() {
  const r = await fetch(`${API}/monitor/agents`);
  return r.json();
}

export async function getHistory() {
  const r = await fetch(`${API}/reviews`);
  return r.json();
}

export async function getDocs() {
  const r = await fetch(`${API}/documents`);
  return r.json();
}

export async function uploadDoc(file) {
  const f = new FormData();
  f.append("file", file);
  const r = await fetch(`${API}/documents/upload`, { method: "POST", body: f });
  return r.json();
}

export async function deleteDoc(id) {
  const r = await fetch(`${API}/documents/${id}`, { method: "DELETE" });
  return r.json();
}

export async function searchDocs(query) {
  const r = await fetch(`${API}/documents/search`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, k: 3 }),
  });
  return r.json();
}

export async function sendChat(question) {
  const r = await fetch(`${API}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });
  return r.json();
}
