import React from "react";

export default function PrivacyPage() {
  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 py-12">
      <div className="rounded-3xl glass-card p-8 space-y-4">
        <span className="text-[11px] font-semibold uppercase tracking-[0.2em] text-[#ff9aa8]">
          Privacy &amp; Security
        </span>
        <h1 className="text-3xl font-medium text-white">
          Privacy{" "}
          <span className="font-serif-editorial italic font-normal text-[#ff9aa8]">
            Policy
          </span>
        </h1>
        <ul className="list-disc pl-5 space-y-2.5 text-sm text-zinc-400">
          <li>
            <strong className="text-zinc-200">Temporary server-side processing:</strong>{" "}
            Files processed on the backend (LibreOffice, Ghostscript, HEIC, camera RAW,
            OpenCV GrabCut, Tesseract OCR) run inside isolated per-job directories that
            are deleted immediately after processing.
          </li>
          <li>
            <strong className="text-zinc-200">Zero AI training &amp; zero public URLs:</strong>{" "}
            Uploaded files are never used for AI training and are never exposed through
            publicly accessible links.
          </li>
          <li>
            <strong className="text-zinc-200">Strict validation:</strong> Magic-byte
            verification, SVG script sanitization, OOXML zip-bomb checks, and full
            respect for password-protected PDFs.
          </li>
        </ul>
      </div>
    </div>
  );
}
