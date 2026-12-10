"""
Comprehensive automated QA test suite for FileCraft backend.
Tests image conversion, custom dimensions, KB min/max validation, transparency warnings,
SVG XSS sanitization, invalid uploads, batch ZIP, DOCX/PDF/XLSX/CSV conversions,
leading-zero & long-ID spreadsheet preservation, Tesseract OCR + searchable PDF,
PDF merge/split/rotate/delete/compress, password-protected PDF handling, and temp cleanup.
"""

from __future__ import annotations

import base64
import io
import json
import sys
import unittest
import zipfile
from pathlib import Path

# Ensure backend/ is importable
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from docx import Document
from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook
from PIL import Image, ImageDraw
from pypdf import PdfReader, PdfWriter
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas as rl_canvas

from app.config import settings
from app.main import app
from app.security.validator import sanitize_filename, sanitize_svg


def _decode_meta(resp) -> dict:
    raw = resp.headers.get("X-FileCraft-Meta", "")
    return json.loads(base64.b64decode(raw).decode("utf-8")) if raw else {}


def _make_image_bytes(fmt: str = "JPEG", size=(600, 800), mode="RGB", color=(120, 160, 210)) -> bytes:
    img = Image.new(mode, size, color)
    draw = ImageDraw.Draw(img)
    # Draw high-contrast shapes so compression/OCR/GrabCut have real pixels to work with
    draw.rectangle([150, 120, 450, 680], fill=(40, 60, 90))
    draw.ellipse([220, 180, 380, 340], fill=(230, 195, 165))
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def _make_text_image_bytes(text: str = "FILECRAFT EXAM 2026") -> bytes:
    from PIL import ImageFont
    img = Image.new("RGB", (1000, 220), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 64)
    except Exception:
        font = ImageFont.load_default()
    draw.text((40, 70), text, fill=(0, 0, 0), font=font)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_pdf_bytes(num_pages: int = 4, password: str | None = None, text_prefix: str = "FileCraft Page") -> bytes:
    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=letter)
    for i in range(1, num_pages + 1):
        c.setFont("Helvetica-Bold", 18)
        c.drawString(72, 720, f"{text_prefix} {i}")
        c.setFont("Helvetica", 12)
        c.drawString(72, 690, f"Applicant Record ID: 001234 - Page {i} of {num_pages}")
        c.showPage()
    c.save()
    raw = buf.getvalue()
    if password:
        reader = PdfReader(io.BytesIO(raw))
        writer = PdfWriter()
        for p in reader.pages:
            writer.add_page(p)
        writer.encrypt(password)
        enc_buf = io.BytesIO()
        writer.write(enc_buf)
        return enc_buf.getvalue()
    return raw


def _make_docx_bytes() -> bytes:
    doc = Document()
    doc.add_heading("FileCraft Official Certificate", level=1)
    doc.add_paragraph("Candidate ID: 001234 | Status: Verified")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


class FileCraftTestSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)

    # --- Config & Security Tests ---
    def test_01_config_and_health(self):
        r = self.client.get("/api/v1/health")
        self.assertEqual(r.status_code, 200)
        c = self.client.get("/api/v1/config")
        self.assertEqual(c.status_code, 200)
        body = c.json()
        self.assertEqual(body["app_name"], "FileCraft")
        self.assertIn("max_upload_size_mb", body["limits"])
        self.assertIn("pdf", body["valid_document_conversions"])

    def test_02_filename_sanitization_no_double_extension(self):
        self.assertEqual(sanitize_filename("Passport_Photo.jpg", "fallback", "jpg"), "Passport_Photo.jpg")
        self.assertEqual(sanitize_filename("Passport_Photo.jpg.jpg", "fallback", "jpg"), "Passport_Photo.jpg")
        self.assertEqual(sanitize_filename("../../evil/Passport.png", "fallback", "jpg"), "Passport.jpg")
        used: set[str] = set()
        n1 = sanitize_filename("Photo", "f", "jpg", used)
        n2 = sanitize_filename("Photo", "f", "jpg", used)
        self.assertEqual(n1, "Photo.jpg")
        self.assertEqual(n2, "Photo_1.jpg")

    def test_03_svg_xss_sanitization(self):
        malicious_svg = (
            b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)">'
            b'<script>alert("xss")</script>'
            b'<rect width="100" height="100" onclick="evil()" fill="blue"/>'
            b"</svg>"
        )
        cleaned = sanitize_svg(malicious_svg).decode("utf-8")
        self.assertNotIn("<script", cleaned.lower())
        self.assertNotIn("onload", cleaned.lower())
        self.assertNotIn("onclick", cleaned.lower())
        self.assertIn("rect", cleaned.lower())

    def test_04_invalid_upload_rejected(self):
        fake_jpg = b"THIS IS NOT A REAL JPEG FILE"
        r = self.client.post(
            "/api/v1/images/process",
            files={"file": ("fake.jpg", fake_jpg, "image/jpeg")},
            data={"output_format": "png"},
        )
        self.assertEqual(r.status_code, 400)
        self.assertIn("do not match", r.json()["detail"].lower())

    # --- Section 1: Image Tests ---
    def test_05_image_custom_dimensions_and_kb_range(self):
        jpg_bytes = _make_image_bytes("JPEG", (900, 1200))
        r = self.client.post(
            "/api/v1/images/process",
            files={"file": ("IMG_20261210.jpg", jpg_bytes, "image/jpeg")},
            data={
                "output_format": "jpg",
                "width": "413",
                "height": "531",
                "fit_mode": "crop",
                "min_kb": "5",
                "max_kb": "50",
                "desired_filename": "Passport_Photo.jpg",
            },
        )
        self.assertEqual(r.status_code, 200)
        meta = _decode_meta(r)
        self.assertEqual(meta["output_filename"], "Passport_Photo.jpg")
        self.assertEqual(meta["final_dimensions"], "413x531")
        self.assertLessEqual(meta["final_size_bytes"], 50 * 1024)
        self.assertTrue(meta["meets_size_requirement"])
        im = Image.open(io.BytesIO(r.content))
        self.assertEqual(im.size, (413, 531))

    def test_06_image_format_conversions_and_transparency_warning(self):
        # PNG with alpha -> JPG must warn about transparency loss
        rgba_png = _make_image_bytes("PNG", (300, 300), mode="RGBA", color=(0, 0, 0, 0))
        r = self.client.post(
            "/api/v1/images/process",
            files={"file": ("sig.png", rgba_png, "image/png")},
            data={"output_format": "jpg", "background_color": "#FFFFFF", "desired_filename": "Signature"},
        )
        self.assertEqual(r.status_code, 200)
        meta = _decode_meta(r)
        self.assertEqual(meta["output_filename"], "Signature.jpg")
        self.assertTrue(any("transparency" in w.lower() for w in meta["warnings"]))

        # JPG -> PNG & WEBP -> JPG
        webp_bytes = _make_image_bytes("WEBP", (250, 250))
        r2 = self.client.post(
            "/api/v1/images/process",
            files={"file": ("pic.webp", webp_bytes, "image/webp")},
            data={"output_format": "jpg"},
        )
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(Image.open(io.BytesIO(r2.content)).format, "JPEG")

    def test_07_image_background_replacement_and_batch_zip(self):
        jpg_bytes = _make_image_bytes("JPEG", (240, 320))
        r = self.client.post(
            "/api/v1/images/process",
            files={"file": ("portrait.jpg", jpg_bytes, "image/jpeg")},
            data={"output_format": "jpg", "remove_background": "true", "background_color": "#FFFFFF"},
        )
        self.assertEqual(r.status_code, 200)
        meta = _decode_meta(r)
        self.assertTrue(any("manual" in w.lower() for w in meta["warnings"]))

        # Batch ZIP
        r_batch = self.client.post(
            "/api/v1/images/batch",
            files=[
                ("files", ("a.jpg", jpg_bytes, "image/jpeg")),
                ("files", ("b.jpg", jpg_bytes, "image/jpeg")),
            ],
            data={
                "output_format": "png",
                "width": "200",
                "height": "200",
                "custom_filenames": json.dumps(["Photo_A", "Photo_B"]),
            },
        )
        self.assertEqual(r_batch.status_code, 200)
        with zipfile.ZipFile(io.BytesIO(r_batch.content)) as zf:
            self.assertEqual(sorted(zf.namelist()), ["Photo_A.png", "Photo_B.png"])

    # --- Section 2: Spreadsheet Data Preservation Tests ---
    def test_08_csv_xlsx_roundtrip_preserves_leading_zeros_and_long_ids(self):
        csv_content = (
            "RollNo;LongID;Name;Score;Date;Notes\n"
            "001234;123456789012345678;Asha Rao;98.50;2026-12-10;Café & résumé\n"
            "000042;999988887777666655;;75.25;2026-01-15;\n"
        ).encode("utf-8")

        r = self.client.post(
            "/api/v1/spreadsheets/convert",
            files={"file": ("applicants.csv", csv_content, "text/csv")},
            data={
                "target_format": "xlsx",
                "delimiter": ";",
                "encoding": "utf-8",
                "desired_filename": "Applicants_Clean.xlsx",
            },
        )
        self.assertEqual(r.status_code, 200)
        wb = load_workbook(io.BytesIO(r.content))
        ws = wb.active
        self.assertEqual(ws["A2"].value, "001234")  # Leading zeros preserved!
        self.assertEqual(ws["A3"].value, "000042")
        self.assertEqual(ws["B2"].value, "123456789012345678")  # 18-digit ID preserved!
        self.assertIsNone(ws["C3"].value)  # Empty cell preserved!
        self.assertEqual(ws["F2"].value, "Café & résumé")  # UTF-8 preserved!

        # Convert back XLSX -> CSV
        r2 = self.client.post(
            "/api/v1/spreadsheets/convert",
            files={"file": ("Applicants_Clean.xlsx", r.content, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            data={"target_format": "csv", "delimiter": ",", "encoding": "utf-8"},
        )
        self.assertEqual(r2.status_code, 200)
        out_csv = r2.content.decode("utf-8")
        self.assertIn("001234", out_csv)
        self.assertIn("123456789012345678", out_csv)

    # --- Section 2: Document Conversion Tests ---
    def test_09_docx_to_pdf_and_pdf_to_docx(self):
        docx_bytes = _make_docx_bytes()
        r_pdf = self.client.post(
            "/api/v1/documents/convert",
            files={"file": ("Document1.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
            data={"target_format": "pdf", "desired_filename": "Academic_Certificate.pdf"},
        )
        self.assertEqual(r_pdf.status_code, 200)
        self.assertTrue(r_pdf.content.startswith(b"%PDF-"))
        self.assertEqual(_decode_meta(r_pdf)["output_filename"], "Academic_Certificate.pdf")

        # PDF -> DOCX
        r_docx = self.client.post(
            "/api/v1/documents/convert",
            files={"file": ("Academic_Certificate.pdf", r_pdf.content, "application/pdf")},
            data={"target_format": "docx"},
        )
        self.assertEqual(r_docx.status_code, 200)
        doc = Document(io.BytesIO(r_docx.content))
        full_text = "\n".join(p.text for p in doc.paragraphs)
        self.assertIn("001234", full_text)

    # --- Section 2: PDF Merge, Split, Organize, Compress, Password ---
    def test_10_pdf_merge_split_organize_compress_and_password(self):
        pdf1 = _make_pdf_bytes(2, text_prefix="Cert")
        pdf2 = _make_pdf_bytes(3, text_prefix="Marksheet")

        # Merge with custom order & rotation
        r_merge = self.client.post(
            "/api/v1/pdf/merge",
            files=[
                ("files", ("Cert.pdf", pdf1, "application/pdf")),
                ("files", ("Marksheet.pdf", pdf2, "application/pdf")),
            ],
            data={
                "page_plan": json.dumps([
                    {"file_index": 1, "page_index": 0, "rotation": 90},
                    {"file_index": 0, "page_index": 1, "rotation": 0},
                ]),
                "desired_filename": "Combined_Docs.pdf",
            },
        )
        self.assertEqual(r_merge.status_code, 200)
        merged_reader = PdfReader(io.BytesIO(r_merge.content))
        self.assertEqual(len(merged_reader.pages), 2)
        self.assertEqual(merged_reader.pages[0].rotation, 90)

        # Split ranges into ZIP
        pdf5 = _make_pdf_bytes(5)
        r_split = self.client.post(
            "/api/v1/pdf/split",
            files={"file": ("big.pdf", pdf5, "application/pdf")},
            data={"mode": "ranges", "ranges_expr": "1-2, 4-5"},
        )
        self.assertEqual(r_split.status_code, 200)
        with zipfile.ZipFile(io.BytesIO(r_split.content)) as zf:
            self.assertEqual(len(zf.namelist()), 2)

        # Organize (delete page 1, rotate page 2 by 180)
        r_org = self.client.post(
            "/api/v1/pdf/organize",
            files={"file": ("big.pdf", pdf5, "application/pdf")},
            data={"page_actions": json.dumps([{"page_index": 1, "rotation": 180}, {"page_index": 4, "rotation": 0}])},
        )
        self.assertEqual(r_org.status_code, 200)
        org_reader = PdfReader(io.BytesIO(r_org.content))
        self.assertEqual(len(org_reader.pages), 2)
        self.assertEqual(org_reader.pages[0].rotation, 180)

        # Compress
        r_comp = self.client.post(
            "/api/v1/pdf/compress",
            files={"file": ("big.pdf", pdf5, "application/pdf")},
            data={"level": "medium", "target_kb": "500"},
        )
        self.assertEqual(r_comp.status_code, 200)
        self.assertTrue(r_comp.content.startswith(b"%PDF-"))

        # Password-protected PDF: rejected with 423 without password, succeeds with password
        protected = _make_pdf_bytes(2, password="secret123")
        r_locked = self.client.post(
            "/api/v1/pdf/compress",
            files={"file": ("locked.pdf", protected, "application/pdf")},
            data={"level": "medium"},
        )
        self.assertEqual(r_locked.status_code, 423)

        r_unlocked = self.client.post(
            "/api/v1/pdf/compress",
            files={"file": ("locked.pdf", protected, "application/pdf")},
            data={"level": "medium", "password": "secret123"},
        )
        self.assertEqual(r_unlocked.status_code, 200)

    # --- Section 2: OCR Tests ---
    def test_11_ocr_image_to_txt_and_searchable_pdf(self):
        img_bytes = _make_text_image_bytes("FILECRAFT 2026")
        r_txt = self.client.post(
            "/api/v1/ocr/extract",
            files={"file": ("scan.png", img_bytes, "image/png")},
            data={"output_format": "txt", "desired_filename": "Extracted_Text.txt"},
        )
        self.assertEqual(r_txt.status_code, 200)
        self.assertIn("FILECRAFT", r_txt.content.decode("utf-8").upper())

        r_spdf = self.client.post(
            "/api/v1/ocr/extract",
            files={"file": ("scan.png", img_bytes, "image/png")},
            data={"output_format": "searchable_pdf"},
        )
        self.assertEqual(r_spdf.status_code, 200)
        self.assertTrue(r_spdf.content.startswith(b"%PDF-"))

    def test_13_heic_and_raw_conversion(self):
        # Generate a real HEIF/HEIC image via pillow_heif and convert to JPG
        import pillow_heif
        im = Image.new("RGB", (320, 400), (180, 120, 130))
        heif_buf = io.BytesIO()
        pillow_heif.from_pillow(im).save(heif_buf)
        r_heic = self.client.post(
            "/api/v1/images/process",
            files={"file": ("iphone_photo.heic", heif_buf.getvalue(), "image/heic")},
            data={"output_format": "jpg", "width": "200", "height": "250", "desired_filename": "HEIC_Passport"},
        )
        self.assertEqual(r_heic.status_code, 200)
        self.assertEqual(Image.open(io.BytesIO(r_heic.content)).size, (200, 250))

        # Camera RAW container with embedded JPEG preview -> JPG
        embedded_jpg = _make_image_bytes("JPEG", (300, 300))
        raw_payload = b"II*\x00\x08\x00\x00\x00" + b"\x00" * 128 + embedded_jpg
        r_raw = self.client.post(
            "/api/v1/images/process",
            files={"file": ("IMG_001.raw", raw_payload, "application/octet-stream")},
            data={"output_format": "jpg", "desired_filename": "Camera_RAW_Out"},
        )
        self.assertEqual(r_raw.status_code, 200)
        self.assertEqual(Image.open(io.BytesIO(r_raw.content)).format, "JPEG")

    def test_12_temp_directory_cleaned_up(self):
        if settings.temp_root.exists():
            leftovers = list(settings.temp_root.iterdir())
            self.assertEqual(len(leftovers), 0, f"Found leftover temp directories: {leftovers}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
