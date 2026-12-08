"use client";

import { useState, type ReactNode } from "react";

import {
  SupportContext,
  type SupportPageContext,
} from "@/components/support/support-context";
import { SupportWidget } from "@/components/support/support-widget";

export function SupportProvider({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const [context, setContext] = useState<SupportPageContext>({ page: "home" });

  const openSupport = (next?: SupportPageContext) => {
    setContext(next ?? { page: "home" });
    setOpen(true);
  };

  return (
    <SupportContext.Provider
      value={{
        open,
        context,
        openSupport,
        closeSupport: () => setOpen(false),
      }}
    >
      {children}
      <SupportWidget />
    </SupportContext.Provider>
  );
}
