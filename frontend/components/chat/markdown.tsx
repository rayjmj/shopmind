import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

export function Markdown({ children }: { children: string }) {
  return (
    <ReactMarkdown
      remarkPlugins={[remarkGfm]}
      components={{
        p: ({ children: content }) => (
          <p className="mb-2 last:mb-0">{content}</p>
        ),
        ul: ({ children: content }) => (
          <ul className="mb-2 list-disc space-y-1 pl-4">{content}</ul>
        ),
        ol: ({ children: content }) => (
          <ol className="mb-2 list-decimal space-y-1 pl-4">{content}</ol>
        ),
        strong: ({ children: content }) => (
          <strong className="font-semibold text-slate-900">{content}</strong>
        ),
        code: ({ children: content }) => (
          <code className="rounded bg-slate-100 px-1 py-0.5 text-[0.85em]">
            {content}
          </code>
        ),
      }}
    >
      {children}
    </ReactMarkdown>
  );
}
