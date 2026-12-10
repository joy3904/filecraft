"use client";

import React, { useState } from "react";

export default function ContactPage() {
  const [sent, setSent] = useState(false);

  return (
    <div className="max-w-3xl mx-auto px-4 sm:px-6 py-12">
      <div className="rounded-3xl glass-card p-8">
        <span className="text-[11px] font-semibold uppercase tracking-[0.2em] text-[#ff9aa8]">
          Support
        </span>
        <h1 className="text-3xl font-medium text-white mt-1">
          Get in{" "}
          <span className="font-serif-editorial italic font-normal text-[#ff9aa8]">
            touch
          </span>
        </h1>
        <p className="text-sm text-zinc-400 mt-1">
          Report a portal formatting edge case or suggest a new dimension preset.
        </p>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            setSent(true);
            e.currentTarget.reset();
          }}
          className="mt-6 space-y-4"
        >
          <div>
            <label className="block text-xs font-medium text-zinc-300 mb-1">Your Name</label>
            <input type="text" required className="w-full rounded-xl dark-input px-3.5 py-2.5 text-sm" placeholder="e.g. Ananya Sharma" />
          </div>
          <div>
            <label className="block text-xs font-medium text-zinc-300 mb-1">Email</label>
            <input type="email" required className="w-full rounded-xl dark-input px-3.5 py-2.5 text-sm" placeholder="you@example.com" />
          </div>
          <div>
            <label className="block text-xs font-medium text-zinc-300 mb-1">Message</label>
            <textarea rows={4} required className="w-full rounded-xl dark-input px-3.5 py-2.5 text-sm" placeholder="Describe the file format or dimension issue..." />
          </div>
          <button type="submit" className="px-6 py-2.5 rounded-full btn-crimson text-xs font-semibold">
            Send Message
          </button>
          {sent && (
            <p className="text-xs font-medium text-emerald-300 bg-emerald-500/10 border border-emerald-500/25 rounded-xl p-3">
              Message recorded! Thank you for helping improve FileCraft.
            </p>
          )}
        </form>
      </div>
    </div>
  );
}
