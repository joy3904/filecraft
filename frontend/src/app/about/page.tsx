import React from "react";

export default function AboutPage() {
  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 py-12">
      <div className="rounded-3xl glass-card p-8 space-y-4">
        <span className="text-[11px] font-semibold uppercase tracking-[0.2em] text-[#ff9aa8]">
          About
        </span>
        <h1 className="text-3xl font-medium text-white">
          About{" "}
          <span className="font-serif-editorial italic font-normal text-[#ff9aa8]">
            FileCraft
          </span>
        </h1>
        <p className="text-sm text-zinc-400 leading-relaxed">
          FileCraft brings photo preparation and document processing into one calm,
          account-free utility platform built for students, exam aspirants, job
          applicants, and working professionals.
        </p>
        <p className="text-sm text-zinc-400 leading-relaxed">
          The platform stays strictly focused on two sections,{" "}
          <strong className="text-zinc-200">Photo and Image Tools</strong> and{" "}
          <strong className="text-zinc-200">Document Conversion and PDF Tools</strong>,
          with safe filename control integrated directly into every download.
        </p>
      </div>
    </div>
  );
}
