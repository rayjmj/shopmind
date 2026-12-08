"use client";

import Link from "next/link";
import { AlertTriangle } from "lucide-react";

export default function GlobalError({
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4">
      <div className="text-center">
        <AlertTriangle className="mx-auto h-10 w-10 text-amber-500" />
        <h1 className="mt-4 text-xl font-bold text-slate-900">页面加载失败</h1>
        <p className="mt-2 text-sm text-slate-500">
          请确认后端已启动，然后重试。
        </p>
        <div className="mt-5 flex justify-center gap-2">
          <button
            type="button"
            onClick={reset}
            className="rounded-full bg-indigo-600 px-4 py-2 text-xs font-medium text-white hover:bg-indigo-700"
          >
            重试
          </button>
          <Link
            href="/"
            className="rounded-full border border-slate-200 px-4 py-2 text-xs font-medium text-slate-600 hover:border-indigo-200 hover:text-indigo-600"
          >
            返回首页
          </Link>
        </div>
      </div>
    </div>
  );
}
