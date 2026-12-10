"use client";

import React, { useRef, useState } from "react";
import { Download, RotateCcw, RotateCw, Sparkles, UploadCloud } from "lucide-react";
import { AdSlot } from "@/components/AdSlot";
import { FileCraftMeta, postFormForFile } from "@/lib/api";
import { sanitizeOutputFilename } from "@/lib/filename";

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

export default function PhotoToolsPage() {
  const [tab, setTab] = useState<"studio" | "batch">("studio");
  const fileRef = useRef<HTMLInputElement>(null);
  const batchRef = useRef<HTMLInputElement>(null);

  // Single photo state
  const [file, setFile] = useState<File | null>(null);
  const [width, setWidth] = useState("413");
  const [height, setHeight] = useState("531");
  const [fitMode, setFitMode] = useState("crop");
  const [outputFormat, setOutputFormat] = useState("jpg");
  const [rotation, setRotation] = useState(0);
  const [minKb, setMinKb] = useState("");
  const [maxKb, setMaxKb] = useState("50");
  const [quality, setQuality] = useState(88);
  const [removeBg, setRemoveBg] = useState(false);
  const [bgColor, setBgColor] = useState("#ffffff");
  const [desiredFilename, setDesiredFilename] = useState("Passport_Photo");

  const [stage, setStage] = useState<string>("");
  const [error, setError] = useState<string>("");
  const [resultBlob, setResultBlob] = useState<Blob | null>(null);
  const [resultUrl, setResultUrl] = useState<string>("");
  const [meta, setMeta] = useState<FileCraftMeta | null>(null);

  // Batch state
  const [batchFiles, setBatchFiles] = useState<File[]>([]);
  const [batchNames, setBatchNames] = useState<string[]>([]);
  const [batchStage, setBatchStage] = useState("");
  const [batchError, setBatchError] = useState("");
  const [batchZip, setBatchZip] = useState<Blob | null>(null);

  const handleSelectFile = (f?: File) => {
    if (!f) return;
    setFile(f);
    setDesiredFilename(f.name.replace(/\.[^.]+$/, ""));
    setError("");
    setResultBlob(null);
    setMeta(null);
  };

  const handleProcessSingle = async () => {
    if (!file) return;
    setError("");
    setStage("Uploading and applying image settings...");
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("output_format", outputFormat);
      if (width) fd.append("width", width);
      if (height) fd.append("height", height);
      fd.append("fit_mode", fitMode);
      fd.append("rotation", String(rotation));
      if (minKb) fd.append("min_kb", minKb);
      if (maxKb) fd.append("max_kb", maxKb);
      fd.append("quality", String(quality));
      fd.append("background_color", bgColor);
      fd.append("remove_background", String(removeBg));
      fd.append("desired_filename", desiredFilename);

      const { blob, meta: resMeta } = await postFormForFile("/api/v1/images/process", fd);
      if (resultUrl) URL.revokeObjectURL(resultUrl);
      setResultBlob(blob);
      setResultUrl(URL.createObjectURL(blob));
      setMeta(resMeta);
      setStage("Your file is ready.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Image processing failed.");
      setStage("");
    }
  };

  const handleBatchProcess = async () => {
    if (!batchFiles.length) return;
    setBatchError("");
    setBatchStage(`Processing ${batchFiles.length} image(s)...`);
    try {
      const fd = new FormData();
      batchFiles.forEach((f) => fd.append("files", f));
      fd.append("output_format", outputFormat);
      if (width) fd.append("width", width);
      if (height) fd.append("height", height);
      if (maxKb) fd.append("max_kb", maxKb);
      fd.append("quality", String(quality));
      fd.append("custom_filenames", JSON.stringify(batchNames));
      fd.append("zip_filename", "FileCraft_Batch_Photos.zip");

      const { blob } = await postFormForFile("/api/v1/images/batch", fd);
      setBatchZip(blob);
      setBatchStage("Batch ZIP is ready for download.");
    } catch (err: unknown) {
      setBatchError(err instanceof Error ? err.message : "Batch processing failed.");
      setBatchStage("");
    }
  };

  const finalNamePreview = sanitizeOutputFilename(
    desiredFilename,
    file?.name.replace(/\.[^.]+$/, "") || "FileCraft_Image",
    outputFormat
  );

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-7">
        <div>
          <h1 className="text-3xl sm:text-4xl font-medium text-white">
            Photo &amp;{" "}
            <span className="font-serif-editorial italic font-normal text-[#ff9aa8] text-[1.12em]">
              Image
            </span>{" "}
            Tools
          </h1>
          <p className="text-sm text-zinc-400 mt-1">
            Prepare passport photos, signatures, HEIC, and camera RAW files with verified KB/MB sizing.
          </p>
        </div>
        <div className="inline-flex rounded-full glass-pill-nav p-1 self-start">
          <button
            type="button"
            onClick={() => setTab("studio")}
            className={`px-4 py-1.5 rounded-full text-xs font-semibold transition ${
              tab === "studio" ? "bg-[#b8232e] text-white shadow" : "text-zinc-400 hover:text-white"
            }`}
          >
            Photo &amp; Signature Studio
          </button>
          <button
            type="button"
            onClick={() => setTab("batch")}
            className={`px-4 py-1.5 rounded-full text-xs font-semibold transition ${
              tab === "batch" ? "bg-[#b8232e] text-white shadow" : "text-zinc-400 hover:text-white"
            }`}
          >
            Batch Processing
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-9 space-y-6">
          {tab === "studio" ? (
            <>
              <div className="rounded-3xl border-2 border-dashed border-white/15 glass-card p-7 text-center">
                <input
                  ref={fileRef}
                  type="file"
                  accept=".jpg,.jpeg,.png,.webp,.heic,.heif,.raw,.dng,.cr2,.nef,.arw,.svg"
                  onChange={(e) => handleSelectFile(e.target.files?.[0])}
                  className="hidden"
                />
                <div className="w-12 h-12 rounded-2xl bg-[#b8232e]/20 border border-[#ff9aa8]/30 text-[#ff9aa8] flex items-center justify-center mx-auto">
                  <UploadCloud className="w-6 h-6" />
                </div>
                <h2 className="mt-4 text-base font-semibold text-white">
                  {file ? file.name : "Upload your photograph or signature"}
                </h2>
                <p className="mt-1 text-xs text-zinc-400">
                  Supported: JPG, JPEG, PNG, WEBP, HEIC/HEIF, RAW (.raw, .dng, .cr2, .nef, .arw), SVG · Max 25 MB
                </p>
                <div className="mt-5">
                  <button
                    type="button"
                    onClick={() => fileRef.current?.click()}
                    className="px-5 py-2.5 rounded-full btn-crimson text-xs font-semibold"
                  >
                    Browse Files
                  </button>
                </div>
              </div>

              {file && (
                <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
                  <div className="xl:col-span-5 space-y-4">
                    <div className="rounded-2xl glass-card p-5 space-y-4">
                      <h3 className="font-semibold text-zinc-100 text-sm">1. Dimensions &amp; Format</h3>
                      <div className="grid grid-cols-2 gap-3">
                        <div>
                          <label className="block text-xs text-zinc-400 mb-1">Width (px)</label>
                          <input type="number" value={width} onChange={(e) => setWidth(e.target.value)} className="w-full rounded-xl dark-input px-3 py-2 text-sm" />
                        </div>
                        <div>
                          <label className="block text-xs text-zinc-400 mb-1">Height (px)</label>
                          <input type="number" value={height} onChange={(e) => setHeight(e.target.value)} className="w-full rounded-xl dark-input px-3 py-2 text-sm" />
                        </div>
                      </div>
                      <div className="grid grid-cols-2 gap-3">
                        <div>
                          <label className="block text-xs text-zinc-400 mb-1">Fit Mode</label>
                          <select value={fitMode} onChange={(e) => setFitMode(e.target.value)} className="w-full rounded-xl dark-input px-2.5 py-2 text-xs">
                            <option value="crop">Crop to Fit</option>
                            <option value="contain">Resize to Fit (Pad)</option>
                            <option value="stretch">Stretch (Explicit)</option>
                          </select>
                        </div>
                        <div>
                          <label className="block text-xs text-zinc-400 mb-1">Output Format</label>
                          <select value={outputFormat} onChange={(e) => setOutputFormat(e.target.value)} className="w-full rounded-xl dark-input px-2.5 py-2 text-xs">
                            <option value="jpg">JPG (.jpg)</option>
                            <option value="jpeg">JPEG (.jpeg)</option>
                            <option value="png">PNG (.png)</option>
                            <option value="webp">WEBP (.webp)</option>
                          </select>
                        </div>
                      </div>
                      <div className="flex gap-2">
                        <button type="button" onClick={() => setRotation((r) => (r + 270) % 360)} className="px-3 py-1.5 rounded-full bg-white/[0.05] border border-white/10 text-xs text-zinc-200 flex items-center gap-1">
                          <RotateCcw className="w-3.5 h-3.5" /> -90°
                        </button>
                        <button type="button" onClick={() => setRotation((r) => (r + 90) % 360)} className="px-3 py-1.5 rounded-full bg-white/[0.05] border border-white/10 text-xs text-zinc-200 flex items-center gap-1">
                          <RotateCw className="w-3.5 h-3.5" /> +90°
                        </button>
                      </div>
                    </div>

                    <div className="rounded-2xl glass-card p-5 space-y-3">
                      <h3 className="font-semibold text-zinc-100 text-sm">2. File Size &amp; Background</h3>
                      <div className="grid grid-cols-3 gap-2">
                        <div>
                          <label className="block text-[11px] text-zinc-400 mb-1">Min KB</label>
                          <input type="number" value={minKb} onChange={(e) => setMinKb(e.target.value)} placeholder="20" className="w-full rounded-xl dark-input px-2.5 py-1.5 text-sm" />
                        </div>
                        <div>
                          <label className="block text-[11px] text-zinc-400 mb-1">Max KB</label>
                          <input type="number" value={maxKb} onChange={(e) => setMaxKb(e.target.value)} placeholder="50" className="w-full rounded-xl dark-input px-2.5 py-1.5 text-sm" />
                        </div>
                        <div>
                          <label className="block text-[11px] text-zinc-400 mb-1">Quality ({quality}%)</label>
                          <input type="range" min={15} max={98} value={quality} onChange={(e) => setQuality(Number(e.target.value))} className="w-full mt-2 accent-[#ff9aa8]" />
                        </div>
                      </div>
                      <div className="flex items-center justify-between pt-2">
                        <label className="text-xs text-zinc-300 flex items-center gap-2">
                          <input type="checkbox" checked={removeBg} onChange={(e) => setRemoveBg(e.target.checked)} className="accent-[#ff9aa8]" />
                          Replace background (GrabCut)
                        </label>
                        <input type="color" value={bgColor} onChange={(e) => setBgColor(e.target.value)} className="w-8 h-8 rounded cursor-pointer border border-white/20 bg-transparent" />
                      </div>
                    </div>

                    <button
                      type="button"
                      onClick={handleProcessSingle}
                      className="w-full py-3 rounded-full btn-crimson font-semibold text-sm flex items-center justify-center gap-2"
                    >
                      <Sparkles className="w-4 h-4" /> Process Image
                    </button>
                  </div>

                  <div className="xl:col-span-7 space-y-4">
                    <div className="rounded-2xl glass-card p-5 space-y-4">
                      <div className="flex items-center justify-between">
                        <h3 className="font-semibold text-zinc-100 text-sm">Output Preview</h3>
                        {stage && <span className="text-xs text-[#ff9aa8]">{stage}</span>}
                      </div>

                      {error && (
                        <div className="rounded-xl bg-red-500/10 border border-red-500/25 p-3 text-xs text-red-300">
                          {error}
                        </div>
                      )}

                      <div className="rounded-2xl checkerboard-dark border border-white/10 min-h-[260px] flex items-center justify-center p-4">
                        {resultUrl ? (
                          <img src={resultUrl} alt="Processed result" className="max-h-80 max-w-full object-contain rounded" />
                        ) : (
                          <p className="text-xs text-zinc-500">Click Process Image to preview your verified output.</p>
                        )}
                      </div>

                      {meta?.warnings && meta.warnings.length > 0 && (
                        <div className="space-y-2">
                          {meta.warnings.map((w, i) => (
                            <div key={i} className="rounded-xl bg-amber-500/10 border border-amber-500/25 p-3 text-xs text-amber-300">
                              {w}
                            </div>
                          ))}
                        </div>
                      )}

                      {meta && (
                        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-xs">
                          <div className="rounded-xl bg-white/[0.03] border border-white/10 p-3">
                            <div className="text-zinc-500">Original</div>
                            <div className="font-semibold text-zinc-100 mt-0.5">{meta.original_dimensions}</div>
                            <div className="text-[11px] text-zinc-500">{formatBytes(meta.original_size_bytes)}</div>
                          </div>
                          <div className="rounded-xl bg-white/[0.03] border border-white/10 p-3">
                            <div className="text-zinc-500">Final</div>
                            <div className="font-semibold text-[#ff9aa8] mt-0.5">{meta.final_dimensions}</div>
                            <div className="text-[11px] text-zinc-400">{formatBytes(meta.final_size_bytes)}</div>
                          </div>
                          <div className="rounded-xl bg-white/[0.03] border border-white/10 p-3">
                            <div className="text-zinc-500">Format</div>
                            <div className="font-semibold text-zinc-100 mt-0.5">{meta.output_format}</div>
                          </div>
                          <div className="rounded-xl bg-white/[0.03] border border-white/10 p-3">
                            <div className="text-zinc-500">Size Check</div>
                            <div className={`font-semibold mt-0.5 ${meta.meets_size_requirement ? "text-emerald-400" : "text-amber-400"}`}>
                              {meta.meets_size_requirement ? "Met" : "Warning"}
                            </div>
                          </div>
                        </div>
                      )}

                      <div className="pt-4 border-t border-white/10 flex flex-col sm:flex-row gap-3 items-stretch sm:items-end">
                        <div className="flex-1">
                          <label className="block text-xs font-medium text-zinc-300 mb-1">Output Filename</label>
                          <input
                            type="text"
                            value={desiredFilename}
                            onChange={(e) => setDesiredFilename(e.target.value)}
                            className="w-full rounded-xl dark-input px-3 py-2 text-sm"
                          />
                          <p className="text-[11px] text-zinc-500 mt-1">
                            Will download as: <strong className="text-zinc-200">{finalNamePreview}</strong>
                          </p>
                        </div>
                        <button
                          type="button"
                          disabled={!resultBlob}
                          onClick={() => resultBlob && downloadBlob(resultBlob, finalNamePreview)}
                          className="px-5 py-2.5 rounded-full btn-coral-pill text-xs font-bold flex items-center justify-center gap-2 disabled:opacity-40"
                        >
                          <Download className="w-4 h-4" /> Download Now
                        </button>
                      </div>
                    </div>

                    <AdSlot slotId="photo-processing-inline" format="inline" />
                  </div>
                </div>
              )}
            </>
          ) : (
            <div className="rounded-3xl glass-card p-6 space-y-5">
              <h2 className="text-lg font-medium text-white">Batch Image Processing</h2>
              <p className="text-xs text-zinc-400">
                Upload up to 15 images (JPG, PNG, WEBP, HEIC, RAW), rename individually, and export as a single ZIP.
              </p>
              <input
                ref={batchRef}
                type="file"
                multiple
                accept=".jpg,.jpeg,.png,.webp,.heic,.heif,.raw,.dng"
                onChange={(e) => {
                  const arr = Array.from(e.target.files || []).slice(0, 15);
                  setBatchFiles(arr);
                  setBatchNames(arr.map((f) => f.name.replace(/\.[^.]+$/, "")));
                  setBatchZip(null);
                }}
                className="hidden"
              />
              <button type="button" onClick={() => batchRef.current?.click()} className="px-4 py-2 rounded-full btn-crimson text-xs font-semibold">
                Select Multiple Images
              </button>

              {batchFiles.length > 0 && (
                <div className="space-y-2.5">
                  {batchFiles.map((f, idx) => (
                    <div key={`${f.name}-${idx}`} className="flex flex-col sm:flex-row sm:items-center gap-3 p-3 rounded-2xl border border-white/10 bg-white/[0.03]">
                      <div className="text-xs text-zinc-300 flex-1 truncate">{f.name} ({formatBytes(f.size)})</div>
                      <input
                        type="text"
                        value={batchNames[idx] || ""}
                        onChange={(e) => {
                          const next = [...batchNames];
                          next[idx] = e.target.value;
                          setBatchNames(next);
                        }}
                        className="rounded-lg dark-input px-2.5 py-1 text-xs sm:w-64"
                      />
                    </div>
                  ))}
                  {batchError && <p className="text-xs text-red-400">{batchError}</p>}
                  {batchStage && <p className="text-xs text-[#ff9aa8]">{batchStage}</p>}
                  <div className="flex gap-2 pt-2">
                    <button type="button" onClick={handleBatchProcess} className="px-5 py-2 rounded-full btn-crimson text-xs font-semibold">
                      Process Batch
                    </button>
                    {batchZip && (
                      <button
                        type="button"
                        onClick={() => downloadBlob(batchZip, "FileCraft_Batch_Photos.zip")}
                        className="px-5 py-2 rounded-full btn-coral-pill text-xs font-bold"
                      >
                        Download ZIP
                      </button>
                    )}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        <aside className="lg:col-span-3 space-y-4">
          <AdSlot slotId="photo-sidebar-1" format="sidebar" />
        </aside>
      </div>
    </div>
  );
}
