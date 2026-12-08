import Link from "next/link";

import { CategoryIcon } from "@/components/store/product-visual";
import type { Category } from "@/lib/types";

const ICON_BG: Record<string, string> = {
  美妆护肤: "from-rose-100 to-orange-100 text-rose-500",
  数码配件: "from-sky-100 to-cyan-100 text-sky-600",
  家居日用: "from-emerald-100 to-lime-100 text-emerald-600",
  食品饮料: "from-amber-100 to-orange-100 text-amber-600",
  运动户外: "from-cyan-100 to-blue-100 text-cyan-600",
  母婴用品: "from-pink-100 to-rose-100 text-pink-600",
  服饰鞋包: "from-violet-100 to-fuchsia-100 text-violet-600",
};

export function CategoryCarousel({ categories }: { categories: Category[] }) {
  return (
    <div className="flex flex-wrap justify-center gap-4 sm:flex-nowrap sm:justify-between">
      {categories.map((category) => (
        <Link
          key={category.name}
          href={`/products?category=${encodeURIComponent(category.name)}`}
          className="group flex w-20 shrink-0 flex-col items-center gap-2 sm:w-auto sm:flex-1"
        >
          <span
            className={`flex h-20 w-20 items-center justify-center rounded-full bg-gradient-to-br transition duration-200 group-hover:-translate-y-1 group-hover:shadow-lg ${
              ICON_BG[category.name] ?? "from-slate-100 to-slate-200 text-slate-500"
            }`}
          >
            <CategoryIcon category={category.name} className="h-8 w-8" />
          </span>
          <span className="text-center text-xs font-medium text-slate-600 group-hover:text-indigo-600">
            {category.name}
          </span>
          <span className="-mt-1 text-[10px] text-slate-400">{category.count} 件</span>
        </Link>
      ))}
    </div>
  );
}
