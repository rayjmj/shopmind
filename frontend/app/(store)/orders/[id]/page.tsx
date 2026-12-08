import type { Metadata } from "next";
import Link from "next/link";
import {
  ArrowLeft,
  CheckCircle2,
  MapPin,
  MessageCircle,
  Package,
  Truck,
} from "lucide-react";

import { AskAgentButton } from "@/components/store/ask-agent-button";
import { formatCurrency, formatDate, orderStatusLabel } from "@/lib/format";
import { getOrder } from "@/lib/server-api";

type Params = Promise<{ id: string }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { id } = await params;
  return { title: `订单 ${id}` };
}

export default async function OrderDetailPage({ params }: { params: Params }) {
  const { id } = await params;
  const order = await getOrder(id);

  if (!order) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-16 text-center">
        <Package className="mx-auto h-10 w-10 text-slate-300" />
        <h1 className="mt-4 text-xl font-bold text-slate-900">
          订单不存在或不属于当前账号
        </h1>
        <p className="mt-2 text-sm text-slate-500">
          请先登录演示客户账号 demo / demo，再查看订单。
        </p>
        <div className="mt-5 flex justify-center gap-2">
          <Link
            href="/login"
            className="rounded-full bg-indigo-600 px-4 py-2 text-xs font-medium text-white hover:bg-indigo-700"
          >
            去登录
          </Link>
          <Link
            href="/orders"
            className="rounded-full border border-slate-200 px-4 py-2 text-xs font-medium text-slate-600 hover:border-indigo-200 hover:text-indigo-600"
          >
            返回订单列表
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl px-4 py-8">
      <Link
        href="/orders"
        className="inline-flex items-center gap-1 text-xs text-slate-500 hover:text-indigo-600"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        返回订单列表
      </Link>

      <div className="mt-4 grid gap-5 lg:grid-cols-[1fr_320px]">
        <div className="space-y-5">
          <section className="rounded-2xl border border-slate-200 bg-white p-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <p className="text-xs text-slate-400">订单号</p>
                <h1 className="mt-1 text-xl font-bold text-slate-900">{order.id}</h1>
                <p className="mt-1 text-xs text-slate-500">
                  下单时间：{formatDate(order.created_at)}
                </p>
              </div>
              <span className="rounded-full bg-indigo-50 px-3 py-1.5 text-xs font-medium text-indigo-600">
                {orderStatusLabel(order.status)}
              </span>
            </div>

            <div className="mt-5 divide-y divide-slate-100">
              {order.items.map((item) => (
                <div
                  key={`${order.id}-${item.product_id}`}
                  className="flex items-center justify-between gap-4 py-3 text-sm"
                >
                  <div className="min-w-0">
                    <p className="truncate font-medium text-slate-800">
                      {item.title ?? item.product_id}
                    </p>
                    <p className="mt-0.5 text-[11px] text-slate-400">
                      单价 {formatCurrency(item.unit_price)} × {item.quantity}
                    </p>
                  </div>
                  <span className="shrink-0 font-semibold tabular-nums text-slate-900">
                    {formatCurrency(item.unit_price * item.quantity)}
                  </span>
                </div>
              ))}
            </div>

            <div className="mt-3 flex justify-end border-t border-slate-100 pt-4 text-sm">
              <span className="text-slate-500">订单合计</span>
              <span className="ml-3 text-lg font-bold text-slate-900">
                {formatCurrency(order.total_amount)}
              </span>
            </div>
          </section>

          <section className="rounded-2xl border border-slate-200 bg-white p-5">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <Truck className="h-4 w-4 text-indigo-500" />
              物流信息
            </h2>
            {order.shipment ? (
              <div className="mt-4">
                <div className="rounded-xl bg-slate-50 p-3 text-xs text-slate-600">
                  <p>
                    {order.shipment.carrier} · {order.shipment.tracking_no}
                  </p>
                  <p className="mt-1 text-slate-400">
                    最新状态：{order.shipment.status}
                  </p>
                </div>
                <div className="mt-4 space-y-3">
                  {[
                    ["已下单", true],
                    ["已发货", order.status !== "paid" && order.status !== "pending"],
                    ["运输中", order.status === "shipped" || order.status === "delivered"],
                    ["已签收", order.status === "delivered"],
                  ].map(([label, done]) => (
                    <div key={String(label)} className="flex items-center gap-2 text-xs">
                      <CheckCircle2
                        className={`h-4 w-4 ${
                          done ? "text-emerald-500" : "text-slate-200"
                        }`}
                      />
                      <span className={done ? "text-slate-700" : "text-slate-400"}>
                        {label}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <p className="mt-3 text-xs text-slate-500">商家正在备货，暂无物流单号。</p>
            )}
          </section>
        </div>

        <aside className="space-y-4">
          <section className="rounded-2xl border border-slate-200 bg-white p-4">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <MapPin className="h-4 w-4 text-indigo-500" />
              收货信息
            </h2>
            <p className="mt-3 text-xs text-slate-600">张三 · 138****8888</p>
            <p className="mt-1 text-xs leading-5 text-slate-400">
              上海市浦东新区世纪大道 100 号（演示地址，已脱敏）
            </p>
          </section>

          <section className="rounded-2xl bg-indigo-50 p-4">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-indigo-900">
              <MessageCircle className="h-4 w-4" />
              需要帮助？
            </h2>
            <p className="mt-2 text-[11px] leading-5 text-indigo-700">
              让 AI 客服带着这笔订单的上下文，帮你查物流、申请售后或转人工。
            </p>
            <AskAgentButton
              context={{
                page: "order",
                order_id: order.id,
                orderTitle: `订单 ${order.id}`,
              }}
              label="问客服：这笔订单"
              className="mt-3 w-full"
            />
          </section>
        </aside>
      </div>
    </div>
  );
}
