import Link from "next/link";
import { BadgeCheck, Package, ScrollText } from "lucide-react";

import { SimpleBarChart, SimpleLineChart } from "@/components/charts/simple-chart";
import { ProductVisual } from "@/components/store/product-visual";
import { cn } from "@/lib/cn";
import { formatCurrency, formatDate, orderStatusLabel } from "@/lib/format";
import type { Finding, Order, Product } from "@/lib/types";

function asProduct(finding: Finding): Product {
  return finding.data as unknown as Product;
}

function asOrder(finding: Finding): Order {
  return finding.data as unknown as Order;
}

function ProductFinding({ product, compact }: { product: Product; compact: boolean }) {
  return (
    <Link
      href={`/products/${product.id}`}
      className="group flex gap-3 rounded-xl border border-slate-200 bg-white p-2.5 transition hover:border-indigo-200 hover:bg-indigo-50/30"
    >
      <ProductVisual
        category={product.category}
        title={product.title}
        imageUrl={product.image_url}
        compact={compact}
        className={compact ? "h-16 w-16" : "h-20 w-20"}
      />
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-semibold text-slate-900 group-hover:text-indigo-700">
          {product.title}
        </p>
        <p className="mt-0.5 text-xs text-slate-500">{product.brand}</p>
        <div className="mt-1.5 flex flex-wrap items-center gap-2">
          <span className="text-sm font-bold text-slate-900">
            {formatCurrency(product.price)}
          </span>
          <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] text-slate-500">
            库存 {product.stock}
          </span>
        </div>
      </div>
    </Link>
  );
}

function OrderFinding({ order }: { order: Order }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-3">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Package className="h-4 w-4 text-indigo-500" />
          <span className="text-sm font-semibold text-slate-900">{order.id}</span>
        </div>
        <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-[11px] text-indigo-600">
          {orderStatusLabel(order.status)}
        </span>
      </div>
      <p className="mt-1 text-xs text-slate-500">
        {formatDate(order.created_at)} · {formatCurrency(order.total_amount)}
      </p>
      <ul className="mt-2 space-y-1 text-xs text-slate-600">
        {order.items?.map((item) => (
          <li key={`${order.id}-${item.product_id}`} className="flex justify-between gap-3">
            <span className="truncate">
              {item.title ?? item.product_id} × {item.quantity}
            </span>
            <span className="shrink-0 tabular-nums">
              {formatCurrency(item.unit_price * item.quantity)}
            </span>
          </li>
        ))}
      </ul>
      {order.shipment && (
        <p className="mt-2 rounded-lg bg-slate-50 px-2 py-1.5 text-[11px] text-slate-500">
          {order.shipment.carrier} · {order.shipment.tracking_no} ·{" "}
          {order.shipment.status}
        </p>
      )}
      <Link
        href={`/orders/${order.id}`}
        className="mt-2 inline-block text-[11px] font-medium text-indigo-600 hover:underline"
      >
        查看订单详情 →
      </Link>
    </div>
  );
}

function PolicyFinding({ finding }: { finding: Finding }) {
  const content = String(finding.data.content ?? finding.data.snippet ?? "");
  return (
    <div className="rounded-xl border border-amber-100 bg-amber-50/60 p-3">
      <p className="flex items-center gap-1.5 text-sm font-semibold text-amber-900">
        <ScrollText className="h-4 w-4" />
        {finding.title}
      </p>
      <p className="mt-1 text-xs leading-5 text-amber-800/80">{content}</p>
    </div>
  );
}

const METRIC_LABELS: Record<string, string> = {
  gmv: "GMV",
  orders: "订单数",
  avg_order_value: "客单价",
  refund_rate: "退款率",
  refund_tickets: "退款工单",
  days: "统计天数",
};

function metricValue(key: string, value: unknown): string {
  if (key === "refund_rate" && typeof value === "number") {
    return `${(value * 100).toFixed(1)}%`;
  }
  if (typeof value === "number" && ["gmv", "avg_order_value"].includes(key)) {
    return formatCurrency(value);
  }
  return String(value);
}

function MetricFinding({ finding }: { finding: Finding }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-3">
      <p className="mb-2 flex items-center gap-1.5 text-sm font-semibold text-slate-900">
        <BadgeCheck className="h-4 w-4 text-emerald-500" />
        {finding.title}
      </p>
      <dl className="grid grid-cols-2 gap-2">
        {Object.entries(finding.data).map(([key, value]) => (
          <div key={key} className="rounded-lg bg-slate-50 px-2.5 py-2">
            <dt className="text-[10px] uppercase tracking-wide text-slate-400">
              {METRIC_LABELS[key] ?? key}
            </dt>
            <dd className="mt-0.5 text-sm font-semibold tabular-nums text-slate-900">
              {metricValue(key, value)}
            </dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

function ChartFinding({ finding }: { finding: Finding }) {
  const x = Array.isArray(finding.data.x) ? finding.data.x : [];
  const y = Array.isArray(finding.data.y) ? finding.data.y : [];
  const data = x.map((label, index) => ({
    label: String(label),
    value: Number(y[index] ?? 0),
  }));

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-3">
      <p className="mb-3 text-sm font-semibold text-slate-900">{finding.title}</p>
      {finding.data.chart === "line" ? (
        <SimpleLineChart data={data} />
      ) : (
        <SimpleBarChart data={data} />
      )}
    </div>
  );
}

export function FindingRenderer({
  finding,
  compact = true,
}: {
  finding: Finding;
  compact?: boolean;
}) {
  if (finding.type === "product") {
    return <ProductFinding product={asProduct(finding)} compact={compact} />;
  }
  if (finding.type === "order") {
    return <OrderFinding order={asOrder(finding)} />;
  }
  if (finding.type === "policy") {
    return <PolicyFinding finding={finding} />;
  }
  if (finding.type === "metric") {
    return <MetricFinding finding={finding} />;
  }
  if (finding.type === "chart") {
    return <ChartFinding finding={finding} />;
  }
  return (
    <div className={cn("rounded-xl border border-slate-200 p-3 text-xs text-slate-500")}>
      {finding.title}
    </div>
  );
}

export function FindingList({
  findings,
  compact = true,
  className,
}: {
  findings: Finding[];
  compact?: boolean;
  className?: string;
}) {
  if (findings.length === 0) return null;
  return (
    <div className={cn("space-y-2", className)}>
      {findings.map((finding, index) => (
        <FindingRenderer
          key={`${finding.type}-${finding.title}-${index}`}
          finding={finding}
          compact={compact}
        />
      ))}
    </div>
  );
}
