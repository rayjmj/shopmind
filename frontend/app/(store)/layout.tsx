import type { ReactNode } from "react";

import { SiteFooter } from "@/components/store/site-footer";
import { SiteHeader } from "@/components/store/site-header";
import { SupportProvider } from "@/components/support/support-provider";
import { getCategories } from "@/lib/server-api";

const FALLBACK_CATEGORIES = [
  { name: "美妆护肤", count: 0 },
  { name: "数码", count: 0 },
  { name: "家居", count: 0 },
  { name: "服饰", count: 0 },
];

export default async function StoreLayout({ children }: { children: ReactNode }) {
  const categories = (await getCategories()) ?? FALLBACK_CATEGORIES;

  return (
    <SupportProvider>
      <div className="flex min-h-screen flex-col bg-slate-50">
        <SiteHeader categories={categories} />
        <main className="flex-1">{children}</main>
        <SiteFooter />
      </div>
    </SupportProvider>
  );
}
