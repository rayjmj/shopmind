"use client";

import { Sparkles } from "lucide-react";

import { useSupport, type SupportPageContext } from "@/components/support/support-context";
import { cn } from "@/lib/cn";

export function AskAgentButton({
  context,
  label = "问 AI 导购",
  className,
  compact = false,
  variant = "primary",
}: {
  context: SupportPageContext;
  label?: string;
  className?: string;
  compact?: boolean;
  variant?: "primary" | "light";
}) {
  const { openSupport } = useSupport();

  return (
    <button
      type="button"
      onClick={() => openSupport(context)}
      className={cn(
        "inline-flex items-center justify-center gap-1.5 rounded-full font-medium shadow-sm transition",
        variant === "primary"
          ? "bg-indigo-600 text-white shadow-indigo-600/20 hover:bg-indigo-700"
          : "bg-white text-indigo-700 shadow-white/20 hover:bg-indigo-50",
        compact ? "px-3 py-1.5 text-xs" : "px-4 py-2.5 text-sm",
        className,
      )}
    >
      <Sparkles className={compact ? "h-3.5 w-3.5" : "h-4 w-4"} />
      {label}
    </button>
  );
}
