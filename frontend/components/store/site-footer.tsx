import Link from "next/link";
import { Sparkles } from "lucide-react";

export function SiteFooter() {
  return (
    <footer className="mt-16 border-t border-slate-200 bg-white">
      <div className="mx-auto grid max-w-7xl gap-8 px-4 py-10 sm:grid-cols-2 lg:grid-cols-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 text-white">
              <Sparkles className="h-4 w-4" />
            </span>
            <span className="font-bold text-slate-900">ShopMind</span>
          </div>
          <p className="mt-3 max-w-xs text-xs leading-5 text-slate-500">
            售前推荐、售后客服、经营问数，一个入口完成。当前为多 Agent 面试演示项目。
          </p>
        </div>
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
            商城
          </p>
          <div className="mt-3 space-y-2 text-xs text-slate-500">
            <Link href="/products" className="block hover:text-indigo-600">
              全部商品
            </Link>
            <Link href="/products?sort=popular" className="block hover:text-indigo-600">
              热销榜单
            </Link>
            <Link href="/orders" className="block hover:text-indigo-600">
              我的订单
            </Link>
          </div>
        </div>
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
            智能服务
          </p>
          <div className="mt-3 space-y-2 text-xs text-slate-500">
            <p>AI 导购 · 商品推荐</p>
            <p>智能客服 · 订单售后</p>
            <p>经营问数 · 数据分析</p>
          </div>
        </div>
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
            技术栈
          </p>
          <div className="mt-3 flex flex-wrap gap-1.5 text-[10px] text-slate-500">
            {["Next.js", "FastAPI", "LangGraph", "PostgreSQL", "Redis", "Milvus"].map(
              (item) => (
                <span key={item} className="rounded-full bg-slate-100 px-2 py-1">
                  {item}
                </span>
              ),
            )}
          </div>
        </div>
      </div>
      <div className="border-t border-slate-100 py-4 text-center text-[11px] text-slate-400">
        © {new Date().getFullYear()} ShopMind · 演示数据不产生真实交易
      </div>
    </footer>
  );
}
