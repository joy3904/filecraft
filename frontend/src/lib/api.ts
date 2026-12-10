/**
 * FileCraft Typed API Client for FastAPI Backend.
 * Handles honest stage-based callbacks, metadata header decoding, and AbortController cancellation.
 */

export interface FileCraftMeta {
  original_filename?: string;
  output_filename: string;
  output_format?: string;
  original_size_bytes: number;
  final_size_bytes: number;
  original_dimensions?: string;
  final_dimensions?: string;
  page_count?: number;
  average_confidence?: number;
  extracted_preview?: string;
  meets_size_requirement?: boolean;
  warnings?: string[];
}

export interface ApiFileResult {
  blob: Blob;
  meta: FileCraftMeta;
}

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

function decodeMetaHeader(headerVal: string | null): FileCraftMeta {
  if (!headerVal) {
    return { output_filename: "FileCraft_Output", original_size_bytes: 0, final_size_bytes: 0 };
  }
  const jsonStr = atob(headerVal);
  return JSON.parse(jsonStr) as FileCraftMeta;
}

export async function postFormForFile(
  endpoint: string,
  formData: FormData,
  signal?: AbortSignal
): Promise<ApiFileResult> {
  const res = await fetch(`${API_BASE}${endpoint}`, {
    method: "POST",
    body: formData,
    signal,
  });
  if (!res.ok) {
    let detail = "Processing failed. Please check your file and settings.";
    try {
      const err = await res.json();
      if (err?.detail) detail = err.detail;
    } catch {
      // Fallback to status text
    }
    const error = new Error(detail) as Error & { status?: number };
    error.status = res.status;
    throw error;
  }
  const meta = decodeMetaHeader(res.headers.get("X-FileCraft-Meta"));
  const blob = await res.blob();
  return { blob, meta };
}

export async function fetchPublicConfig() {
  const res = await fetch(`${API_BASE}/api/v1/config`);
  if (!res.ok) throw new Error("Could not load FileCraft limits.");
  return res.json();
}
