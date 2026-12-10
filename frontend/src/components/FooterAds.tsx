"use client";

import React, { useState } from "react";
import Link from "next/link";
import { AdSlot } from "./AdSlot";

export function FooterAds() {
  const [adsEnabled, setAdsEnabled] = useState(
    process.env.NEXT_PUBLIC_ADS_ENABLED !== "false"
  );

  const toggleAds = () => {
    const next = !adsEnabled;
    setAdsEnabled(next);
    document.body.classList.toggle("ad-hidden", !next);
  };

  return (
    <footer className="mt-14 border-t border-white/10 pt-8 pb-8 px-4 sm:px-6">
      <div className="max-w-6xl mx-auto space-y-4">
        <div className="space-y-4 ad-container" aria-label="Bottom Advertisements">
          <AdSlot slotId="footer-leaderboard-1" format="banner" />
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <AdSlot slotId="footer-display-2" format="sidebar" />
            <AdSlot slotId="footer-display-3" format="sidebar" />
            <AdSlot slotId="footer-display-4" format="sidebar" />
          </div>
          <AdSlot slotId="footer-multiplex-5" format="inline" />
        </div>

        <div className="pt-4 border-t border-white/10 flex flex-col sm:flex-row items-center justify-between gap-3 text-[11px] text-zinc-500">
          <span>FileCraft © 2026. All Rights Reserved.</span>
          <div className="flex flex-wrap items-center gap-3">
            <Link href="/" className="hover:text-zinc-200 transition">Home</Link>
            <Link href="/photo-tools" className="hover:text-zinc-200 transition">Photo Tools</Link>
            <Link href="/document-tools" className="hover:text-zinc-200 transition">Document Tools</Link>
            <Link href="/about" className="hover:text-zinc-200 transition">About</Link>
            <Link href="/privacy" className="hover:text-zinc-200 transition">Privacy</Link>
            <Link href="/contact" className="hover:text-zinc-200 transition">Contact</Link>
            <button
              type="button"
              onClick={toggleAds}
              className="px-2.5 py-1 rounded-full bg-white/[0.05] border border-white/12 text-zinc-300 hover:bg-white/10 transition"
            >
              {adsEnabled ? "Ads: Enabled" : "Ads: Disabled (Dev)"}
            </button>
          </div>
        </div>
      </div>
    </footer>
  );
}
