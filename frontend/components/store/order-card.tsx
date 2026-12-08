import Link from "next/link";
import { ChevronRight, Package } from "lucide-react";

import { formatCurrency, formatDate, orderStatusLabel } from "@/lib/format";
import type { Order } from "@/lib/types";

const STATUS_STYLE: Record<string, string> = {
  pending: "bg-amber-50 text-amber-700",
  paid: "bg-sky-50 text-sky-700",
  shipped: "bg-indigo-50 text-indigo-700",
  delivered: "bg-emerald-50 text-emerald-700",
  cancelled: "bg-slate-100 text-slate-500",
  refunded: "bg-rose-50 text-rose-700",
};

export function OrderCard({ order }: { order: Order }) {
  return (
    <Link
      href={`/orders/${order.id}`}
      className="group block rounded-2xl border border-slate-200 bg-white p-4 transition hover:border-indigo-200 hover:shadow-lg hover:shadow-indigo-100/50"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
        <div className="flex items-center gap-2">
          <Package className="h-4 w-4 text-indigo-500" />
          <span className="text-sm font-semibold text-slate-900">{order.id}</span>
          <span className="text-[11px] text-slate-400">
            {formatDate(order.created_at)}
          </span>
        </div>
        <span
          className={`rounded-full px-2.5 py-1 text-[11px] font-medium ${
            STATUS_STYLE[order.status] ?? "bg-slate-100 text-slate-500"
          }`}
        >
          {orderStatusLabel(order.status)}
        </span>
      </div>

      <div className="space-y-1.5 py-3">
        {order.items.map((item) => (
          <div
            key={`${order.id}-${item.product_id}`}
            className="flex items-center justify-between gap-3 text-xs"
          >
            <span className="truncate text-slate-600">
              {item.title ?? item.product_id} × {item.quantity}
            </span>
            <span className="shrink-0 tabular-nums text-slate-500">
              {formatCurrency(item.unit_price * item.quantity)}
            </span>
          </div>
        ))}
      </div>

      <div className="flex items-center justify-between border-t border-slate-100 pt-3">
        <span className="text-[11px] text-slate-400">
          {order.shipment
            ? `${order.shipment.carrier} · ${order.shipment.status}`
            : "暂无物流信息"}
        </span>
        <span className="flex items-center gap-1 text-xs text-slate-500">
          合计
          <strong className="text-sm text-slate-900">
            {formatCurrency(order.total_amount)}
          </strong>
          <ChevronRight className="h-3.5 w-3.5 transition group-hover:translate-x-0.5" />
        </span>
      </div>
    </Link>
  );
}
