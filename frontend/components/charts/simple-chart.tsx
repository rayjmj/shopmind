import { cn } from "@/lib/cn";

export type ChartPoint = { label: string; value: number };

function formatValue(value: number): string {
  if (value >= 10000) return `¥${(value / 10000).toFixed(1)}万`;
  if (value >= 1000) return `¥${(value / 1000).toFixed(1)}k`;
  return `¥${value.toFixed(0)}`;
}

export function SimpleBarChart({
  data,
  className,
  accent = "indigo",
}: {
  data: ChartPoint[];
  className?: string;
  accent?: "indigo" | "emerald" | "rose";
}) {
  const max = Math.max(...data.map((item) => item.value), 1);
  const color =
    accent === "emerald"
      ? "bg-emerald-500"
      : accent === "rose"
        ? "bg-rose-500"
        : "bg-indigo-500";

  return (
    <div className={cn("space-y-3", className)}>
      {data.length === 0 && (
        <p className="text-sm text-slate-500">暂无可用数据</p>
      )}
      {data.map((item) => (
        <div key={item.label} className="grid grid-cols-[5.5rem_1fr_auto] items-center gap-3">
          <span className="truncate text-xs text-slate-500">{item.label}</span>
          <div className="h-2.5 overflow-hidden rounded-full bg-slate-100">
            <div
              className={cn("h-full rounded-full transition-all", color)}
              style={{ width: `${Math.max((item.value / max) * 100, 2)}%` }}
            />
          </div>
          <span className="text-xs font-medium tabular-nums text-slate-700">
            {formatValue(item.value)}
          </span>
        </div>
      ))}
    </div>
  );
}

export function SimpleLineChart({
  data,
  className,
}: {
  data: ChartPoint[];
  className?: string;
}) {
  if (data.length === 0) {
    return <p className="text-sm text-slate-500">暂无可用数据</p>;
  }

  const width = 640;
  const height = 180;
  const padding = 16;
  const max = Math.max(...data.map((item) => item.value), 1);
  const step =
    data.length > 1 ? (width - padding * 2) / (data.length - 1) : 0;
  const points = data.map((item, index) => {
    const x = padding + index * step;
    const y = height - padding - (item.value / max) * (height - padding * 2);
    return `${x},${y}`;
  });
  const area = `${padding},${height - padding} ${points.join(" ")} ${width - padding},${height - padding}`;

  return (
    <div className={cn("w-full", className)}>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="h-44 w-full"
        role="img"
        aria-label="GMV 趋势图"
      >
        <defs>
          <linearGradient id="line-fill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#6366f1" stopOpacity="0.24" />
            <stop offset="100%" stopColor="#6366f1" stopOpacity="0" />
          </linearGradient>
        </defs>
        {[0.25, 0.5, 0.75].map((ratio) => (
          <line
            key={ratio}
            x1={padding}
            x2={width - padding}
            y1={height * ratio}
            y2={height * ratio}
            stroke="#e2e8f0"
            strokeDasharray="4 4"
          />
        ))}
        <polygon points={area} fill="url(#line-fill)" />
        <polyline
          points={points.join(" ")}
          fill="none"
          stroke="#4f46e5"
          strokeWidth="2.5"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        {data.map((item, index) => {
          const [x, y] = points[index].split(",");
          return (
            <circle
              key={`${item.label}-${index}`}
              cx={x}
              cy={y}
              r="3.5"
              fill="white"
              stroke="#4f46e5"
              strokeWidth="2"
            />
          );
        })}
      </svg>
      <div className="flex justify-between px-1 text-[11px] text-slate-400">
        <span>{data[0]?.label}</span>
        <span>{data[data.length - 1]?.label}</span>
      </div>
    </div>
  );
}
