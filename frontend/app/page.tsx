"use client";
import { useEffect, useState } from "react";

type ChatResult = { answer: string; session_id: string };
type Me = { sub: string; name: string; email: string | null };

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
    <main className="p-8 max-w-2xl mx-auto">
      <div className="flex items-center justify-between mb-4">
        <h1 className="text-2xl font-bold">Agent Portfolio</h1>
        <div className="text-sm">
          {authChecked &&
            (user && user.sub !== "anonymous" ? (
              <span>
                {displayName}{" "}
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

      <input
        className="border p-2 w-full mb-2"
        value={message}
        onChange={(e) => setMessage(e.target.value)}
        onKeyDown={(e) => e.key === "Enter" && handleSubmit()}
        placeholder="输入问题..."
      />
      <button
        className="bg-black text-white px-4 py-2 rounded disabled:opacity-50"
        onClick={handleSubmit}
        disabled={loading}
      >
        {loading ? "思考中..." : "发送"}
      </button>

      {error && <p className="mt-4 text-red-600">{error}</p>}

      {result && (
        <div className="mt-4">
          <h3 className="font-bold mb-2">回答：</h3>
          <p className="whitespace-pre-wrap">{result.answer}</p>
          <p className="mt-2 text-xs text-gray-500">
            session_id: {result.session_id}
          </p>
        </div>
      )}
    </main>
  );
}
