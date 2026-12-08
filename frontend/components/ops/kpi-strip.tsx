import { Banknote, ReceiptText, TrendingUp, Wallet } from "lucide-react";

import { formatCurrency } from "@/lib/format";
import type { AnalyticsOverview } from "@/lib/types";

export function KpiStrip({ overview }: { overview: AnalyticsOverview }) {
  const { summary, refunds } = overview;
  const items = [
    {
      label: "GMV",
      value: formatCurrency(summary.gmv),
      hint: `最近 ${summary.days} 天`,
      icon: Banknote,
      tone: "text-indigo-600 bg-indigo-50",
    },
    {
      label: "订单数",
      value: String(summary.orders),
      hint: "未取消订单",
      icon: ReceiptText,
      tone: "text-sky-600 bg-sky-50",
    },
    {
      label: "客单价",
      value: formatCurrency(summary.avg_order_value),
      hint: "GMV / 订单数",
      icon: Wallet,
      tone: "text-emerald-600 bg-emerald-50",
    },
    {
      label: "退款率",
      value: `${(refunds.refund_rate * 100).toFixed(1)}%`,
      hint: `${refunds.refund_tickets} 张退款工单`,
      icon: TrendingUp,
      tone: "text-rose-600 bg-rose-50",
    },
  ];

  return (
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
      {items.map((item) => {
        const Icon = item.icon;
        return (
          <div
            key={item.label}
            className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"
          >
            <div className="flex items-center justify-between">
              <span className={`flex h-9 w-9 items-center justify-center rounded-xl ${item.tone}`}>
                <Icon className="h-4 w-4" />
              </span>
              <span className="rounded-full bg-slate-50 px-2 py-1 text-[10px] text-slate-400">
                实时
              </span>
            </div>
            <p className="mt-3 text-[11px] text-slate-400">{item.label}</p>
            <p className="mt-0.5 text-2xl font-bold tracking-tight text-slate-900">
              {item.value}
            </p>
            <p className="mt-1 text-[10px] text-slate-400">{item.hint}</p>
          </div>
        );
      })}
    </div>
  );
}
