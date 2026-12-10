# FileCraft — Official Photo, Signature & Document Preparation Platform

FileCraft is a clean, account-free utility platform built for students, government-exam aspirants, job applicants, and working professionals preparing photographs, signatures, and documents for online application portals.

## Product Structure (Strictly Two Primary Sections)

1. **Photo and Image Tools** — Custom pixel dimensions, aspect-ratio lock/unlock, drag-to-crop with face-positioning guide, KB/MB file-size targeting with honest quality warnings, solid background replacement (OpenCV GrabCut), format conversion (JPG/JPEG/PNG/WEBP/HEIC/SVG-sanitized), before/after comparison, and batch ZIP processing.
2. **Document Conversion and PDF Tools** — Valid-only format conversion (DOCX, DOC, TXT, XLSX, XLS, CSV, PPTX, PPT, PDF), formatting-aware Office-to-PDF via LibreOffice, Tesseract OCR (TXT, DOCX, Searchable PDF with confidence scoring), PDF merge/split/rotate/reorder/delete, Ghostscript PDF compression with honest KB/MB target checks, data-preserving Excel/CSV conversion (protects leading zeros like `001234` and 12+ digit IDs), and password-protected PDF handling.

File renaming (with automatic extension safety — never `Passport_Photo.jpg.jpg`) is integrated directly into the final save/download step of both sections.

## Technology Stack

- **Frontend**: Next.js 14 (App Router), React 18, TypeScript, Tailwind CSS, Lucide Icons, plus a standalone browser-only build (`filecraft.html`) using Canvas API, `pdf-lib`, SheetJS, and JSZip for instant local processing.
- **Backend**: Python 3.11, FastAPI, Uvicorn, Pillow, `pillow-heif`, OpenCV, `pypdf`, `python-docx`, `openpyxl`, `pytesseract`, `defusedxml`, LibreOffice headless, Tesseract OCR, Ghostscript, `qpdf`, `poppler-utils`.
- **Deployment**: Docker & Docker Compose (separated from application code).

## Local Setup & Development

### 1. Backend (FastAPI)

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example ../.env
uvicorn app.main:app --reload --port 8000
```

### 2. Run Automated Backend QA Suite

```bash
cd backend
python3 tests/test_suite.py
```

### 3. Frontend (Next.js)

```bash
cd frontend
npm install
npm run dev
```

### 4. Production Deployment (Docker Compose)

```bash
docker compose up --build -d
```

Place behind an HTTPS reverse proxy (Caddy, Nginx, or Cloudflare) in production.

## Privacy & Security Architecture

- **Browser-first processing**: Photo resizing, cropping, KB compression, format conversion, PDF merge/split/rotate, and CSV/XLSX conversion can execute locally in the user's browser without uploading files.
- **Server-side processing**: Office-to-PDF (LibreOffice), Tesseract OCR, HEIC decoding, OpenCV GrabCut background segmentation, and Ghostscript PDF compression run in isolated per-job temporary directories that are deleted immediately upon request completion (with a TTL sweeper fallback).
- **Hardening**: Magic-byte + extension validation, SVG XSS sanitization (`defusedxml` + strict tag/attribute allowlist), zip-bomb checks on OOXML files, path-traversal-proof filename sanitization, per-IP rate limiting, no file logging, and `Cache-Control: no-store`.

## Known Limitations

- **Complex PDF to DOCX**: Multi-column layouts, embedded tables, or custom proprietary fonts may require minor manual cleanup after conversion.
- **Automated Background Removal**: OpenCV GrabCut works best on portraits with clear subject-background separation; complex or busy backgrounds may need manual touch-up.
- **Target File Sizes**: Neither images nor PDFs can always be compressed to an arbitrary KB target without severe visual degradation; FileCraft reports the true resulting size and warns honestly when a limit cannot be met.
- **Password-Protected PDFs**: FileCraft never bypasses encryption; users must supply the valid password for protected files.
