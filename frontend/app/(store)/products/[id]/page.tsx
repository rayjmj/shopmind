import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import {
  Check,
  ChevronRight,
  PackageCheck,
  ShieldCheck,
  Sparkles,
  Truck,
} from "lucide-react";

import { AskAgentButton } from "@/components/store/ask-agent-button";
import { DemoActionButton } from "@/components/store/demo-action-button";
import { ProductCard } from "@/components/store/product-card";
import { ProductVisual } from "@/components/store/product-visual";
import { formatAttr, formatCurrency } from "@/lib/format";
import { getProduct, getProducts } from "@/lib/server-api";
import type { Product } from "@/lib/types";

type Params = Promise<{ id: string }>;

export async function generateMetadata({ params }: { params: Params }): Promise<Metadata> {
  const { id } = await params;
  const product = await getProduct(id);
  if (!product) return { title: "商品不存在" };
  return { title: product.title, description: product.description };
}

export default async function ProductDetailPage({ params }: { params: Params }) {
  const { id } = await params;
  const product = await getProduct(id);
  if (!product) notFound();

  const related = await getProducts(
    new URLSearchParams({
      category: product.category,
      page_size: "4",
      sort: "popular",
    }),
  );
  const relatedItems =
    related?.items.filter((item: Product) => item.id !== product.id).slice(0, 3) ??
    [];

  return (
    <div className="mx-auto max-w-7xl px-4 py-8">
      <nav className="mb-5 flex items-center gap-1 text-xs text-slate-400">
        <Link href="/" className="hover:text-indigo-600">
          首页
        </Link>
        <ChevronRight className="h-3 w-3" />
        <Link
          href={`/products?category=${encodeURIComponent(product.category)}`}
          className="hover:text-indigo-600"
        >
          {product.category}
        </Link>
        <ChevronRight className="h-3 w-3" />
        <span className="truncate text-slate-600">{product.title}</span>
      </nav>

      <div className="grid gap-8 rounded-3xl border border-slate-200 bg-white p-4 sm:p-6 lg:grid-cols-2">
        <div>
          <ProductVisual
            category={product.category}
            title={product.title}
            imageUrl={product.image_url}
            className="rounded-2xl"
          />
          <div className="mt-3 grid grid-cols-3 gap-2">
            {["正品保障", "7 天售后", "顺丰发货"].map((item) => (
              <div
                key={item}
                className="rounded-xl bg-slate-50 px-2 py-2 text-center text-[10px] text-slate-500"
              >
                {item}
              </div>
            ))}
          </div>
        </div>

        <div className="flex flex-col">
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="text-xs font-medium text-indigo-600">{product.brand}</p>
              <h1 className="mt-1 text-2xl font-bold leading-tight text-slate-900 sm:text-3xl">
                {product.title}
              </h1>
            </div>
            <span className="shrink-0 rounded-full bg-slate-100 px-2.5 py-1 text-[11px] text-slate-500">
              {product.id}
            </span>
          </div>

          <div className="mt-4 flex items-end gap-2">
            <span className="text-3xl font-bold text-slate-900">
              {formatCurrency(product.price)}
            </span>
            <span className="pb-1 text-xs text-slate-400">含税价</span>
          </div>

          <div className="mt-3 flex flex-wrap items-center gap-2 text-[11px]">
            <span className="flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-1 text-emerald-600">
              <PackageCheck className="h-3.5 w-3.5" />
              {product.stock > 0 ? `现货 · 库存 ${product.stock}` : "暂时缺货"}
            </span>
            <span className="flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1 text-slate-500">
              <Truck className="h-3.5 w-3.5" />
              预计 48 小时内发货
            </span>
          </div>

          <p className="mt-5 text-sm leading-7 text-slate-600">{product.description}</p>

          <div className="mt-5">
            <p className="mb-2 text-xs font-semibold text-slate-500">商品属性</p>
            <div className="flex flex-wrap gap-2">
              {Object.entries(product.attrs).map(([key, value]) => (
                <span
                  key={key}
                  className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-[11px] text-slate-600"
                >
                  {key}：{formatAttr(value)}
                </span>
              ))}
            </div>
          </div>

          <div className="mt-6 grid gap-2 sm:grid-cols-2">
            <AskAgentButton
              context={{
                page: "product",
                product_id: product.id,
                productTitle: product.title,
              }}
              label="问 AI 导购：这款适合我吗"
              className="w-full py-3"
            />
            <DemoActionButton
              className="w-full rounded-full border border-slate-200 px-4 py-3 text-sm font-medium text-slate-700 transition hover:border-indigo-200 hover:bg-indigo-50 hover:text-indigo-700"
              message="购物车是演示入口，不产生真实交易。"
            >
              加入购物车（演示）
            </DemoActionButton>
          </div>

          <div className="mt-5 grid gap-2 rounded-2xl bg-slate-50 p-3 text-[11px] text-slate-500 sm:grid-cols-3">
            <span className="flex items-center gap-1.5">
              <ShieldCheck className="h-3.5 w-3.5 text-emerald-500" />
              正品保障
            </span>
            <span className="flex items-center gap-1.5">
              <Check className="h-3.5 w-3.5 text-emerald-500" />
              支持 7 天售后
            </span>
            <span className="flex items-center gap-1.5">
              <Sparkles className="h-3.5 w-3.5 text-indigo-500" />
              AI 导购可对比
            </span>
          </div>
        </div>
      </div>

      {relatedItems.length > 0 && (
        <section className="mt-10">
          <div className="mb-4 flex items-end justify-between">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-indigo-500">
                You may also like
              </p>
              <h2 className="mt-1 text-xl font-bold text-slate-900">同类商品</h2>
            </div>
            <Link
              href={`/products?category=${encodeURIComponent(product.category)}`}
              className="text-xs text-slate-500 hover:text-indigo-600"
            >
              查看全部 →
            </Link>
          </div>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4">
            {relatedItems.map((item) => (
              <ProductCard key={item.id} product={item} />
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
