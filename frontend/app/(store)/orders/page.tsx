import type { Metadata } from "next";
import Link from "next/link";
import { LogIn, PackageSearch } from "lucide-react";

import { OrderCard } from "@/components/store/order-card";
import { getOrders } from "@/lib/server-api";

export const metadata: Metadata = {
  title: "我的订单",
};

export default async function OrdersPage() {
  const orders = await getOrders();

  return (
    <div className="mx-auto max-w-4xl px-4 py-8">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-slate-900">我的订单</h1>
        <p className="mt-1 text-xs text-slate-500">
          订单数据按登录客户隔离；也可以直接问 AI 客服“我的订单到哪了”。
        </p>
      </div>

      {orders === null ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center">
          <LogIn className="mx-auto h-8 w-8 text-slate-300" />
          <p className="mt-3 text-sm font-medium text-slate-700">
            登录后查看你的订单
          </p>
          <p className="mt-1 text-xs text-slate-500">
            演示账号：demo / demo，对应客户 u001
          </p>
          <Link
            href="/login"
            className="mt-4 inline-block rounded-full bg-indigo-600 px-4 py-2 text-xs font-medium text-white hover:bg-indigo-700"
          >
            去登录
          </Link>
        </div>
      ) : orders.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center">
          <PackageSearch className="mx-auto h-8 w-8 text-slate-300" />
          <p className="mt-3 text-sm font-medium text-slate-700">还没有订单</p>
          <Link
            href="/products"
            className="mt-4 inline-block rounded-full bg-indigo-600 px-4 py-2 text-xs font-medium text-white hover:bg-indigo-700"
          >
            去逛逛
          </Link>
        </div>
      ) : (
        <div className="space-y-3">
          {orders.map((order) => (
            <OrderCard key={order.id} order={order} />
          ))}
        </div>
      )}
    </div>
  );
}
