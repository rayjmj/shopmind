"use client";
import { useEffect, useState } from "react";

type Citation = {
  source: string;
  ref?: string | null;
  title?: string | null;
  snippet?: string | null;
};
type Finding = { type: string; title: string; data: Record<string, unknown> };
type PendingAction = {
  action: string;
  payload: Record<string, unknown>;
  requires_approval: boolean;
};
type ChatResult = {
  answer: string;
  session_id: string;
  agent: string;
  intent: string;
  citations: Citation[];
  findings: Finding[];
  pending_action: PendingAction | null;
  requires_approval: boolean;
  handoff: string[];
};
type Me = {
  sub: string;
  name: string;
  email: string | null;
  role: string;
  customer_id: string | null;
};

export default function Home() {
  const [message, setMessage] = useState("");
  const [result, setResult] = useState<ChatResult | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [user, setUser] = useState<Me | null>(null);
  const [authChecked, setAuthChecked] = useState(false);

  useEffect(() => {
    fetch("/api/auth/me")
      .then(async (res) => (res.ok ? ((await res.json()) as Me) : null))
      .then(setUser)
      .catch(() => setUser(null))
      .finally(() => setAuthChecked(true));
  }, []);

  const handleLogout = async () => {
    await fetch("/api/auth/logout", { method: "POST" });
    setUser(null);
  };

  const handleSubmit = async () => {
    if (!message.trim() || loading) return;
    setLoading(true);
    setError("");
    try {
      // next.config.ts 把 /api/* 代理到后端，避免浏览器跨域
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message, session_id: "web-demo" }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail?.[0]?.msg ?? data.detail ?? "请求失败");
      }
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "请求失败");
    } finally {
      setLoading(false);
    }
  };

  const displayName =
    user && user.sub !== "anonymous" ? user.name : "匿名用户";

  return (
    <main className="p-8 max-w-3xl mx-auto">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h1 className="text-2xl font-bold">ShopMind</h1>
          <p className="text-sm text-gray-500">电商全链路智能 Agent</p>
        </div>
        <div className="text-sm text-right">
          {authChecked &&
            (user && user.sub !== "anonymous" ? (
              <span>
                {displayName}
                {user.role === "analyst" ? "（分析师）" : ""}{" "}
                <button className="underline" onClick={handleLogout}>
                  退出
                </button>
              </span>
            ) : (
              <a className="underline" href="/api/auth/login">
                登录
              </a>
            ))}
        </div>
      </div>

      <div className="flex gap-2 mb-2">
        <input
          className="border p-2 w-full"
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && handleSubmit()}
          placeholder="试试：推荐适合油皮的洗面奶，200元以内"
        />
        <button
          className="bg-black text-white px-4 py-2 rounded disabled:opacity-50 whitespace-nowrap"
          onClick={handleSubmit}
          disabled={loading}
        >
          {loading ? "思考中..." : "发送"}
        </button>
      </div>

      {error && <p className="mt-4 text-red-600">{error}</p>}

      {result && (
        <div className="mt-4 space-y-4">
          <div className="flex flex-wrap gap-2 text-xs">
            <span className="bg-gray-100 px-2 py-1 rounded">
              agent: {result.agent}
            </span>
            <span className="bg-gray-100 px-2 py-1 rounded">
              intent: {result.intent}
            </span>
            {result.handoff.map((agent) => (
              <span key={agent} className="bg-blue-50 px-2 py-1 rounded">
                handoff: {agent}
              </span>
            ))}
          </div>

          <div>
            <h3 className="font-bold mb-2">回答</h3>
            <p className="whitespace-pre-wrap">{result.answer}</p>
          </div>

          {result.findings.length > 0 && (
            <div>
              <h3 className="font-bold mb-2">结构化结果</h3>
              <ul className="list-disc pl-5 text-sm space-y-1">
                {result.findings.map((finding, index) => (
                  <li key={`${finding.type}-${index}`}>
                    <span className="text-gray-500">[{finding.type}]</span>{" "}
                    {finding.title}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {result.citations.length > 0 && (
            <div>
              <h3 className="font-bold mb-2">引用</h3>
              <ul className="list-disc pl-5 text-sm space-y-1">
                {result.citations.map((citation, index) => (
                  <li key={`${citation.source}-${index}`}>
                    <span className="text-gray-500">{citation.source}</span>
                    {citation.ref ? ` · ${citation.ref}` : ""}
                    {citation.title ? ` · ${citation.title}` : ""}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {result.pending_action?.requires_approval && (
            <div className="border border-amber-400 bg-amber-50 p-3 rounded text-sm">
              <strong>待审批动作：</strong> {result.pending_action.action}
              <pre className="mt-2 text-xs overflow-auto">
                {JSON.stringify(result.pending_action.payload, null, 2)}
              </pre>
            </div>
          )}

          <p className="text-xs text-gray-500">session_id: {result.session_id}</p>
        </div>
      )}
    </main>
  );
}
