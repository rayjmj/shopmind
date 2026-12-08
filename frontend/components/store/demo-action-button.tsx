"use client";

import { useState, type ReactNode } from "react";

export function DemoActionButton({
  children,
  message = "演示功能：当前不会产生真实交易。",
  className,
  ariaLabel,
}: {
  children: ReactNode;
  message?: string;
  className?: string;
  ariaLabel?: string;
}) {
  const [toast, setToast] = useState(false);

  return (
    <div className="relative">
      <button
        type="button"
        aria-label={ariaLabel}
        onClick={() => {
          setToast(true);
          window.setTimeout(() => setToast(false), 2200);
        }}
        className={className}
      >
        {children}
      </button>
      {toast && (
        <span className="absolute right-0 top-full z-30 mt-2 w-max max-w-56 rounded-lg bg-slate-900 px-2.5 py-1.5 text-[11px] text-white shadow-lg">
          {message}
        </span>
      )}
    </div>
  );
}
