"use client";

import Image from "next/image";
import { useState } from "react";
import {
  Baby,
  Coffee,
  Dumbbell,
  Home,
  Laptop,
  Package,
  Shirt,
  Sparkles,
} from "lucide-react";

import { cn } from "@/lib/cn";

const CATEGORY_META: Record<
  string,
  { icon: typeof Sparkles; gradient: string; label: string }
> = {
  美妆护肤: {
    icon: Sparkles,
    gradient: "from-rose-100 via-orange-50 to-amber-100",
    label: "Beauty",
  },
  数码配件: {
    icon: Laptop,
    gradient: "from-sky-100 via-cyan-50 to-blue-100",
    label: "Digital",
  },
  家居日用: {
    icon: Home,
    gradient: "from-emerald-100 via-teal-50 to-lime-100",
    label: "Home",
  },
  食品饮料: {
    icon: Coffee,
    gradient: "from-amber-100 via-orange-50 to-yellow-100",
    label: "Food",
  },
  运动户外: {
    icon: Dumbbell,
    gradient: "from-cyan-100 via-sky-50 to-blue-100",
    label: "Sports",
  },
  母婴用品: {
    icon: Baby,
    gradient: "from-pink-100 via-rose-50 to-orange-100",
    label: "Baby",
  },
  服饰鞋包: {
    icon: Shirt,
    gradient: "from-violet-100 via-fuchsia-50 to-pink-100",
    label: "Fashion",
  },
};

export function ProductVisual({
  category,
  title,
  imageUrl,
  className,
  compact = false,
}: {
  category: string;
  title: string;
  imageUrl?: string | null;
  className?: string;
  compact?: boolean;
}) {
  const [failed, setFailed] = useState(false);
  const meta = CATEGORY_META[category] ?? {
    icon: Package,
    gradient: "from-slate-100 via-slate-50 to-slate-200",
    label: category,
  };
  const Icon = meta.icon;
  const showImage = Boolean(imageUrl) && !failed;

  return (
    <div
      className={cn(
        "relative flex items-center justify-center overflow-hidden rounded-xl bg-gradient-to-br",
        meta.gradient,
        compact ? "h-20 w-20 shrink-0" : "aspect-[4/3] w-full",
        className,
      )}
    >
      {showImage ? (
        <Image
          src={imageUrl ?? ""}
          alt={title}
          fill
          unoptimized
          sizes={compact ? "80px" : "(max-width: 768px) 50vw, 25vw"}
          onError={() => setFailed(true)}
          className="object-cover"
        />
      ) : (
        <>
          <div className="absolute -right-6 -top-6 h-20 w-20 rounded-full bg-white/40" />
          <div className="absolute -bottom-8 -left-4 h-24 w-24 rounded-full bg-white/30" />
          <Icon
            className={cn(
              "relative text-slate-700/80",
              compact ? "h-8 w-8" : "h-16 w-16",
            )}
            strokeWidth={1.4}
          />
          {!compact && (
            <span className="absolute bottom-3 left-4 text-[11px] font-medium uppercase tracking-[0.18em] text-slate-500">
              {meta.label}
            </span>
          )}
        </>
      )}
    </div>
  );
}

export function CategoryIcon({
  category,
  className,
}: {
  category: string;
  className?: string;
}) {
  const Icon = CATEGORY_META[category]?.icon ?? Package;
  return <Icon className={className} strokeWidth={1.5} />;
}
