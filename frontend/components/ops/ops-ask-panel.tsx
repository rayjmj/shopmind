"use client";

import { useEffect, useRef, useState } from "react";
import {
  ArrowUp,
  BarChart3,
  Bot,
  Database,
  Loader2,
  Sparkles,
  UserRound,
} from "lucide-react";

import { CitationList } from "@/components/chat/citation-list";
import { FindingList } from "@/components/chat/finding-renderer";
import { Markdown } from "@/components/chat/markdown";
import { ToolTrace } from "@/components/chat/tool-trace";
import { SimpleBarChart, SimpleLineChart } from "@/components/charts/simple-chart";
import { streamChat } from "@/lib/api";
import { formatCurrency } from "@/lib/format";
import type { AnalyticsOverview, ChatResult } from "@/lib/types";

type Message =
  | { id: string; role: "user"; text: string }
  | { id: string; role: "assistant"; result: ChatResult }
  | { id: string; role: "assistant"; text: string; streaming?: boolean };

const SUGGESTIONS = [
  "最近 30 天 GMV 和订单量",
  "本月退款率最高的品类",
  "各品类 GMV 排名",
  "低库存商品有哪些",
];

function newId(): string {
  return `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

export function OpsAskPanel({ overview }: { overview: AnalyticsOverview }) {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: "welcome",
      role: "assistant",
      text: "你好，我是经营问数 Agent。可以在受限指标集上回答 GMV、退款率、品类排名等问题。",
    },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const sessionRef = useRef<string | null>(null);
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const sessionId = () => {
    if (!sessionRef.current) sessionRef.current = crypto.randomUUID();
    return sessionRef.current;
  };

  const send = async (text: string) => {
    const message = text.trim();
    if (!message || loading) return;
    setInput("");
    setMessages((prev) => [...prev, { id: newId(), role: "user", text: message }]);
    setLoading(true);

    const replyId = newId();
    setMessages((prev) => [
      ...prev,
      { id: replyId, role: "assistant", text: "", streaming: true },
    ]);

    try {
      const result = await streamChat(message, sessionId(), { page: "ops" }, {
        onDelta: (chunk) => {
          setMessages((prev) =>
            prev.map((item) =>
              item.id === replyId && "text" in item
                ? { ...item, text: item.text + chunk }
                : item,
            ),
          );
        },
      });
      setMessages((prev) =>
        prev.map((item) =>
          item.id === replyId
            ? { id: replyId, role: "assistant", result }
            : item,
        ),
      );
    } catch (error) {
      setMessages((prev) =>
        prev.map((item) =>
          item.id === replyId
            ? {
                id: replyId,
                role: "assistant",
                text: error instanceof Error ? error.message : "问数失败，请稍后再试",
              }
            : item,
        ),
      );
    } finally {
      setLoading(false);
    }
  };

  const categoryData = overview.categories.map((item) => ({
    label: item.category,
    value: item.gmv,
  }));
  const trendData = overview.trend.map((item) => ({
    label: item.date.slice(5),
    value: item.gmv,
  }));

  return (
    <div className="grid gap-4 xl:grid-cols-[minmax(0,1.35fr)_minmax(320px,0.65fr)]">
      <section className="flex min-h-[560px] flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
        <header className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
          <div className="flex items-center gap-2">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
              <Bot className="h-4 w-4" />
            </span>
            <div>
              <p className="text-sm font-semibold text-slate-900">经营问数</p>
              <p className="text-[10px] text-slate-400">
                自然语言 → 受限指标查询 → 图表
              </p>
            </div>
          </div>
          <span className="flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-1 text-[10px] text-emerald-600">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
            Agent 在线
          </span>
        </header>

        <div className="flex-1 space-y-4 overflow-y-auto bg-slate-50/50 px-4 py-4">
          {messages.map((message) => (
            <div
              key={message.id}
              className={`flex gap-2.5 ${
                message.role === "user" ? "justify-end" : "justify-start"
              }`}
            >
              {message.role === "assistant" && (
                <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-indigo-600 text-white">
                  <Sparkles className="h-3.5 w-3.5" />
                </span>
              )}
              <div
                className={`max-w-[88%] rounded-2xl px-3.5 py-2.5 text-sm leading-6 ${
                  message.role === "user"
                    ? "rounded-br-md bg-indigo-600 text-white"
                    : "rounded-bl-md border border-slate-200 bg-white text-slate-700 shadow-sm"
                }`}
              >
                {"text" in message ? (
                  message.text ? (
                    <Markdown>{message.text}</Markdown>
                  ) : (
                    <span className="flex items-center gap-1 py-0.5">
                      <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-indigo-400 [animation-delay:-0.2s]" />
                      <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-indigo-400 [animation-delay:-0.1s]" />
                      <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-indigo-400" />
                    </span>
                  )
                ) : (
                  <>
                    <Markdown>{message.result.answer}</Markdown>
                    <FindingList
                      findings={message.result.findings}
                      compact={false}
                      className="mt-3"
                    />
                    <CitationList citations={message.result.citations} />
                    <ToolTrace calls={message.result.tool_trace ?? []} />
                    {message.result.error_code && (
                      <p className="mt-2 rounded-lg bg-rose-50 px-2 py-1 text-[10px] text-rose-600">
                        错误码：{message.result.error_code}
                      </p>
                    )}
                  </>
                )}
              </div>
              {message.role === "user" && (
                <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-200 text-slate-500">
                  <UserRound className="h-3.5 w-3.5" />
                </span>
              )}
            </div>
          ))}
          {loading &&
            !messages.some((item) => "streaming" in item && item.streaming) && (
            <div className="flex items-center gap-2 text-xs text-slate-400">
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
              正在查询受限指标集...
            </div>
          )}
          <div ref={endRef} />
        </div>

        <div className="border-t border-slate-100 bg-white p-3">
          <div className="mb-2 flex gap-1.5 overflow-x-auto no-scrollbar">
            {SUGGESTIONS.map((prompt) => (
              <button
                key={prompt}
                type="button"
                onClick={() => void send(prompt)}
                className="shrink-0 rounded-full border border-slate-200 px-2.5 py-1 text-[11px] text-slate-500 transition hover:border-indigo-200 hover:bg-indigo-50 hover:text-indigo-600"
              >
                {prompt}
              </button>
            ))}
          </div>
          <div className="flex items-end gap-2">
            <textarea
              value={input}
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  void send(input);
                }
              }}
              rows={1}
              placeholder="例如：最近 30 天退款率最高的品类"
              className="max-h-24 min-h-10 flex-1 resize-none rounded-xl border border-slate-200 px-3 py-2 text-sm outline-none focus:border-indigo-400 focus:ring-2 focus:ring-indigo-100"
            />
            <button
              type="button"
              onClick={() => void send(input)}
              disabled={loading || !input.trim()}
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-indigo-600 text-white disabled:opacity-40"
              aria-label="发送"
            >
              <ArrowUp className="h-4 w-4" />
            </button>
          </div>
        </div>
      </section>

      <aside className="space-y-4">
        <section className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <BarChart3 className="h-4 w-4 text-indigo-500" />
              品类 GMV
            </h2>
            <span className="text-[10px] text-slate-400">{overview.summary.days} 天</span>
          </div>
          <SimpleBarChart data={categoryData} className="mt-4" />
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900">GMV 趋势</h2>
            <span className="text-[10px] text-slate-400">按天聚合</span>
          </div>
          <SimpleLineChart data={trendData} className="mt-2" />
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <Database className="h-4 w-4 text-indigo-500" />
            指标口径
          </h2>
          <dl className="mt-3 space-y-3 text-[11px]">
            <div>
              <dt className="font-medium text-slate-600">GMV</dt>
              <dd className="mt-0.5 text-slate-400">
                统计窗口内未取消订单的成交金额总和。
              </dd>
            </div>
            <div>
              <dt className="font-medium text-slate-600">退款率</dt>
              <dd className="mt-0.5 text-slate-400">
                退款工单数 / 订单数，当前为{" "}
                {(overview.refunds.refund_rate * 100).toFixed(1)}%。
              </dd>
            </div>
            <div>
              <dt className="font-medium text-slate-600">客单价</dt>
              <dd className="mt-0.5 text-slate-400">
                GMV / 订单数，当前为 {formatCurrency(overview.summary.avg_order_value)}。
              </dd>
            </div>
          </dl>
          <p className="mt-3 rounded-lg bg-slate-50 px-2.5 py-2 text-[10px] leading-4 text-slate-400">
            问数只访问后端定义好的指标，不允许模型直接生成 SQL。
          </p>
        </section>
      </aside>
    </div>
  );
}
