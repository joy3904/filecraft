"use client";

import React, { useState } from "react";
import { Download } from "lucide-react";
import { AdSlot } from "@/components/AdSlot";
import { FileCraftMeta, postFormForFile } from "@/lib/api";
import { sanitizeOutputFilename } from "@/lib/filename";

const VALID_CONVERSIONS: Record<string, string[]> = {
  docx: ["pdf", "doc", "txt"],
  doc: ["pdf", "docx", "txt"],
  txt: ["pdf", "docx"],
  xlsx: ["pdf", "csv"],
  xls: ["pdf", "xlsx", "csv"],
  csv: ["xlsx", "pdf"],
  pptx: ["pdf"],
  ppt: ["pdf"],
  pdf: ["docx", "txt"],
};

function formatBytes(bytes?: number) {
  if (!bytes && bytes !== 0) return "-";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function downloadBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export default function DocumentToolsPage() {
  const [tab, setTab] = useState<"merge" | "split" | "compress" | "spreadsheet" | "convert">("merge");
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [needsPassword, setNeedsPassword] = useState(false);
  const [password, setPassword] = useState("");
  const [resultBlob, setResultBlob] = useState<Blob | null>(null);
  const [resultMeta, setResultMeta] = useState<FileCraftMeta | null>(null);

  // Inputs per tab
  const [mergeFiles, setMergeFiles] = useState<File[]>([]);
  const [singleFile, setSingleFile] = useState<File | null>(null);
  const [desiredFilename, setDesiredFilename] = useState("FileCraft_Document");
  const [splitMode, setSplitMode] = useState("extract_single");
  const [splitRanges, setSplitRanges] = useState("1-2, 4-5");
  const [groupSize, setGroupSize] = useState("2");
  const [compLevel, setCompLevel] = useState("medium");
  const [compTargetKb, setCompTargetKb] = useState("500");
  const [sheetTarget, setSheetTarget] = useState("xlsx");
  const [sheetDelim, setSheetDelim] = useState(",");
  const [sheetEncoding, setSheetEncoding] = useState("utf-8");
  const [convTarget, setConvTarget] = useState("");
  const [ocrFormat, setOcrFormat] = useState("searchable_pdf");

  const resetFeedback = () => {
    setError("");
    setStatus("");
    setNeedsPassword(false);
    setResultBlob(null);
    setResultMeta(null);
  };

  const runApi = async (endpoint: string, fd: FormData, stageText: string) => {
    setError("");
    setNeedsPassword(false);
    setStatus(stageText);
    try {
      const { blob, meta } = await postFormForFile(endpoint, fd);
      setResultBlob(blob);
      setResultMeta(meta);
      setStatus("Your file is ready.");
    } catch (err: unknown) {
      const e = err as Error & { status?: number };
      if (e.status === 423) {
        setNeedsPassword(true);
      }
      setError(e.message || "Document processing failed.");
      setStatus("");
    }
  };

  const handleMerge = () => {
    if (!mergeFiles.length) return;
    const fd = new FormData();
    mergeFiles.forEach((f) => fd.append("files", f));
    fd.append("desired_filename", desiredFilename);
    runApi("/api/v1/pdf/merge", fd, "Merging PDF documents...");
  };

  const handleSplit = () => {
    if (!singleFile) return;
    const fd = new FormData();
    fd.append("file", singleFile);
    fd.append("mode", splitMode);
    if (splitMode === "ranges" || splitMode === "extract_single") fd.append("ranges_expr", splitRanges);
    if (splitMode === "equal_groups") fd.append("group_size", groupSize);
    if (password) fd.append("password", password);
    fd.append("desired_filename", desiredFilename);
    runApi("/api/v1/pdf/split", fd, "Splitting PDF pages...");
  };

  const handleCompress = () => {
    if (!singleFile) return;
    const fd = new FormData();
    fd.append("file", singleFile);
    fd.append("level", compLevel);
    if (compTargetKb) fd.append("target_kb", compTargetKb);
    if (password) fd.append("password", password);
    fd.append("desired_filename", desiredFilename);
    runApi("/api/v1/pdf/compress", fd, "Compressing PDF with Ghostscript...");
  };

  const handleSpreadsheet = () => {
    if (!singleFile) return;
    const fd = new FormData();
    fd.append("file", singleFile);
    fd.append("target_format", sheetTarget);
    fd.append("delimiter", sheetDelim);
    fd.append("encoding", sheetEncoding);
    fd.append("desired_filename", desiredFilename);
    runApi("/api/v1/spreadsheets/convert", fd, "Converting spreadsheet with zero-safe protection...");
  };

  const handleConvert = () => {
    if (!singleFile || !convTarget) return;
    const fd = new FormData();
    fd.append("file", singleFile);
    fd.append("target_format", convTarget);
    if (password) fd.append("password", password);
    fd.append("desired_filename", desiredFilename);
    runApi("/api/v1/documents/convert", fd, "Converting document...");
  };

  const handleOcr = () => {
    if (!singleFile) return;
    const fd = new FormData();
    fd.append("file", singleFile);
    fd.append("output_format", ocrFormat);
    if (password) fd.append("password", password);
    fd.append("desired_filename", desiredFilename);
    runApi("/api/v1/ocr/extract", fd, "Running Tesseract OCR...");
  };

  const sourceExt = singleFile?.name.split(".").pop()?.toLowerCase() || "";
  const validTargets = VALID_CONVERSIONS[sourceExt] || [];

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8">
      <div className="flex flex-col gap-4 mb-7">
        <div>
          <h1 className="text-3xl sm:text-4xl font-medium text-white">
            Document &amp;{" "}
            <span className="font-serif-editorial italic font-normal text-[#ff9aa8] text-[1.12em]">
              PDF
            </span>{" "}
            Tools
          </h1>
          <p className="text-sm text-zinc-400 mt-1">
            Merge, split, compress PDFs, preserve leading zeros in Excel/CSV, convert Office files, and run Tesseract OCR.
          </p>
        </div>

        <div className="flex flex-wrap gap-1.5 glass-pill-nav p-1.5 rounded-2xl sm:rounded-full self-start">
          {(
            [
              ["merge", "PDF Merge"],
              ["split", "PDF Split"],
              ["compress", "PDF Compress"],
              ["spreadsheet", "Excel & CSV Safe"],
              ["convert", "Convert & OCR"],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              onClick={() => {
                setTab(id);
                resetFeedback();
              }}
              className={`px-3.5 py-1.5 rounded-full text-xs font-semibold transition ${
                tab === id ? "bg-[#b8232e] text-white shadow" : "text-zinc-400 hover:text-white"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-9 space-y-6">
          <div className="rounded-3xl glass-card p-6 space-y-5">
            {tab === "merge" && (
              <>
                <h2 className="text-lg font-medium text-white">Merge Multiple PDFs</h2>
                <input
                  type="file"
                  multiple
                  accept=".pdf"
                  onChange={(e) => {
                    setMergeFiles(Array.from(e.target.files || []));
                    setDesiredFilename("Merged_Documents");
                    resetFeedback();
                  }}
                  className="block w-full text-xs text-zinc-400"
                />
                <button type="button" onClick={handleMerge} className="px-5 py-2.5 rounded-full btn-crimson text-xs font-semibold">
                  Merge PDFs
                </button>
              </>
            )}

            {tab === "split" && (
              <>
                <h2 className="text-lg font-medium text-white">Split &amp; Extract PDF Pages</h2>
                <input
                  type="file"
                  accept=".pdf"
                  onChange={(e) => {
                    const f = e.target.files?.[0] || null;
                    setSingleFile(f);
                    if (f) setDesiredFilename(`${f.name.replace(/\.[^.]+$/, "")}_split`);
                    resetFeedback();
                  }}
                  className="block w-full text-xs text-zinc-400"
                />
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <select value={splitMode} onChange={(e) => setSplitMode(e.target.value)} className="rounded-xl dark-input px-3 py-2 text-xs">
                    <option value="extract_single">Extract selected pages into ONE PDF</option>
                    <option value="ranges">Split ranges into separate PDFs (ZIP)</option>
                    <option value="individual">Split every page individually (ZIP)</option>
                    <option value="equal_groups">Split into equal page groups (ZIP)</option>
                  </select>
                  {splitMode === "equal_groups" ? (
                    <input type="number" min={1} value={groupSize} onChange={(e) => setGroupSize(e.target.value)} className="rounded-xl dark-input px-3 py-2 text-sm" placeholder="Pages per group" />
                  ) : splitMode !== "individual" ? (
                    <input type="text" value={splitRanges} onChange={(e) => setSplitRanges(e.target.value)} className="rounded-xl dark-input px-3 py-2 text-sm" placeholder="e.g. 1-5, 12-15" />
                  ) : null}
                </div>
                <button type="button" onClick={handleSplit} className="px-5 py-2.5 rounded-full btn-crimson text-xs font-semibold">
                  Split PDF
                </button>
              </>
            )}

            {tab === "compress" && (
              <>
                <h2 className="text-lg font-medium text-white">Compress PDF</h2>
                <input
                  type="file"
                  accept=".pdf"
                  onChange={(e) => {
                    const f = e.target.files?.[0] || null;
                    setSingleFile(f);
                    if (f) setDesiredFilename(`${f.name.replace(/\.[^.]+$/, "")}_compressed`);
                    resetFeedback();
                  }}
                  className="block w-full text-xs text-zinc-400"
                />
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <select value={compLevel} onChange={(e) => setCompLevel(e.target.value)} className="rounded-xl dark-input px-3 py-2 text-xs">
                    <option value="low">Low (Best Print Quality)</option>
                    <option value="medium">Medium (Balanced)</option>
                    <option value="high">High (Smallest Readable)</option>
                  </select>
                  <input type="number" value={compTargetKb} onChange={(e) => setCompTargetKb(e.target.value)} placeholder="Target Max KB (e.g. 500)" className="rounded-xl dark-input px-3 py-2 text-sm" />
                </div>
                <button type="button" onClick={handleCompress} className="px-5 py-2.5 rounded-full btn-crimson text-xs font-semibold">
                  Compress PDF
                </button>
              </>
            )}

            {tab === "spreadsheet" && (
              <>
                <h2 className="text-lg font-medium text-white">Excel &amp; CSV Zero-Safe Converter</h2>
                <p className="text-xs text-zinc-400">
                  Preserves leading zeros (001234), 12+ digit IDs, dates, empty cells, and UTF-8 encoding.
                </p>
                <input
                  type="file"
                  accept=".csv,.xlsx,.xls"
                  onChange={(e) => {
                    const f = e.target.files?.[0] || null;
                    setSingleFile(f);
                    if (f) {
                      const ext = f.name.split(".").pop()?.toLowerCase();
                      setSheetTarget(ext === "csv" ? "xlsx" : "csv");
                      setDesiredFilename(`${f.name.replace(/\.[^.]+$/, "")}_clean`);
                    }
                    resetFeedback();
                  }}
                  className="block w-full text-xs text-zinc-400"
                />
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <select value={sheetTarget} onChange={(e) => setSheetTarget(e.target.value)} className="rounded-xl dark-input px-3 py-2 text-xs">
                    <option value="xlsx">Excel (.xlsx)</option>
                    <option value="csv">CSV (.csv)</option>
                  </select>
                  <select value={sheetDelim} onChange={(e) => setSheetDelim(e.target.value)} className="rounded-xl dark-input px-3 py-2 text-xs">
                    <option value=",">Comma (,)</option>
                    <option value=";">Semicolon (;)</option>
                    <option value="\t">Tab</option>
                    <option value="|">Pipe (|)</option>
                  </select>
                  <select value={sheetEncoding} onChange={(e) => setSheetEncoding(e.target.value)} className="rounded-xl dark-input px-3 py-2 text-xs">
                    <option value="utf-8">UTF-8</option>
                    <option value="utf-8-sig">UTF-8 BOM</option>
                    <option value="latin-1">Latin-1</option>
                  </select>
                </div>
                <button type="button" onClick={handleSpreadsheet} className="px-5 py-2.5 rounded-full btn-crimson text-xs font-semibold">
                  Convert Spreadsheet
                </button>
              </>
            )}

            {tab === "convert" && (
              <>
                <h2 className="text-lg font-medium text-white">Document Format Converter &amp; OCR</h2>
                <input
                  type="file"
                  accept=".pdf,.docx,.doc,.txt,.xlsx,.xls,.csv,.pptx,.ppt,.jpg,.jpeg,.png,.webp"
                  onChange={(e) => {
                    const f = e.target.files?.[0] || null;
                    setSingleFile(f);
                    if (f) {
                      const ext = f.name.split(".").pop()?.toLowerCase() || "";
                      const tgts = VALID_CONVERSIONS[ext] || [];
                      setConvTarget(tgts[0] || "");
                      setDesiredFilename(f.name.replace(/\.[^.]+$/, ""));
                    }
                    resetFeedback();
                  }}
                  className="block w-full text-xs text-zinc-400"
                />
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2">
                  <div className="space-y-2">
                    <label className="block text-xs text-zinc-400">Document Conversion Target</label>
                    <select value={convTarget} onChange={(e) => setConvTarget(e.target.value)} className="w-full rounded-xl dark-input px-3 py-2 text-xs">
                      {validTargets.length === 0 ? (
                        <option value="">Select a document first...</option>
                      ) : (
                        validTargets.map((t) => (
                          <option key={t} value={t}>.{t.toUpperCase()}</option>
                        ))
                      )}
                    </select>
                    <button type="button" onClick={handleConvert} disabled={!convTarget} className="px-4 py-2 rounded-full btn-crimson text-xs font-semibold disabled:opacity-40">
                      Convert Document
                    </button>
                  </div>

                  <div className="space-y-2">
                    <label className="block text-xs text-zinc-400">OCR Output (Scanned PDF / Image)</label>
                    <select value={ocrFormat} onChange={(e) => setOcrFormat(e.target.value)} className="w-full rounded-xl dark-input px-3 py-2 text-xs">
                      <option value="searchable_pdf">Searchable PDF (.pdf)</option>
                      <option value="txt">Plain Text (.txt)</option>
                      <option value="docx">Word Document (.docx)</option>
                    </select>
                    <button type="button" onClick={handleOcr} disabled={!singleFile} className="px-4 py-2 rounded-full btn-crimson text-xs font-semibold disabled:opacity-40">
                      Run OCR
                    </button>
                  </div>
                </div>
              </>
            )}

            {/* Password Prompt on HTTP 423 */}
            {needsPassword && (
              <div className="rounded-2xl bg-amber-500/10 border border-amber-500/25 p-4 space-y-2">
                <p className="text-xs font-medium text-amber-300">
                  This PDF is password-protected. Enter the document password and click the action button again.
                </p>
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter PDF password"
                  className="w-full sm:w-72 rounded-xl dark-input px-3 py-2 text-sm"
                />
              </div>
            )}

            {error && <div className="rounded-xl bg-red-500/10 border border-red-500/25 p-3 text-xs text-red-300">{error}</div>}
            {status && <div className="text-xs font-medium text-[#ff9aa8]">{status}</div>}

            {resultMeta?.warnings && resultMeta.warnings.length > 0 && (
              <div className="space-y-2">
                {resultMeta.warnings.map((w, i) => (
                  <div key={i} className="rounded-xl bg-amber-500/10 border border-amber-500/25 p-3 text-xs text-amber-300">
                    {w}
                  </div>
                ))}
              </div>
            )}

            {/* Filename Control & Immediate Download */}
            <div className="pt-4 border-t border-white/10 flex flex-col sm:flex-row gap-3 items-stretch sm:items-end">
              <div className="flex-1">
                <label className="block text-xs font-medium text-zinc-300 mb-1">Output Filename</label>
                <input
                  type="text"
                  value={desiredFilename}
                  onChange={(e) => setDesiredFilename(e.target.value)}
                  className="w-full rounded-xl dark-input px-3 py-2 text-sm"
                />
                {resultMeta && (
                  <p className="text-[11px] text-zinc-400 mt-1">
                    Original: {formatBytes(resultMeta.original_size_bytes)} → Final: {formatBytes(resultMeta.final_size_bytes)} ({resultMeta.output_filename})
                  </p>
                )}
              </div>
              <button
                type="button"
                disabled={!resultBlob || !resultMeta}
                onClick={() => {
                  if (!resultBlob || !resultMeta) return;
                  const ext = resultMeta.output_filename.split(".").pop() || "pdf";
                  downloadBlob(resultBlob, sanitizeOutputFilename(desiredFilename, "FileCraft_Output", ext));
                }}
                className="px-5 py-2.5 rounded-full btn-coral-pill text-xs font-bold flex items-center justify-center gap-2 disabled:opacity-40"
              >
                <Download className="w-4 h-4" /> Download Now
              </button>
            </div>
          </div>

          <AdSlot slotId="document-processing-inline" format="inline" />
        </div>

        <aside className="lg:col-span-3 space-y-4">
          <AdSlot slotId="document-sidebar-1" format="sidebar" />
        </aside>
      </div>
    </div>
  );
}
