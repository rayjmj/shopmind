import type { Approval, ChatResult, ChatState, ChatResume } from "@/lib/types";

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

function errorDetail(payload: unknown): string {
  if (typeof payload === "object" && payload && "detail" in payload) {
    const detail = (payload as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      return detail
        .map((item) =>
          typeof item === "object" && item && "msg" in item
            ? String((item as { msg: unknown }).msg)
            : String(item),
        )
        .join("；");
    }
  }
  return "请求失败";
}

/** 浏览器统一走 next.config.ts 的 /api 代理，避免 CORS 和 Cookie 问题。 */
export async function apiFetch<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const headers = new Headers(init.headers);
  if (!headers.has("content-type")) {
    headers.set("content-type", "application/json");
  }
  const res = await fetch(`/api${path}`, { ...init, headers });
  const payload: unknown = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new ApiError(errorDetail(payload), res.status);
  }
  return payload as T;
}

export type StreamHandlers = {
  onStart?: (data: { session_id: string }) => void;
  onMeta?: (data: { session_id: string; agent: string; intent: string }) => void;
  onDelta?: (text: string) => void;
};

type StreamEvent = {
  event: string;
  data: Record<string, unknown>;
};

function parseBlock(block: string): StreamEvent | null {
  let event = "message";
  const dataLines: string[] = [];
  for (const line of block.split("\n")) {
    if (line.startsWith("event:")) {
      event = line.slice(6).trim();
    } else if (line.startsWith("data:")) {
      dataLines.push(line.slice(5).trimStart());
    }
  }
  if (dataLines.length === 0) return null;
  try {
    return { event, data: JSON.parse(dataLines.join("\n")) };
  } catch {
    return null;
  }
}

/** 读取 SSE 流：delta 用于逐字渲染，最终返回完整 ChatResult。 */
export async function streamChat(
  message: string,
  sessionId: string,
  context: Record<string, string> | undefined,
  handlers: StreamHandlers = {},
): Promise<ChatResult> {
  const res = await fetch("/api/chat/stream", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ message, session_id: sessionId, context }),
  });

  if (!res.ok || !res.body) {
    const payload: unknown = await res.json().catch(() => ({}));
    throw new ApiError(errorDetail(payload), res.status);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let result: ChatResult | null = null;

  const dispatch = (block: string) => {
    const parsed = parseBlock(block);
    if (!parsed) return;
    const { event, data } = parsed;
    if (event === "start") {
      handlers.onStart?.(data as { session_id: string });
    } else if (event === "meta") {
      handlers.onMeta?.(data as { session_id: string; agent: string; intent: string });
    } else if (event === "delta") {
      handlers.onDelta?.(String(data.text ?? ""));
    } else if (event === "result") {
      result = data as unknown as ChatResult;
    } else if (event === "error") {
      throw new ApiError(String(data.detail ?? "流式响应失败"), 502);
    }
  };

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let index = buffer.indexOf("\n\n");
    while (index >= 0) {
      dispatch(buffer.slice(0, index));
      buffer = buffer.slice(index + 2);
      index = buffer.indexOf("\n\n");
    }
  }

  buffer += decoder.decode();
  if (buffer.trim()) dispatch(buffer);
  if (!result) {
    throw new ApiError("流式响应未完成", 502);
  }
  return result;
}

export function decideApproval(
  approvalId: string,
  decision: "approve" | "reject",
): Promise<Approval> {
  return apiFetch<Approval>(
    `/approvals/${encodeURIComponent(approvalId)}/decision`,
    {
      method: "POST",
      body: JSON.stringify({ decision }),
    },
  );
}

export function getChatState(sessionId: string): Promise<ChatState> {
  return apiFetch<ChatState>(
    `/chat/state?session_id=${encodeURIComponent(sessionId)}`,
  );
}

export function resumeChat(sessionId: string): Promise<ChatResume> {
  return apiFetch<ChatResume>("/chat/resume", {
    method: "POST",
    body: JSON.stringify({ session_id: sessionId }),
  });
}
