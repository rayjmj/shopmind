import Link from "next/link";
import {
  ArrowRight,
  BarChart3,
  Headphones,
  ShieldCheck,
  ShoppingBag,
  Sparkles,
} from "lucide-react";

import { AskAgentButton } from "@/components/store/ask-agent-button";
import { CategoryCarousel } from "@/components/store/category-carousel";
import { ProductCard } from "@/components/store/product-card";
import { getCategories, getProducts } from "@/lib/server-api";

const AGENTS = [
  {
    icon: ShoppingBag,
    title: "售前导购",
    description: "把“油皮、200 元以内”翻译成可解释的商品筛选与对比。",
    color: "bg-indigo-50 text-indigo-600",
  },
  {
    icon: Headphones,
    title: "售后客服",
    description: "查订单、看物流、读政策，敏感动作先审批再执行。",
    color: "bg-emerald-50 text-emerald-600",
  },
  {
    icon: BarChart3,
    title: "经营问数",
    description: "在受限指标集上回答 GMV、退款率与品类排名。",
    color: "bg-amber-50 text-amber-600",
  },
];

export default async function StoreHome() {
  const [categories, newProducts, popularProducts] = await Promise.all([
    getCategories(),
    getProducts(new URLSearchParams({ sort: "new", page_size: "8" })),
    getProducts(new URLSearchParams({ sort: "popular", page_size: "4" })),
  ]);

  const categoryList = categories ?? [];
  const newItems = newProducts?.items ?? [];
  const popularItems = popularProducts?.items ?? [];

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:py-10">
      <section className="relative overflow-hidden rounded-[2rem] border border-indigo-100 bg-gradient-to-br from-indigo-600 via-indigo-600 to-violet-600 px-6 py-10 text-white shadow-2xl shadow-indigo-200 sm:px-10 sm:py-14">
        <div className="absolute -right-20 -top-20 h-64 w-64 rounded-full bg-white/10" />
        <div className="absolute -bottom-28 left-1/3 h-72 w-72 rounded-full bg-white/5" />
        <div className="relative grid items-center gap-10 lg:grid-cols-[1.15fr_0.85fr]">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-1 text-[11px] font-medium text-indigo-50">
              <Sparkles className="h-3.5 w-3.5" />
              Multi-Agent Commerce Demo
            </span>
            <h1 className="mt-5 max-w-2xl text-3xl font-bold leading-tight tracking-tight sm:text-5xl">
              把选品、售后和经营分析，
              <br className="hidden sm:block" />
              交给一个智能入口
            </h1>
            <p className="mt-4 max-w-xl text-sm leading-7 text-indigo-100 sm:text-base">
              ShopMind 用 Supervisor 协调三个子 Agent：导购负责推荐，客服负责订单与售后，
              分析师在受限指标集上回答经营问题。每一次回答都带引用和结构化结果。
            </p>
            <div className="mt-7 flex flex-wrap items-center gap-3">
              <AskAgentButton
                context={{ page: "home" }}
                label="开始咨询 AI 导购"
                variant="light"
              />
              <Link
                href="/products"
                className="inline-flex items-center gap-1.5 rounded-full border border-white/25 px-4 py-2.5 text-sm font-medium text-white transition hover:bg-white/10"
              >
                浏览全部商品
                <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
            <p className="mt-4 flex items-center gap-1.5 text-[11px] text-indigo-200">
              <ShieldCheck className="h-3.5 w-3.5" />
              演示环境：不会产生真实支付、退款或物流操作
            </p>
          </div>

          <div className="grid gap-2.5">
            {AGENTS.map((agent) => {
              const Icon = agent.icon;
              return (
                <div
                  key={agent.title}
                  className="flex items-start gap-3 rounded-2xl border border-white/15 bg-white/10 p-3.5 backdrop-blur"
                >
                  <span
                    className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${agent.color}`}
                  >
                    <Icon className="h-4 w-4" />
                  </span>
                  <div>
                    <p className="text-sm font-semibold">{agent.title}</p>
                    <p className="mt-0.5 text-[11px] leading-5 text-indigo-100">
                      {agent.description}
                    </p>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      <section className="mt-10 rounded-3xl border border-slate-200 bg-white p-5 sm:p-6">
        <div className="mb-5 flex items-end justify-between">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-indigo-500">
              Browse by category
            </p>
            <h2 className="mt-1 text-xl font-bold text-slate-900">按分类逛一逛</h2>
          </div>
          <Link
            href="/products"
            className="text-xs text-slate-500 hover:text-indigo-600"
          >
            查看全部 →
          </Link>
        </div>
        <CategoryCarousel categories={categoryList} />
      </section>

      <section className="mt-12">
        <div className="mb-4 flex items-end justify-between">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-indigo-500">
              New arrivals
            </p>
            <h2 className="mt-1 text-xl font-bold text-slate-900">为你上新</h2>
          </div>
          <Link
            href="/products"
            className="text-xs text-slate-500 hover:text-indigo-600"
          >
            查看全部 →
          </Link>
        </div>
        {newItems.length > 0 ? (
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4 lg:grid-cols-4">
            {newItems.map((product) => (
              <ProductCard key={product.id} product={product} />
            ))}
          </div>
        ) : (
          <p className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">
            启动后端后即可加载商品数据：`uv run shopmind serve --reload`
          </p>
        )}
      </section>

      <section className="mt-12 overflow-hidden rounded-3xl bg-slate-900 px-6 py-8 text-white sm:px-10">
        <div className="grid items-center gap-8 lg:grid-cols-[1fr_1.1fr]">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-indigo-300">
              One conversation, three agents
            </p>
            <h2 className="mt-2 text-2xl font-bold">
              一句“耳机坏了要退货，顺便推荐替代品”
            </h2>
            <p className="mt-3 text-sm leading-7 text-slate-300">
              Supervisor 会识别混合意图，把售后交给 Service、把推荐交给 Shopping，
              合并结果后再返回给你。涉及退款的动作会先进入待审批状态。
            </p>
          </div>
          <div className="grid gap-2 sm:grid-cols-3">
            {[
              ["01", "识别意图", "规则优先，LLM 兜底"],
              ["02", "分派 Agent", "Shopping / Service / Analyst"],
              ["03", "合并与审批", "引用、结构化结果、HITL"],
            ].map(([step, title, description]) => (
              <div key={step} className="rounded-2xl bg-white/5 p-3.5">
                <span className="text-[10px] font-bold text-indigo-300">{step}</span>
                <p className="mt-1 text-sm font-semibold">{title}</p>
                <p className="mt-1 text-[11px] leading-5 text-slate-400">
                  {description}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {popularItems.length > 0 && (
        <section className="mt-12">
          <div className="mb-4 flex items-end justify-between">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-indigo-500">
                Best sellers
              </p>
              <h2 className="mt-1 text-xl font-bold text-slate-900">热销推荐</h2>
            </div>
            <Link
              href="/products?sort=popular"
              className="text-xs text-slate-500 hover:text-indigo-600"
            >
              查看全部 →
            </Link>
          </div>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4 lg:grid-cols-4">
            {popularItems.map((product) => (
              <ProductCard key={product.id} product={product} />
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
