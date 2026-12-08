import Link from "next/link";
import { ArrowUpRight, Star } from "lucide-react";

import { ProductVisual } from "@/components/store/product-visual";
import { formatAttr, formatCurrency } from "@/lib/format";
import type { Product } from "@/lib/types";

function tags(attrs: Record<string, unknown>): string[] {
  return Object.entries(attrs)
    .slice(0, 2)
    .map(([key, value]) => `${key} · ${formatAttr(value)}`);
}

export function ProductCard({ product }: { product: Product }) {
  return (
    <article className="group flex h-full flex-col rounded-2xl border border-slate-200 bg-white p-3 transition duration-200 hover:-translate-y-1 hover:border-indigo-200 hover:shadow-xl hover:shadow-indigo-100/60">
      <Link
        href={`/products/${product.id}`}
        className="relative block overflow-hidden rounded-xl"
      >
        <ProductVisual
          category={product.category}
          title={product.title}
          imageUrl={product.image_url}
        />
        <span className="absolute right-2 top-2 rounded-full bg-white/90 px-2 py-1 text-[11px] font-medium text-slate-600 shadow-sm">
          {product.stock > 0 ? `库存 ${product.stock}` : "暂时缺货"}
        </span>
      </Link>

      <div className="flex flex-1 flex-col px-1 pb-1 pt-3">
        <div className="mb-1 flex items-center justify-between gap-2">
          <span className="text-xs font-medium text-indigo-600">
            {product.brand}
          </span>
          <span className="flex items-center gap-0.5 text-[11px] text-amber-500">
            <Star className="h-3 w-3 fill-current" />
            4.8
          </span>
        </div>
        <Link
          href={`/products/${product.id}`}
          className="line-clamp-2 text-sm font-semibold text-slate-900 transition group-hover:text-indigo-700"
        >
          {product.title}
        </Link>
        <p className="mt-1 line-clamp-1 text-xs text-slate-500">
          {tags(product.attrs).join(" · ") || product.category}
        </p>

        <div className="mt-auto flex items-end justify-between gap-2 pt-3">
          <div>
            <span className="text-lg font-bold text-slate-900">
              {formatCurrency(product.price)}
            </span>
            <span className="ml-1 text-xs text-slate-400">起</span>
          </div>
          <Link
            href={`/products/${product.id}`}
            className="flex items-center gap-1 rounded-full bg-slate-100 px-3 py-1.5 text-xs font-medium text-slate-700 transition group-hover:bg-indigo-600 group-hover:text-white"
          >
            查看
            <ArrowUpRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>
    </article>
  );
}
