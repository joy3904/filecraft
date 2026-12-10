"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Menu, X } from "lucide-react";

const NAV_ITEMS = [
  { href: "/", label: "Home" },
  { href: "/about", label: "About" },
  { href: "/privacy", label: "Privacy" },
  { href: "/contact", label: "Contact" },
];

export function Navbar() {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);

  return (
    <header className="sticky top-relative z-40 py-3 px-4 sm:px-6 bg-[#060608]/95 backdrop-blur-md border-b border-white/5">
      <div className="max-w-6xl mx-auto flex items-center justify-between gap-3">
        <Link href="/" className="flex items-center gap-2.5 group">
          <img
            src="/filecraft_icon.png"
            alt="FileCraft emblem"
            className="h-8 w-auto object-contain drop-shadow-[0_2px_10px_rgba(184,35,46,0.45)]"
          />
          <span className="text-sm sm:text-base font-semibold tracking-[0.22em] text-zinc-100 group-hover:text-[#ff9aa8] transition uppercase">
            FileCraft
          </span>
        </Link>

        <nav
          className="hidden md:flex items-center gap-1 px-2 py-1.5 rounded-full glass-pill-nav"
          aria-label="Main navigation"
        >
          {NAV_ITEMS.map((item) => {
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`px-4 py-1.5 rounded-full text-xs font-medium transition border ${
                  active
                    ? "bg-white/10 border-[#ff9aa8]/30 text-white"
                    : "text-zinc-300 hover:text-white border-transparent"
                }`}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="flex items-center gap-2">
          <button
            type="button"
            aria-label="Toggle menu"
            onClick={() => setOpen((v) => !v)}
            className="md:hidden p-2 rounded-full glass-pill-nav text-zinc-200"
          >
            {open ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>
      </div>

      {open && (
        <div className="md:hidden mt-3 max-w-md mx-auto rounded-2xl bg-[#121216]/95 backdrop-blur-xl border border-white/10 p-3 space-y-1 shadow-2xl">
          {NAV_ITEMS.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              onClick={() => setOpen(false)}
              className="block w-full text-left px-4 py-2 rounded-xl text-sm font-medium text-zinc-200 hover:bg-white/10"
            >
              {item.label}
            </Link>
          ))}
        </div>
      )}
    </header>
  );
}
