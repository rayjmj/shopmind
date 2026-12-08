import Link from "next/link";
import { SlidersHorizontal } from "lucide-react";

import type { Category } from "@/lib/types";

const SKIN_TYPES = ["油皮", "干皮", "敏感肌", "混合", "痘肌"];

export function ProductFilters({
  categories,
  q,
  category,
  skinType,
  maxPrice,
  sort,
}: {
  categories: Category[];
  q: string;
  category: string;
  skinType: string;
  maxPrice: string;
  sort: string;
}) {
  return (
    <form
      action="/products"
      className="space-y-5 rounded-2xl border border-slate-200 bg-white p-4"
    >
      <div className="flex items-center justify-between">
        <p className="flex items-center gap-1.5 text-sm font-semibold text-slate-900">
          <SlidersHorizontal className="h-4 w-4 text-indigo-500" />
          筛选
        </p>
        <Link href="/products" className="text-[11px] text-slate-400 hover:text-indigo-600">
          清空
        </Link>
      </div>

      <div>
        <label className="mb-1.5 block text-[11px] font-medium text-slate-500">
          关键词
        </label>
        <input
          name="q"
          defaultValue={q}
          placeholder="洗面奶、键盘..."
          className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs outline-none focus:border-indigo-400 focus:ring-2 focus:ring-indigo-100"
        />
      </div>

      <div>
        <label className="mb-1.5 block text-[11px] font-medium text-slate-500">
          分类
        </label>
        <select
          name="category"
          defaultValue={category}
          className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs outline-none focus:border-indigo-400"
        >
          <option value="">全部分类</option>
          {categories.map((item) => (
            <option key={item.name} value={item.name}>
              {item.name}（{item.count}）
            </option>
          ))}
        </select>
      </div>

      <div>
        <label className="mb-1.5 block text-[11px] font-medium text-slate-500">
          适用肤质
        </label>
        <select
          name="skin_type"
          defaultValue={skinType}
          className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs outline-none focus:border-indigo-400"
        >
          <option value="">不限</option>
          {SKIN_TYPES.map((item) => (
            <option key={item} value={item}>
              {item}
            </option>
          ))}
        </select>
      </div>

      <div>
        <label className="mb-1.5 block text-[11px] font-medium text-slate-500">
          最高价格
        </label>
        <input
          name="max_price"
          type="number"
          min="1"
          defaultValue={maxPrice}
          placeholder="例如 200"
          className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs outline-none focus:border-indigo-400 focus:ring-2 focus:ring-indigo-100"
        />
      </div>

      <div>
        <label className="mb-1.5 block text-[11px] font-medium text-slate-500">
          排序
        </label>
        <select
          name="sort"
          defaultValue={sort}
          className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs outline-none focus:border-indigo-400"
        >
          <option value="new">最新上架</option>
          <option value="popular">库存优先</option>
          <option value="price_asc">价格从低到高</option>
          <option value="price_desc">价格从高到低</option>
        </select>
      </div>

      <button
        type="submit"
        className="w-full rounded-xl bg-indigo-600 px-3 py-2.5 text-xs font-medium text-white transition hover:bg-indigo-700"
      >
        应用筛选
      </button>
    </form>
  );
}
