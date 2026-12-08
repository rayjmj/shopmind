"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Loader2, Sparkles } from "lucide-react";

import type { Me } from "@/lib/types";

export default function AuthContinuePage() {
  const router = useRouter();

  useEffect(() => {
    fetch("/api/auth/me")
      .then(async (res) => {
        if (!res.ok) throw new Error("未登录");
        return (await res.json()) as Me;
      })
      .then((me) => {
        if (me.sub === "anonymous") {
          router.replace("/login");
          return;
        }
        router.replace(me.role === "analyst" ? "/ops" : "/");
      })
      .catch(() => router.replace("/login"));
  }, [router]);

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-950">
      <div className="text-center">
        <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-500 text-white">
          <Sparkles className="h-6 w-6" />
        </span>
        <p className="mt-4 flex items-center justify-center gap-2 text-sm text-slate-300">
          <Loader2 className="h-4 w-4 animate-spin" />
          正在按角色进入工作台...
        </p>
      </div>
    </div>
  );
}
