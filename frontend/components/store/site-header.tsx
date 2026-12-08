"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ChevronDown,
  Heart,
  LayoutDashboard,
  LogOut,
  Search,
  ShoppingCart,
  Sparkles,
  UserRound,
} from "lucide-react";

import { DemoActionButton } from "@/components/store/demo-action-button";
import { useSupport } from "@/components/support/support-context";
import type { Category, Me } from "@/lib/types";

const NAV_LINKS = [
  { href: "/", label: "首页" },
  { href: "/products", label: "全部商品" },
  { href: "/orders", label: "我的订单" },
];

export function SiteHeader({ categories }: { categories: Category[] }) {
  const router = useRouter();
  const { openSupport } = useSupport();
  const [user, setUser] = useState<Me | null>(null);
  const [checked, setChecked] = useState(false);

  useEffect(() => {
    fetch("/api/auth/session")
      .then(async (res) => {
        if (!res.ok) return null;
        const data = (await res.json()) as {
          authenticated: boolean;
          user: Me | null;
        };
        return data.authenticated ? data.user : null;
      })
      .then((data) => setUser(data && data.sub !== "anonymous" ? data : null))
      .catch(() => setUser(null))
      .finally(() => setChecked(true));
  }, []);

  const logout = async () => {
    await fetch("/api/auth/logout", { method: "POST" });
    setUser(null);
    router.refresh();
  };

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-3 px-4 py-3 lg:flex-nowrap lg:gap-5">
        <Link href="/" className="flex shrink-0 items-center gap-2">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-md shadow-indigo-600/25">
            <Sparkles className="h-5 w-5" />
          </span>
          <span className="text-lg font-bold tracking-tight text-slate-900">
            ShopMind
          </span>
        </Link>

        <details className="group relative hidden shrink-0 lg:block">
          <summary className="flex cursor-pointer list-none items-center gap-2 rounded-full border border-slate-200 px-3 py-2 text-xs font-medium text-slate-600 transition hover:border-indigo-200 hover:text-indigo-600">
            全部分类
            <ChevronDown className="h-3.5 w-3.5 transition group-open:rotate-180" />
          </summary>
          <div className="absolute left-0 top-full z-40 mt-2 w-44 rounded-xl border border-slate-200 bg-white p-1.5 shadow-xl">
            {categories.map((category) => (
              <Link
                key={category.name}
                href={`/products?category=${encodeURIComponent(category.name)}`}
                className="flex items-center justify-between rounded-lg px-2.5 py-2 text-xs text-slate-600 hover:bg-indigo-50 hover:text-indigo-700"
              >
                {category.name}
                <span className="text-[10px] text-slate-400">{category.count}</span>
              </Link>
            ))}
          </div>
        </details>

        <form action="/products" className="order-last w-full lg:order-none lg:flex-1">
          <label className="flex items-center gap-2 rounded-full border border-slate-200 bg-slate-50 px-4 py-2.5 transition focus-within:border-indigo-300 focus-within:bg-white focus-within:ring-2 focus-within:ring-indigo-100">
            <Search className="h-4 w-4 shrink-0 text-slate-400" />
            <input
              name="q"
              placeholder="搜索商品、品牌或需求，例如：油皮洗面奶"
              className="w-full bg-transparent text-sm text-slate-700 outline-none placeholder:text-slate-400"
            />
          </label>
        </form>

        <div className="ml-auto flex items-center gap-2">
          {!checked ? (
            <span className="h-9 w-20 animate-pulse rounded-full bg-slate-100" />
          ) : user ? (
            <details className="group relative">
              <summary className="flex cursor-pointer list-none items-center gap-2 rounded-full border border-slate-200 px-2.5 py-1.5 text-xs text-slate-600 hover:border-indigo-200">
                <span className="flex h-7 w-7 items-center justify-center rounded-full bg-indigo-50 text-indigo-600">
                  <UserRound className="h-4 w-4" />
                </span>
                <span className="hidden max-w-24 truncate sm:block">{user.name}</span>
                <ChevronDown className="h-3.5 w-3.5 text-slate-400 transition group-open:rotate-180" />
              </summary>
              <div className="absolute right-0 top-full z-40 mt-2 w-48 rounded-xl border border-slate-200 bg-white p-1.5 shadow-xl">
                <div className="px-2.5 py-2">
                  <p className="truncate text-xs font-semibold text-slate-900">
                    {user.name}
                  </p>
                  <p className="mt-0.5 text-[10px] text-slate-400">
                    {user.role === "analyst" ? "运营分析师" : "商城会员"}
                    {user.customer_id ? ` · ${user.customer_id}` : ""}
                  </p>
                </div>
                {user.role === "analyst" && (
                  <Link
                    href="/ops"
                    className="flex items-center gap-2 rounded-lg px-2.5 py-2 text-xs text-slate-600 hover:bg-indigo-50 hover:text-indigo-700"
                  >
                    <LayoutDashboard className="h-3.5 w-3.5" />
                    进入运营台
                  </Link>
                )}
                <Link
                  href="/orders"
                  className="flex items-center gap-2 rounded-lg px-2.5 py-2 text-xs text-slate-600 hover:bg-slate-50"
                >
                  <ShoppingCart className="h-3.5 w-3.5" />
                  我的订单
                </Link>
                <button
                  type="button"
                  onClick={() => void logout()}
                  className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-xs text-rose-600 hover:bg-rose-50"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  退出登录
                </button>
              </div>
            </details>
          ) : (
            <Link
              href="/login"
              className="flex items-center gap-1.5 rounded-full border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 transition hover:border-indigo-200 hover:text-indigo-600"
            >
              <UserRound className="h-4 w-4" />
              登录 / 注册
            </Link>
          )}

          <DemoActionButton
            ariaLabel="收藏"
            message="收藏是演示入口，暂未接入账户数据。"
            className="relative rounded-full p-2 text-slate-500 hover:bg-slate-100 hover:text-rose-500"
          >
            <Heart className="h-5 w-5" />
          </DemoActionButton>
          <DemoActionButton
            ariaLabel="购物车"
            message="购物车是演示入口，不产生真实交易。"
            className="relative rounded-full p-2 text-slate-500 hover:bg-slate-100 hover:text-indigo-600"
          >
            <ShoppingCart className="h-5 w-5" />
            <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-indigo-600 px-1 text-[9px] font-bold text-white">
              0
            </span>
          </DemoActionButton>
        </div>
      </div>

      <nav className="mx-auto flex max-w-7xl items-center gap-5 overflow-x-auto px-4 pb-2 text-xs font-medium text-slate-500 no-scrollbar">
        {NAV_LINKS.map((link) => (
          <Link
            key={link.href}
            href={link.href}
            className="shrink-0 py-1.5 transition hover:text-indigo-600"
          >
            {link.label}
          </Link>
        ))}
        <button
          type="button"
          onClick={() => openSupport({ page: "home" })}
          className="shrink-0 py-1.5 text-indigo-600 transition hover:text-indigo-800"
        >
          智能导购
        </button>
        <span className="ml-auto hidden shrink-0 items-center gap-1.5 rounded-full bg-rose-50 px-2.5 py-1 text-[10px] font-semibold text-rose-500 sm:flex">
          多 Agent 协同
          <span className="rounded-full bg-rose-500 px-1.5 py-0.5 text-[9px] text-white">
            LIVE
          </span>
        </span>
      </nav>
    </header>
  );
}
