import Link from "next/link";
import { PackageSearch } from "lucide-react";

export default function NotFound() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4">
      <div className="text-center">
        <PackageSearch className="mx-auto h-10 w-10 text-slate-300" />
        <h1 className="mt-4 text-xl font-bold text-slate-900">没有找到这个页面</h1>
        <p className="mt-2 text-sm text-slate-500">
          商品可能已下架，或者链接不正确。
        </p>
        <Link
          href="/products"
          className="mt-5 inline-block rounded-full bg-indigo-600 px-4 py-2 text-xs font-medium text-white hover:bg-indigo-700"
        >
          去逛逛商品
        </Link>
      </div>
    </div>
  );
}
