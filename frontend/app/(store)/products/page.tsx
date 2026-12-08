import type { Metadata } from "next";
import Link from "next/link";

import { ProductCard } from "@/components/store/product-card";
import { ProductFilters } from "@/components/store/product-filters";
import { getCategories, getProducts } from "@/lib/server-api";

export const metadata: Metadata = {
  title: "全部商品",
};

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

function first(value: string | string[] | undefined): string {
  if (Array.isArray(value)) return value[0] ?? "";
  return value ?? "";
}

function positiveInt(value: string, fallback: number): number {
  const parsed = Number.parseInt(value, 10);
  return Number.isFinite(parsed) && parsed > 0 ? parsed : fallback;
}

function pageHref(
  base: Record<string, string>,
  page: number,
): string {
  const params = new URLSearchParams(base);
  params.set("page", String(page));
  return `/products?${params.toString()}`;
}

export default async function ProductsPage({
  searchParams,
}: {
  searchParams: SearchParams;
}) {
  const params = await searchParams;
  const q = first(params.q).trim();
  const category = first(params.category);
  const skinType = first(params.skin_type);
  const maxPriceRaw = first(params.max_price);
  const sort = first(params.sort) || "new";
  const page = positiveInt(first(params.page), 1);

  const query = new URLSearchParams({ page: String(page), page_size: "12", sort });
  if (q) query.set("q", q);
  if (category) query.set("category", category);
  if (skinType) query.set("skin_type", skinType);
  if (maxPriceRaw) query.set("max_price", maxPriceRaw);

  const [data, categories] = await Promise.all([
    getProducts(query),
    getCategories(),
  ]);

  const items = data?.items ?? [];
  const total = data?.total ?? 0;
  const pageSize = data?.page_size ?? 12;
  const totalPages = Math.max(Math.ceil(total / pageSize), 1);
  const baseParams: Record<string, string> = { sort };
  if (q) baseParams.q = q;
  if (category) baseParams.category = category;
  if (skinType) baseParams.skin_type = skinType;
  if (maxPriceRaw) baseParams.max_price = maxPriceRaw;

  return (
    <div className="mx-auto max-w-7xl px-4 py-8">
      <nav className="mb-4 text-xs text-slate-400">
        <Link href="/" className="hover:text-indigo-600">
          首页
        </Link>
        <span className="mx-1.5">/</span>
        <span className="text-slate-600">全部商品</span>
      </nav>

      <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            {category || "全部商品"}
          </h1>
          <p className="mt-1 text-xs text-slate-500">
            {q ? `“${q}” 的搜索结果 · ` : ""}
            共 {total} 件商品
          </p>
        </div>
        <p className="rounded-full bg-white px-3 py-1.5 text-[11px] text-slate-500 shadow-sm">
          AI 导购可帮你按预算和肤质筛选
        </p>
      </div>

      <div className="grid gap-5 lg:grid-cols-[240px_1fr]">
        <aside className="lg:sticky lg:top-32 lg:self-start">
          <ProductFilters
            categories={categories ?? []}
            q={q}
            category={category}
            skinType={skinType}
            maxPrice={maxPriceRaw}
            sort={sort}
          />
        </aside>

        <section>
          {items.length > 0 ? (
            <>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4 xl:grid-cols-4">
                {items.map((product) => (
                  <ProductCard key={product.id} product={product} />
                ))}
              </div>

              {totalPages > 1 && (
                <div className="mt-8 flex items-center justify-center gap-2">
                  {page > 1 && (
                    <Link
                      href={pageHref(baseParams, page - 1)}
                      className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-600 hover:border-indigo-200 hover:text-indigo-600"
                    >
                      上一页
                    </Link>
                  )}
                  <span className="rounded-lg bg-indigo-600 px-3 py-2 text-xs font-medium text-white">
                    {page} / {totalPages}
                  </span>
                  {page < totalPages && (
                    <Link
                      href={pageHref(baseParams, page + 1)}
                      className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-600 hover:border-indigo-200 hover:text-indigo-600"
                    >
                      下一页
                    </Link>
                  )}
                </div>
              )}
            </>
          ) : (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center">
              <p className="text-sm font-medium text-slate-700">
                没有找到符合条件的商品
              </p>
              <p className="mt-1 text-xs text-slate-500">
                可以放宽预算、换一个关键词，或直接让 AI 导购帮你找。
              </p>
              <Link
                href="/products"
                className="mt-4 inline-block rounded-full bg-indigo-600 px-4 py-2 text-xs font-medium text-white hover:bg-indigo-700"
              >
                清空筛选
              </Link>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
