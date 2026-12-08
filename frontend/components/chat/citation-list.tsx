import { BookOpen, ExternalLink } from "lucide-react";

import type { Citation } from "@/lib/types";

export function CitationList({ citations }: { citations: Citation[] }) {
  if (citations.length === 0) return null;

  return (
    <div className="mt-3 border-t border-slate-100 pt-3">
      <p className="mb-2 flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-wide text-slate-400">
        <BookOpen className="h-3.5 w-3.5" />
        依据
      </p>
      <div className="flex flex-wrap gap-1.5">
        {citations.map((citation, index) => (
          <span
            key={`${citation.source}-${citation.ref ?? index}`}
            className="inline-flex max-w-full items-center gap-1 rounded-md bg-slate-50 px-2 py-1 text-[11px] text-slate-500"
            title={citation.snippet ?? citation.title ?? citation.source}
          >
            <ExternalLink className="h-3 w-3 shrink-0" />
            <span className="truncate">
              {citation.source}
              {citation.ref ? ` · ${citation.ref}` : ""}
              {citation.title ? ` · ${citation.title}` : ""}
            </span>
          </span>
        ))}
      </div>
    </div>
  );
}
