import type { Metadata } from "next";
import Link from "next/link";
import { AlertTriangle, RefreshCw } from "lucide-react";

import { KpiStrip } from "@/components/ops/kpi-strip";
import { OpsAskPanel } from "@/components/ops/ops-ask-panel";
import { getAnalyticsOverview } from "@/lib/server-api";

export const metadata: Metadata = {
  title: "经营问数",
};

export default async function OpsPage() {
  const overview = await getAnalyticsOverview(30);

  if (!overview) {
    return (
      <div className="rounded-2xl border border-amber-200 bg-amber-50 p-8 text-center">
        <AlertTriangle className="mx-auto h-8 w-8 text-amber-500" />
        <h2 className="mt-3 text-lg font-bold text-amber-900">暂时无法加载经营指标</h2>
        <p className="mt-1 text-sm text-amber-700">
          请确认后端已启动，且数据库连接正常。
        </p>
        <Link
          href="/ops"
          className="mt-4 inline-flex items-center gap-1.5 rounded-full bg-amber-500 px-4 py-2 text-xs font-medium text-white hover:bg-amber-600"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          重新加载
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-indigo-500">
            Overview · last 30 days
          </p>
          <h2 className="mt-1 text-2xl font-bold text-slate-900">经营概览</h2>
          <p className="mt-1 text-xs text-slate-500">
            先看关键指标，再用自然语言追问；每个结论都能追溯到指标口径。
          </p>
        </div>
        <span className="rounded-full border border-slate-200 bg-white px-3 py-1.5 text-[11px] text-slate-500">
          统计窗口：最近 {overview.summary.days} 天
        </span>
      </div>

      <KpiStrip overview={overview} />
      <OpsAskPanel overview={overview} />
    </div>
  );
}
