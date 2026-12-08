"use client";

import { useEffect, useRef, useState } from "react";
import {
  ArrowUp,
  Headphones,
  MessageCircle,
  Minus,
  Send,
  ShieldCheck,
  Sparkles,
  X,
} from "lucide-react";

import { CitationList } from "@/components/chat/citation-list";
import { Markdown } from "@/components/chat/markdown";
import { FindingList } from "@/components/chat/finding-renderer";
import { ToolTrace } from "@/components/chat/tool-trace";
import { useSupport } from "@/components/support/support-context";
import {
  apiFetch,
  decideApproval,
  getChatState,
  resumeChat,
  streamChat,
} from "@/lib/api";
import { cn } from "@/lib/cn";
import type { ChatResult, SupportHandoffResponse } from "@/lib/types";

type Message =
  | { id: string; role: "user"; text: string }
  | { id: string; role: "assistant"; text: string; streaming?: boolean }
  | { id: string; role: "assistant"; result: ChatResult };

const ACTION_LABELS: Record<string, string> = {
  create_after_sale_ticket: "创建售后工单",
  escalate_to_human: "转人工处理",
};

const QUICK_PROMPTS: Record<string, string[]> = {
  home: ["推荐 200 元以内的油皮洗面奶", "我的订单到哪了", "退换货政策是什么"],
  product: ["这款适合油皮吗", "和同类商品比有什么优势", "有优惠吗"],
  order: ["物流到哪了", "我要申请退货", "转人工"],
};

function newId(): string {
  return `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}



export function SupportWidget() {
  const { open, context, openSupport, closeSupport } = useSupport();
  const [messages, setMessages] = useState<Message[]>([
    {
      id: "welcome",
      role: "assistant",
      text: "你好，我是 ShopMind 智能客服。可以帮你挑商品、查订单物流或处理售后。",
    },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [showHandoff, setShowHandoff] = useState(false);
  const [handoffReason, setHandoffReason] = useState("");
  const [handoffLoading, setHandoffLoading] = useState(false);
  const [handoffResult, setHandoffResult] =
    useState<SupportHandoffResponse | null>(null);
  const [deciding, setDeciding] = useState<string | null>(null);
  const [decided, setDecided] = useState<Record<string, string>>({});
  const [resumeAvailable, setResumeAvailable] = useState(false);
  const [resuming, setResuming] = useState(false);
  const sessionRef = useRef<string | null>(null);
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (open) {
      endRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [open, messages, loading]);

  useEffect(() => {
    const saved = window.localStorage.getItem("shopmind:session");
    if (!saved) return;
    sessionRef.current = saved;
    getChatState(saved)
      .then((state) => setResumeAvailable(state.has_state))
      .catch(() => setResumeAvailable(false));
  }, []);

  const sessionId = () => {
    if (!sessionRef.current) {
      sessionRef.current = crypto.randomUUID();
      window.localStorage.setItem("shopmind:session", sessionRef.current);
    }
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
      const result = await streamChat(
        message,
        sessionId(),
        {
          page: context.page ?? "home",
          ...(context.product_id ? { product_id: context.product_id } : {}),
          ...(context.order_id ? { order_id: context.order_id } : {}),
        },
        {
          onDelta: (chunk) => {
            setMessages((prev) =>
              prev.map((item) =>
                item.id === replyId && "text" in item
                  ? { ...item, text: item.text + chunk }
                  : item,
              ),
            );
          },
        },
      );
      setMessages((prev) =>
        prev.map((item) =>
          item.id === replyId
            ? { id: replyId, role: "assistant", result }
            : item,
        ),
      );
    } catch (error) {
      const detail =
        error instanceof Error ? error.message : "网络异常，请稍后再试";
      setMessages((prev) =>
        prev.map((item) =>
          item.id === replyId
            ? { id: replyId, role: "assistant", text: detail }
            : item,
        ),
      );
    } finally {
      setLoading(false);
    }
  };

  const resumeLast = async () => {
    const id = sessionRef.current;
    if (!id || resuming) return;
    setResuming(true);
    try {
      const result = await resumeChat(id);
      setResumeAvailable(false);
      setMessages((prev) => [
        ...prev,
        { id: newId(), role: "assistant", result },
      ]);
    } catch (error) {
      setMessages((prev) => [
        ...prev,
        {
          id: newId(),
          role: "assistant",
          text:
            error instanceof Error
              ? error.message
              : "没有可恢复的会话，请重新开始咨询。",
        },
      ]);
    } finally {
      setResuming(false);
    }
  };

  const decide = async (approvalId: string, decision: "approve" | "reject") => {
    if (deciding) return;
    setDeciding(approvalId);
    try {
      const approval = await decideApproval(approvalId, decision);
      const outcome = approval.result ?? {};
      const ticket = outcome.ticket_id ? `（工单 ${String(outcome.ticket_id)}）` : "";
      const text =
        String(outcome.message ?? (decision === "reject" ? "已拒绝该动作。" : "已执行。")) +
        ticket;
      setDecided((prev) => ({ ...prev, [approvalId]: text }));
      setMessages((prev) => [
        ...prev,
        { id: newId(), role: "assistant", text },
      ]);
    } catch (error) {
      const detail =
        error instanceof Error ? error.message : "审批失败，请稍后再试";
      setMessages((prev) => [
        ...prev,
        { id: newId(), role: "assistant", text: detail },
      ]);
    } finally {
      setDeciding(null);
    }
  };

  const submitHandoff = async () => {
    const reason = handoffReason.trim() || "用户请求转人工";
    setHandoffLoading(true);
    try {
      const result = await apiFetch<SupportHandoffResponse>("/support/handoff", {
        method: "POST",
        body: JSON.stringify({
          reason,
          order_id: context.order_id,
          product_id: context.product_id,
        }),
      });
      setHandoffResult(result);
      setShowHandoff(false);
      setHandoffReason("");
      setMessages((prev) => [
        ...prev,
        {
          id: newId(),
          role: "assistant",
          text: `已为你转接人工客服（演示）：工单 ${result.ticket_id}，当前排队第 ${result.queue_position} 位。`,
        },
      ]);
    } catch (error) {
      setMessages((prev) => [
        ...prev,
        {
          id: newId(),
          role: "assistant",
          text: error instanceof Error ? error.message : "转人工失败，请稍后再试",
        },
      ]);
    } finally {
      setHandoffLoading(false);
    }
  };

  const contextLabel =
    context.productTitle ??
    (context.order_id ? `订单 ${context.order_id}` : null) ??
    (context.page === "product"
      ? "当前商品"
      : context.page === "order"
        ? "当前订单"
        : "全站咨询");

  if (!open) {
    return (
      <button
        type="button"
        onClick={() => openSupport({ page: "home" })}
        className="support-pulse fixed bottom-5 right-5 z-40 flex items-center gap-2 rounded-full bg-indigo-600 px-4 py-3 text-sm font-medium text-white shadow-lg shadow-indigo-600/30 transition hover:bg-indigo-700"
        aria-label="打开智能客服"
      >
        <MessageCircle className="h-5 w-5" />
        <span className="hidden sm:inline">问 AI 客服</span>
      </button>
    );
  }

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-end bg-slate-900/20 p-0 backdrop-blur-[1px] sm:p-5">
      <section
        className="flex h-[100dvh] w-full flex-col overflow-hidden bg-white shadow-2xl sm:h-[min(720px,calc(100dvh-2.5rem))] sm:w-[420px] sm:rounded-3xl sm:border sm:border-slate-200"
        aria-label="ShopMind 智能客服"
      >
        <header className="flex items-center justify-between border-b border-slate-100 bg-gradient-to-r from-indigo-600 to-violet-600 px-4 py-3 text-white">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-full bg-white/15">
              <Headphones className="h-5 w-5" />
            </div>
            <div>
              <p className="text-sm font-semibold">ShopMind 智能客服</p>
              <p className="flex items-center gap-1 text-[11px] text-indigo-100">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-300" />
                在线 · 多 Agent 协同
              </p>
            </div>
          </div>
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={() => openSupport({ page: "home" })}
              className="rounded-full p-2 text-indigo-100 hover:bg-white/10"
              aria-label="最小化"
            >
              <Minus className="h-4 w-4" />
            </button>
            <button
              type="button"
              onClick={closeSupport}
              className="rounded-full p-2 text-indigo-100 hover:bg-white/10"
              aria-label="关闭客服"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </header>

        <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50/80 px-4 py-2">
          <span className="flex items-center gap-1.5 text-[11px] text-slate-500">
            <Sparkles className="h-3.5 w-3.5 text-indigo-500" />
            {contextLabel}
          </span>
          <div className="flex items-center gap-2">
            {resumeAvailable && (
              <button
                type="button"
                onClick={() => void resumeLast()}
                disabled={resuming}
                className="text-[11px] font-medium text-indigo-500 hover:text-indigo-700 disabled:opacity-50"
              >
                {resuming ? "恢复中..." : "继续上次会话"}
              </button>
            )}
            {context.page !== "home" && (
              <button
                type="button"
                onClick={() => openSupport({ page: "home" })}
                className="text-[11px] text-slate-400 hover:text-slate-600"
              >
                清除上下文
              </button>
            )}
          </div>
        </div>

        <div className="flex-1 space-y-3 overflow-y-auto bg-slate-50/50 px-3 py-4">
          {messages.map((message) => (
            <div
              key={message.id}
              className={cn(
                "flex",
                message.role === "user" ? "justify-end" : "justify-start",
              )}
            >
              <div
                className={cn(
                  "max-w-[92%] rounded-2xl px-3.5 py-2.5 text-sm leading-6",
                  message.role === "user"
                    ? "rounded-br-md bg-indigo-600 text-white"
                    : "rounded-bl-md border border-slate-200 bg-white text-slate-700 shadow-sm",
                )}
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
                      compact
                      className="mt-2"
                    />
                    <CitationList citations={message.result.citations} />
                    <ToolTrace calls={message.result.tool_trace ?? []} />
                    {message.result.handoff_suggested && (
                      <button
                        type="button"
                        onClick={() => setShowHandoff(true)}
                        className="mt-2 rounded-lg bg-indigo-600 px-2.5 py-1.5 text-[11px] font-medium text-white hover:bg-indigo-700"
                      >
                        转人工
                      </button>
                    )}
                    {message.result.error_code && (
                      <p className="mt-2 rounded-lg bg-rose-50 px-2 py-1 text-[10px] text-rose-600">
                        错误码：{message.result.error_code}
                      </p>
                    )}
                    {message.result.requires_approval && (
                      <div className="mt-3 rounded-xl border border-amber-200 bg-amber-50 p-2.5">
                        <p className="text-xs font-semibold text-amber-900">
                          待确认动作：
                          {ACTION_LABELS[message.result.pending_action?.action ?? ""] ??
                            message.result.pending_action?.action}
                        </p>
                        {message.result.pending_action?.id &&
                        decided[message.result.pending_action.id] ? (
                          <p className="mt-1 text-[11px] text-emerald-700">
                            {decided[message.result.pending_action.id]}
                          </p>
                        ) : (
                          <>
                            <p className="mt-1 text-[11px] text-amber-700">
                              这是演示环境，同意后才会真正创建工单，不会产生真实退款。
                            </p>
                            {message.result.pending_action?.id ? (
                              <div className="mt-2 flex flex-wrap gap-2">
                                <button
                                  type="button"
                                  disabled={deciding === message.result.pending_action.id}
                                  onClick={() =>
                                    void decide(
                                      message.result.pending_action!.id!,
                                      "approve",
                                    )
                                  }
                                  className="rounded-lg bg-amber-500 px-2.5 py-1.5 text-[11px] font-medium text-white hover:bg-amber-600 disabled:opacity-50"
                                >
                                  {deciding === message.result.pending_action.id
                                    ? "执行中..."
                                    : "同意执行"}
                                </button>
                                <button
                                  type="button"
                                  disabled={deciding === message.result.pending_action.id}
                                  onClick={() =>
                                    void decide(
                                      message.result.pending_action!.id!,
                                      "reject",
                                    )
                                  }
                                  className="rounded-lg border border-amber-300 bg-white px-2.5 py-1.5 text-[11px] font-medium text-amber-700 hover:bg-amber-100 disabled:opacity-50"
                                >
                                  拒绝
                                </button>
                              </div>
                            ) : (
                              <button
                                type="button"
                                onClick={() => setShowHandoff(true)}
                                className="mt-2 rounded-lg bg-amber-500 px-2.5 py-1.5 text-[11px] font-medium text-white hover:bg-amber-600"
                              >
                                确认并转人工
                              </button>
                            )}
                          </>
                        )}
                      </div>
                    )}
                  </>
                )}
              </div>
            </div>
          ))}
          {loading &&
            !messages.some((item) => "streaming" in item && item.streaming) && (
            <div className="flex justify-start">
              <div className="flex items-center gap-1 rounded-2xl rounded-bl-md border border-slate-200 bg-white px-3 py-2.5 text-xs text-slate-400 shadow-sm">
                <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-indigo-400 [animation-delay:-0.2s]" />
                <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-indigo-400 [animation-delay:-0.1s]" />
                <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-indigo-400" />
                Agent 思考中
              </div>
            </div>
          )}
          <div ref={endRef} />
        </div>

        {showHandoff && (
          <div className="border-t border-slate-100 bg-white p-3">
            <div className="rounded-xl border border-indigo-100 bg-indigo-50/60 p-3">
              <p className="mb-2 text-xs font-semibold text-indigo-900">
                转人工说明（演示入口）
              </p>
              <textarea
                value={handoffReason}
                onChange={(event) => setHandoffReason(event.target.value)}
                rows={2}
                placeholder="简单描述你的问题，方便客服跟进"
                className="w-full resize-none rounded-lg border border-indigo-200 bg-white px-2.5 py-2 text-xs outline-none focus:border-indigo-400"
              />
              <div className="mt-2 flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setShowHandoff(false)}
                  className="rounded-lg px-2.5 py-1.5 text-[11px] text-slate-500 hover:bg-white"
                >
                  取消
                </button>
                <button
                  type="button"
                  onClick={submitHandoff}
                  disabled={handoffLoading}
                  className="rounded-lg bg-indigo-600 px-3 py-1.5 text-[11px] font-medium text-white disabled:opacity-50"
                >
                  {handoffLoading ? "提交中..." : "提交工单"}
                </button>
              </div>
            </div>
          </div>
        )}

        {handoffResult && !showHandoff && (
          <div className="border-t border-emerald-100 bg-emerald-50 px-4 py-2 text-[11px] text-emerald-700">
            工单 {handoffResult.ticket_id} 已创建，排队第 {handoffResult.queue_position} 位
          </div>
        )}

        <div className="border-t border-slate-100 bg-white p-3">
          <div className="mb-2 flex gap-1.5 overflow-x-auto no-scrollbar">
            {(QUICK_PROMPTS[context.page ?? "home"] ?? QUICK_PROMPTS.home).map(
              (prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => send(prompt)}
                  className="shrink-0 rounded-full border border-slate-200 px-2.5 py-1 text-[11px] text-slate-500 transition hover:border-indigo-200 hover:bg-indigo-50 hover:text-indigo-600"
                >
                  {prompt}
                </button>
              ),
            )}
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
              placeholder="描述你的问题..."
              className="max-h-24 min-h-10 flex-1 resize-none rounded-xl border border-slate-200 px-3 py-2 text-sm outline-none transition focus:border-indigo-400 focus:ring-2 focus:ring-indigo-100"
            />
            <button
              type="button"
              onClick={() => void send(input)}
              disabled={loading || !input.trim()}
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-indigo-600 text-white transition hover:bg-indigo-700 disabled:opacity-40"
              aria-label="发送"
            >
              {input.trim() ? (
                <Send className="h-4 w-4" />
              ) : (
                <ArrowUp className="h-4 w-4" />
              )}
            </button>
          </div>
          <div className="mt-2 flex items-center justify-start text-[10px] text-slate-400">
            <span className="flex items-center gap-1">
              <ShieldCheck className="h-3 w-3" />
              AI 回答仅供参考
            </span>
          </div>
        </div>
      </section>
    </div>
  );
}
