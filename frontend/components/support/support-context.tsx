"use client";

import { createContext, useContext } from "react";

import type { ChatContext } from "@/lib/types";

export type SupportPageContext = ChatContext & {
  productTitle?: string;
  orderTitle?: string;
};

type SupportContextValue = {
  open: boolean;
  context: SupportPageContext;
  openSupport: (context?: SupportPageContext) => void;
  closeSupport: () => void;
};

export const SupportContext = createContext<SupportContextValue | null>(null);

export function useSupport(): SupportContextValue {
  const value = useContext(SupportContext);
  if (!value) {
    throw new Error("useSupport 必须在 SupportProvider 内使用");
  }
  return value;
}
