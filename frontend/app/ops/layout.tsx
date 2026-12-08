import type { Metadata } from "next";
import Link from "next/link";
import {
  BarChart3,
  Bot,
  ExternalLink,
  GitBranch,
  LayoutDashboard,
  LogIn,
  ShoppingBag,
  Sparkles,
} from "lucide-react";

import { serverFetch } from "@/lib/server-api";
import type { Me } from "@/lib/types";

export const metadata: Metadata = {
  title: "运营智能问数",
};

const NAV = [
  { href: "/ops", label: "智能问数", icon: Bot, active: true },
  { href: "/ops", label: "经营概览", icon: LayoutDashboard, active: false },
  { href: "/ops", label: "订单查询", icon: ShoppingBag, active: false },
];

export default async function OpsLayout({ children }: { children: React.ReactNode }) {
  const me = await serverFetch<Me>("/auth/me");

  if (!me || me.role !== "analyst") {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-950 px-4">
        <div className="w-full max-w-md rounded-3xl border border-white/10 bg-white/5 p-8 text-center backdrop-blur">
          <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-500/20 text-indigo-300">
            <LayoutDashboard className="h-6 w-6" />
          </span>
          <h1 className="mt-4 text-xl font-bold text-white">运营台需要分析师账号</h1>
          <p className="mt-2 text-sm leading-6 text-slate-400">
            请使用 Keycloak 演示账号 analyst / analyst 登录；普通消费者账号只能访问商城。
          </p>
          <div className="mt-6 flex flex-col gap-2 sm:flex-row sm:justify-center">
            <Link
              href="/login"
              className="inline-flex items-center justify-center gap-1.5 rounded-full bg-indigo-500 px-4 py-2.5 text-sm font-medium text-white hover:bg-indigo-400"
            >
              <LogIn className="h-4 w-4" />
              去登录
            </Link>
            <Link
              href="/"
              className="inline-flex items-center justify-center gap-1.5 rounded-full border border-white/15 px-4 py-2.5 text-sm font-medium text-slate-200 hover:bg-white/10"
            >
              返回商城
            </Link>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-100 lg:flex">
      <aside className="hidden w-60 shrink-0 flex-col bg-slate-950 px-4 py-5 text-slate-300 lg:flex">
        <Link href="/" className="flex items-center gap-2 px-1">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-500 text-white">
            <Sparkles className="h-4 w-4" />
          </span>
          <div>
            <p className="text-sm font-bold text-white">ShopMind</p>
            <p className="text-[10px] text-slate-500">Operations Console</p>
          </div>
        </Link>

        <nav className="mt-8 space-y-1">
          {NAV.map((item) => {
            const Icon = item.icon;
            const className = `flex items-center gap-2.5 rounded-xl px-3 py-2.5 text-xs ${
              item.active
                ? "bg-indigo-500/15 font-medium text-indigo-300"
                : "text-slate-500"
            }`;
            if (!item.active) {
              return (
                <span key={item.label} className={className} aria-disabled="true">
                  <Icon className="h-4 w-4" />
                  {item.label}
                  <span className="ml-auto rounded bg-white/5 px-1.5 py-0.5 text-[9px] text-slate-600">
                    soon
                  </span>
                </span>
              );
            }
            return (
              <Link key={item.label} href={item.href} className={className}>
                <Icon className="h-4 w-4" />
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="mt-8 rounded-2xl border border-white/10 bg-white/5 p-3">
          <p className="flex items-center gap-1.5 text-[10px] font-medium text-indigo-300">
            <GitBranch className="h-3.5 w-3.5" />
            Agent 管线
          </p>
          <ol className="mt-2 space-y-1.5 text-[10px] text-slate-500">
            <li>1. 意图识别</li>
            <li>2. Analyst 子图</li>
            <li>3. 受限指标查询</li>
            <li>4. 图表 + 口径引用</li>
          </ol>
        </div>

        <div className="mt-auto border-t border-white/10 pt-4">
          <p className="truncate text-xs font-medium text-slate-200">{me.name}</p>
          <p className="mt-0.5 text-[10px] text-slate-500">
            {me.role} · {me.customer_id ?? "no-customer"}
          </p>
          <Link
            href="/"
            className="mt-3 flex items-center gap-1.5 text-[11px] text-slate-500 hover:text-indigo-300"
          >
            <ExternalLink className="h-3.5 w-3.5" />
            返回商城
          </Link>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 sm:px-6">
          <div>
            <p className="text-[10px] font-semibold uppercase tracking-[0.18em] text-indigo-500">
              Operations
            </p>
            <h1 className="text-lg font-bold text-slate-900">经营问数工作台</h1>
          </div>
          <div className="flex items-center gap-3">
            <span className="hidden rounded-full bg-slate-100 px-2.5 py-1 text-[10px] text-slate-500 sm:block">
              数据实时查询
            </span>
            <span className="flex items-center gap-1.5 text-xs text-slate-600">
              <span className="flex h-7 w-7 items-center justify-center rounded-full bg-indigo-50 text-indigo-600">
                <BarChart3 className="h-3.5 w-3.5" />
              </span>
              {me.name}
            </span>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6">{children}</main>
      </div>
    </div>
  );
}
