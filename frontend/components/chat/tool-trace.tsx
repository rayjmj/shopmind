import { cn } from "@/lib/cn";
import type { ToolCallTrace } from "@/lib/types";

export function ToolTrace({ calls }: { calls: ToolCallTrace[] }) {
  if (calls.length === 0) return null;

  return (
    <div className="mt-2 rounded-xl border border-slate-200 bg-slate-50/80 p-2.5">
      <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-400">
        工具调用
      </p>
      <ol className="mt-1.5 space-y-1.5">
        {calls.map((call, index) => (
          <li key={`${call.tool}-${index}`} className="flex items-start gap-2">
            <span className="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-indigo-100 text-[9px] font-semibold text-indigo-600">
              {index + 1}
            </span>
            <div className="min-w-0 flex-1">
              <p className="flex flex-wrap items-center gap-x-2 text-[11px]">
                <span className="font-medium text-slate-700">{call.tool}</span>
                <span className="text-slate-400">
                  {(call.latency_ms ?? 0).toFixed(0)}ms
                </span>
                <span
                  className={cn(
                    "font-medium",
                    call.status === "ok" ? "text-emerald-600" : "text-rose-600",
                  )}
                >
                  {call.status === "ok" ? "成功" : "失败"}
                </span>
              </p>
              <p className="truncate text-[10px] text-slate-500">
                {call.result_summary}
              </p>
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
}
