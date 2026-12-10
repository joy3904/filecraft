"use client";
import React from "react";

interface AdSlotProps {
  slotId: string;
  format?: "banner" | "sidebar" | "inline";
  label?: string;
}

export function AdSlot({ slotId, format = "banner", label = "Advertisement" }: AdSlotProps) {
  const enabled = process.env.NEXT_PUBLIC_ADS_ENABLED !== "false";
  if (!enabled) return null;

  const sizeClass =
    format === "sidebar"
      ? "min-h-[250px] w-full"
      : format === "inline"
      ? "min-h-[104px] w-full"
      : "min-h-[90px] w-full";

  return (
    <aside
      aria-label={label}
      data-ad-slot={slotId}
      className={`ad-container rounded-2xl border border-dashed border-white/15 bg-white/[0.02] p-4 flex flex-col items-center justify-center text-center ${sizeClass}`}
    >
      <span className="text-[10px] font-semibold uppercase tracking-[0.2em] text-zinc-500 mb-1">
        {label}
      </span>
      <p className="text-xs text-zinc-500">
        Responsive ad container ({slotId}). Never blocks processing or delays downloads.
      </p>
    </aside>
  );
}
