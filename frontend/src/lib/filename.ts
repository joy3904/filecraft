"use client";
import React from "react";

const KNOWN_EXTS = new Set([
  "jpg", "jpeg", "png", "webp", "heic", "heif", "svg",
  "pdf", "docx", "doc", "txt", "xlsx", "xls", "csv", "pptx", "ppt", "zip",
]);

export function sanitizeOutputFilename(desired: string, fallbackStem: string, targetExt: string): string {
  const ext = targetExt.toLowerCase().replace(/^\./, "");
  let stem = (desired || "").trim().replace(/[^A-Za-z0-9._ -]+/g, "_").replace(/^[ ._]+|[ ._]+$/g, "");
  if (!stem) stem = fallbackStem.replace(/[^A-Za-z0-9._ -]+/g, "_") || "FileCraft_File";

  while (stem.includes(".")) {
    const idx = stem.lastIndexOf(".");
    const suffix = stem.slice(idx + 1).toLowerCase();
    const base = stem.slice(0, idx).replace(/[ ._]+$/g, "");
    if (KNOWN_EXTS.has(suffix) && base) {
      stem = base;
    } else {
      break;
    }
  }
  return `${stem.slice(0, 120)}.${ext}`;
}
