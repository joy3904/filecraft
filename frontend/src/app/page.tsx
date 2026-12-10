"use client";

import React, { useMemo, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  Crop,
  FilePlus2,
  FileText,
  Image as ImageIcon,
  Layers,
  Lock,
  ScanText,
  Scissors,
  Search,
  Table,
} from "lucide-react";
import { AdSlot } from "@/components/AdSlot";

const TOOL_CATALOG = [
  { title: "Passport Photo & KB Resizer", desc: "Custom px dimensions, 20-50 KB target, face guide", href: "/photo-tools" },
  { title: "Background Color Replacement", desc: "White or light blue solid backdrop for ID photos", href: "/photo-tools" },
  { title: "Image Format Converter (JPG/PNG/WEBP/HEIC/RAW/SVG)", desc: "Real format conversion including HEIC and camera RAW", href: "/photo-tools" },
  { title: "Batch Image Processing & ZIP", desc: "Resize & rename multiple photos into one ZIP", href: "/photo-tools?tab=batch" },
  { title: "PDF Merge & Page Organizer", desc: "Combine PDFs, reorder, rotate & delete pages", href: "/document-tools?tab=merge" },
  { title: "PDF Split & Page Extractor", desc: "Extract page ranges like 1-5, 12-15 into PDF or ZIP", href: "/document-tools?tab=split" },
  { title: "PDF Compressor", desc: "Reduce PDF size with honest target KB validation", href: "/document-tools?tab=compress" },
  { title: "Excel & CSV Data-Safe Converter", desc: "Preserve leading zeros (001234) & long IDs", href: "/document-tools?tab=spreadsheet" },
  { title: "Document Converter & OCR", desc: "DOCX/TXT/PDF conversion & Tesseract OCR", href: "/document-tools?tab=convert" },
];

export default function HomePage() {
  const [query, setQuery] = useState("");

  const matches = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return [];
    return TOOL_CATALOG.filter((t) =>
      `${t.title} ${t.desc}`.toLowerCase().includes(q)
    );
  }, [query]);

  return (
    <div className="hero-aura">
      <div className="max-w-5xl mx-auto px-4 sm:px-6 pt-12 pb-16 sm:pt-16 sm:pb-20 text-center">
        <h1 className="text-4xl sm:text-6xl font-medium tracking-tight text-white max-w-4xl mx-auto leading-[1.08]">
          Craft every{" "}
          <span className="font-serif-editorial italic font-normal text-[#ff9aa8] text-[1.12em]">
            file
          </span>{" "}
          effortlessly!
        </h1>

        <p className="mt-5 text-sm sm:text-base text-zinc-400 max-w-2xl mx-auto leading-relaxed">
          Precision pixel dimensions, honest KB/MB file-size targeting, clean PDF
          merging &amp; splitting, and zero-safe Excel/CSV conversion.
        </p>

        {/* Live Search */}
        <div className="mt-8 max-w-xl mx-auto relative">
          <div className="relative">
            <Search className="w-4 h-4 text-zinc-500 absolute left-4 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search tools (passport 413×531, 50 KB, merge PDF, CSV leading zeros)..."
              className="w-full pl-11 pr-4 py-3.5 rounded-full dark-input text-sm placeholder:text-zinc-500 shadow-lg"
            />
          </div>
          {query.trim().length > 0 && (
            <div className="absolute left-0 right-0 mt-2 bg-[#121217] border border-white/12 rounded-2xl shadow-2xl text-left overflow-hidden z-30">
              {matches.length === 0 ? (
                <div className="p-4 text-xs text-zinc-500">
                  No matching tools found. Try &quot;passport&quot;, &quot;PDF&quot;, or &quot;CSV&quot;.
                </div>
              ) : (
                matches.map((m) => (
                  <Link
                    key={m.title}
                    href={m.href}
                    className="block px-4 py-3 hover:bg-white/[0.06] border-b border-white/10 last:border-0"
                  >
                    <div className="text-sm font-medium text-zinc-100">{m.title}</div>
                    <div className="text-xs text-zinc-400">{m.desc}</div>
                  </Link>
                ))
              )}
            </div>
          )}
        </div>

        {/* Two Primary Sections */}
        <div className="mt-12 grid grid-cols-1 md:grid-cols-2 gap-6 text-left">
          <Link
            href="/photo-tools"
            className="group relative overflow-hidden rounded-3xl glass-card glass-card-hover p-7 sm:p-8 flex flex-col justify-between"
          >
            <div className="absolute -top-24 -right-24 w-56 h-56 rounded-full bg-[#b8232e]/20 blur-3xl pointer-events-none group-hover:bg-[#b8232e]/30 transition" />
            <div className="relative">
              <div className="w-12 h-12 rounded-2xl bg-[#b8232e]/15 border border-[#ff9aa8]/25 text-[#ff9aa8] flex items-center justify-center">
                <ImageIcon className="w-5 h-5" />
              </div>
              <h2 className="mt-6 text-2xl font-medium text-white group-hover:text-[#ff9aa8] transition">
                Photo &amp;{" "}
                <span className="font-serif-editorial italic font-normal text-[1.12em]">
                  Image
                </span>{" "}
                Tools
              </h2>
              <p className="mt-2.5 text-sm text-zinc-400 leading-relaxed">
                Custom pixel width &amp; height, verified KB/MB targeting, interactive
                crop with face-positioning guide, solid background replacement, format
                conversion (JPG, PNG, WEBP, HEIC, RAW, SVG), and batch ZIP export.
              </p>
            </div>
            <div className="relative mt-6 inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#ff9aa8]">
              Open Photo Studio{" "}
              <ArrowRight className="w-4 h-4 group-hover:translate-x-1 transition" />
            </div>
          </Link>

          <Link
            href="/document-tools"
            className="group relative overflow-hidden rounded-3xl glass-card glass-card-hover p-7 sm:p-8 flex flex-col justify-between"
          >
            <div className="absolute -top-24 -right-24 w-56 h-56 rounded-full bg-[#ff9aa8]/12 blur-3xl pointer-events-none group-hover:bg-[#ff9aa8]/20 transition" />
            <div className="relative">
              <div className="w-12 h-12 rounded-2xl bg-[#b8232e]/15 border border-[#ff9aa8]/25 text-[#ff9aa8] flex items-center justify-center">
                <FileText className="w-5 h-5" />
              </div>
              <h2 className="mt-6 text-2xl font-medium text-white group-hover:text-[#ff9aa8] transition">
                Document &amp;{" "}
                <span className="font-serif-editorial italic font-normal text-[1.12em]">
                  PDF
                </span>{" "}
                Tools
              </h2>
              <p className="mt-2.5 text-sm text-zinc-400 leading-relaxed">
                Merge, split, rotate, reorder &amp; compress PDFs, convert across valid
                document formats, run OCR on scanned files, and convert Excel/CSV without
                losing leading zeros or long IDs.
              </p>
            </div>
            <div className="relative mt-6 inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#ff9aa8]">
              Open Document Studio{" "}
              <ArrowRight className="w-4 h-4 group-hover:translate-x-1 transition" />
            </div>
          </Link>
        </div>
      </div>

      {/* Homepage Banner Ad */}
      <div className="max-w-6xl mx-auto px-4 sm:px-6 mb-12">
        <AdSlot slotId="homepage-banner-1" format="banner" />
      </div>

      {/* Popular Tools */}
      <div className="max-w-6xl mx-auto px-4 sm:px-6 py-6">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-2 mb-7">
          <div>
            <span className="text-[11px] font-medium uppercase tracking-[0.18em] text-[#ff9aa8]">
              Quick Access
            </span>
            <h2 className="text-2xl sm:text-3xl font-medium text-white mt-1">
              Most-used{" "}
              <span className="font-serif-editorial italic font-normal text-zinc-300 text-[1.1em]">
                utilities
              </span>
            </h2>
          </div>
          <p className="text-xs text-zinc-500">
            All tools include integrated filename sanitization before download.
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {[
            { icon: Crop, title: "Passport Photo & KB Resizer", desc: "Exact px dimensions (e.g. 413×531) and verified 20-50 KB compression with live preview.", href: "/photo-tools" },
            { icon: Layers, title: "Batch Image Prep & ZIP", desc: "Resize, convert, rename each image individually, and download together as a ZIP.", href: "/photo-tools?tab=batch" },
            { icon: FilePlus2, title: "PDF Merge & Page Organizer", desc: "Combine certificates, reorder pages, rotate individual pages, and remove unwanted blanks.", href: "/document-tools?tab=merge" },
            { icon: Scissors, title: "PDF Split & Page Extractor", desc: "Extract exact ranges (1-5, 12-15) into a single PDF or separate files in a ZIP.", href: "/document-tools?tab=split" },
            { icon: Table, title: "Excel & CSV Safe Converter", desc: "Convert XLSX ↔ CSV while preserving leading zeros (001234), long IDs, and UTF-8.", href: "/document-tools?tab=spreadsheet" },
            { icon: ScanText, title: "Document Converter & OCR", desc: "Valid-only Office/PDF conversions and Tesseract OCR with confidence warnings.", href: "/document-tools?tab=convert" },
          ].map(({ icon: Icon, title, desc, href }) => (
            <Link
              key={title}
              href={href}
              className="text-left p-5 rounded-2xl glass-card glass-card-hover block"
            >
              <div className="mb-3.5">
                <span className="inline-flex p-2.5 rounded-xl bg-[#b8232e]/15 text-[#ff9aa8] border border-[#ff9aa8]/20">
                  <Icon className="w-4 h-4" />
                </span>
              </div>
              <h3 className="font-semibold text-sm text-zinc-100">{title}</h3>
              <p className="text-xs text-zinc-400 mt-1.5 leading-relaxed">{desc}</p>
            </Link>
          ))}
        </div>
      </div>

      {/* In-Feed Ad */}
      <div className="max-w-6xl mx-auto px-4 sm:px-6 my-10">
        <AdSlot slotId="homepage-infeed-2" format="inline" />
      </div>

      {/* How It Works + Privacy & Limits */}
      <div className="max-w-6xl mx-auto px-4 sm:px-6 py-8 grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-3xl glass-card p-7">
          <h2 className="text-xl font-medium text-white">
            How FileCraft{" "}
            <span className="font-serif-editorial italic font-normal text-[#ff9aa8] text-[1.15em]">
              works
            </span>
          </h2>
          <ol className="mt-6 space-y-5">
            {[
              ["01", "Upload without an account", "No sign-up walls or hidden quotas. Supported formats and limits are shown clearly upfront."],
              ["02", "Match exact portal rules", "Set custom pixel sizes, KB/MB ranges, page order, or CSV delimiters with honest verification."],
              ["03", "Rename & download immediately", "Set the required filename cleanly (never duplicated extensions like .jpg.jpg) with zero countdowns."],
            ].map(([num, heading, body]) => (
              <li key={num} className="flex gap-4">
                <span className="w-7 h-7 rounded-full bg-[#b8232e]/25 border border-[#ff9aa8]/35 text-[#ff9aa8] text-xs font-semibold flex items-center justify-center shrink-0">
                  {num}
                </span>
                <div>
                  <h3 className="text-sm font-semibold text-zinc-100">{heading}</h3>
                  <p className="text-xs text-zinc-400 mt-1 leading-relaxed">{body}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>

        <div className="rounded-3xl glass-card p-7 flex flex-col justify-between">
          <div>
            <div className="inline-flex items-center gap-2 text-[#ff9aa8] font-semibold text-xs uppercase tracking-wider">
              <Lock className="w-3.5 h-3.5" /> Privacy &amp; Configurable Free Limits
            </div>
            <p className="text-xs text-zinc-400 mt-3 leading-relaxed">
              Standard photo resizing, cropping, KB compression, PDF merge/split/rotate, and
              Excel/CSV conversions run locally in your browser. Server-assisted operations
              (LibreOffice, Ghostscript, HEIC, OpenCV GrabCut, camera RAW, and Tesseract OCR)
              run in isolated per-job temporary folders deleted immediately after completion
              and are never used for AI training.
            </p>
          </div>
          <div className="mt-6 grid grid-cols-3 gap-3 text-center">
            <div className="rounded-2xl bg-white/[0.03] border border-white/10 p-3.5">
              <div className="text-lg font-semibold text-white">25 MB</div>
              <div className="text-[11px] text-zinc-500 mt-0.5">Max file size</div>
            </div>
            <div className="rounded-2xl bg-white/[0.03] border border-white/10 p-3.5">
              <div className="text-lg font-semibold text-white">15 Files</div>
              <div className="text-[11px] text-zinc-500 mt-0.5">Max batch</div>
            </div>
            <div className="rounded-2xl bg-white/[0.03] border border-white/10 p-3.5">
              <div className="text-lg font-semibold text-white">150 Pgs</div>
              <div className="text-[11px] text-zinc-500 mt-0.5">Max PDF</div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
