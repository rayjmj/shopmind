import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, BarChart3, Headphones, ShieldCheck, ShoppingBag, Sparkles } from "lucide-react";

export const metadata: Metadata = {
  title: "登录",
};

const ROLES = [
  {
    title: "消费者",
    description: "浏览商品、问 AI 导购、查订单与售后。",
    account: "demo / demo",
    icon: ShoppingBag,
    tone: "from-indigo-500 to-violet-500",
  },
  {
    title: "运营人员",
    description: "进入经营问数工作台，用自然语言查指标。",
    account: "analyst / analyst",
    icon: BarChart3,
    tone: "from-emerald-500 to-teal-500",
  },
];

export default function LoginPage() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-950 px-4 py-10">
      <div className="w-full max-w-3xl">
        <div className="text-center">
          <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-500 text-white shadow-lg shadow-indigo-500/30">
            <Sparkles className="h-6 w-6" />
          </span>
          <h1 className="mt-4 text-2xl font-bold text-white">登录 ShopMind</h1>
          <p className="mt-2 text-sm text-slate-400">
            Keycloak 统一登录，登录后按角色进入商城或运营台。
          </p>
        </div>

        <div className="mt-8 grid gap-3 sm:grid-cols-2">
          {ROLES.map((role) => {
            const Icon = role.icon;
            return (
              <a
                key={role.title}
                href="/api/auth/login"
                className="group rounded-3xl border border-white/10 bg-white/5 p-5 text-left transition hover:border-indigo-400/40 hover:bg-white/10"
              >
                <span className={`flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br ${role.tone} text-white`}>
                  <Icon className="h-5 w-5" />
                </span>
                <p className="mt-4 text-lg font-semibold text-white">{role.title}</p>
                <p className="mt-1 text-xs leading-5 text-slate-400">{role.description}</p>
                <p className="mt-3 rounded-lg bg-black/20 px-2.5 py-2 font-mono text-[11px] text-slate-300">
                  {role.account}
                </p>
                <span className="mt-4 flex items-center gap-1 text-xs font-medium text-indigo-300 group-hover:text-indigo-200">
                  使用 Keycloak 登录
                  <ArrowRight className="h-3.5 w-3.5 transition group-hover:translate-x-0.5" />
                </span>
              </a>
            );
          })}
        </div>

        <div className="mt-6 rounded-2xl border border-white/10 bg-white/5 p-4 text-xs leading-6 text-slate-400">
          <p className="flex items-center gap-1.5 font-medium text-slate-200">
            <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" />
            演示说明
          </p>
          <p className="mt-1">
            两个入口都跳转到同一个 Keycloak 登录页，角色由账号决定。消费者账号会回到商城，
            分析师账号会自动进入 `/ops`。当前登录页只用于演示，不接真实注册。
          </p>
        </div>

        <div className="mt-6 flex items-center justify-between text-xs text-slate-500">
          <Link href="/" className="inline-flex items-center gap-1.5 hover:text-indigo-300">
            <Headphones className="h-3.5 w-3.5" />
            先逛逛商城
          </Link>
          <span>ShopMind · Multi-Agent Commerce</span>
        </div>
      </div>
    </div>
  );
}
