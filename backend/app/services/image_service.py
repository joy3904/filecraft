"""
FileCraft Image Processing Service.
Supports custom pixel dimensions, aspect-ratio lock/unlock, crop/resize/stretch,
rotation, binary-search KB/MB file-size targeting with honest degradation warnings,
background color replacement (OpenCV GrabCut segmentation), format conversion
(JPG/JPEG/PNG/WEBP/HEIC/HEIF/SVG), and batch ZIP output.
"""

from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass, field
from typing import Literal

import cv2
import numpy as np
from PIL import Image, ImageOps

try:
    import pillow_heif

    pillow_heif.register_heif_opener()
    HEIF_AVAILABLE = True
except ImportError:
    HEIF_AVAILABLE = False

from app.config import settings
from app.security.validator import ValidationError, sanitize_filename, sanitize_svg, validate_upload

SUPPORTED_IMAGE_INPUTS = ("jpg", "jpeg", "png", "webp", "heic", "heif", "raw", "dng", "cr2", "nef", "arw", "svg")
SUPPORTED_IMAGE_OUTPUTS = ("jpg", "jpeg", "png", "webp")

Image.MAX_IMAGE_PIXELS = settings.limits.max_image_pixels


@dataclass
class ImageProcessOptions:
    output_format: str = "jpg"
    width: int | None = None
    height: int | None = None
    fit_mode: Literal["crop", "contain", "stretch", "keep_aspect"] = "crop"
    rotation: int = 0  # 0, 90, 180, 270
    crop_box: tuple[float, float, float, float] | None = None  # normalized (x, y, w, h) in [0, 1]
    min_kb: float | None = None
    max_kb: float | None = None
    target_kb: float | None = None
    quality: int = 88
    background_color: str | None = None  # e.g. "#FFFFFF"
    remove_background: bool = False
    desired_filename: str | None = None


@dataclass
class ImageProcessResult:
    data: bytes
    filename: str
    output_format: str
    original_filename: str
    original_size_bytes: int
    final_size_bytes: int
    original_width: int
    original_height: int
    final_width: int
    final_height: int
    quality_used: int | None = None
    meets_size_requirement: bool = True
    warnings: list[str] = field(default_factory=list)


def _parse_hex_color(hex_color: str) -> tuple[int, int, int]:
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) == 3:
        cleaned = "".join(c * 2 for c in cleaned)
    if len(cleaned) != 6:
        raise ValidationError(f"Invalid hex color: {hex_color}")
    return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))


def _load_image(data: bytes, ext: str) -> tuple[Image.Image, list[str]]:
    warnings: list[str] = []
    if ext == "svg":
        # Validate and sanitize SVG; raster conversion requires a dedicated SVG renderer
        sanitize_svg(data)
        raise ValidationError(
            "SVG input was validated and sanitized, but server-side rasterization of SVG to "
            "JPG/PNG/WEBP is not enabled in this environment. Use the browser Canvas converter for SVG."
        )
    if ext in ("raw", "dng", "cr2", "nef", "arw"):
        # 1) Prefer rawpy (LibRaw) for full 16-bit sensor demosaicing when installed
        try:
            import rawpy
            with rawpy.imread(io.BytesIO(data)) as raw_obj:
                rgb = raw_obj.postprocess(use_camera_wb=True)
            return Image.fromarray(rgb, mode="RGB"), warnings
        except ImportError:
            pass
        except Exception:
            pass
        # 2) Try Pillow directly (works for TIFF-based DNG/RAW previews)
        try:
            img = Image.open(io.BytesIO(data))
            img = ImageOps.exif_transpose(img)
            img.load()
            warnings.append("Decoded RAW container via standard image reader. Install rawpy (LibRaw) for full 16-bit sensor demosaicing.")
            return img, warnings
        except Exception:
            pass
        # 3) Fallback: extract largest embedded JPEG preview from camera RAW container
        soi = data.find(b"\xff\xd8\xff")
        if soi != -1:
            eoi = data.rfind(b"\xff\xd9")
            if eoi > soi + 1024:
                try:
                    img = Image.open(io.BytesIO(data[soi:eoi + 2]))
                    img.load()
                    warnings.append("Extracted embedded preview from camera RAW file. Install rawpy (LibRaw) for full sensor demosaicing.")
                    return img, warnings
                except Exception:
                    pass
        raise ValidationError("Unable to decode this camera RAW file. Install rawpy (LibRaw) on the server for full sensor RAW support.")

    if ext in ("heic", "heif") and not HEIF_AVAILABLE:
        raise ValidationError("HEIC/HEIF decoding library (pillow-heif) is not installed on the server.")
    try:
        img = Image.open(io.BytesIO(data))
        img = ImageOps.exif_transpose(img)
        img.load()
        return img, warnings
    except Exception as exc:
        raise ValidationError(f"Unable to decode image file: {exc}") from exc


def _replace_background_grabcut(img: Image.Image, bg_rgb: tuple[int, int, int]) -> tuple[Image.Image, list[str]]:
    """
    Attempt foreground segmentation with OpenCV GrabCut and composite onto bg_rgb.
    Always appends an honest notice that complex backgrounds may require manual adjustment.
    """
    warnings = [
        "Automated background replacement uses foreground segmentation (GrabCut). "
        "Complex backgrounds, low-contrast hair, or patterned clothing may require manual touch-up."
    ]
    rgb = np.array(img.convert("RGB"))
    h, w = rgb.shape[:2]
    if h < 20 or w < 20:
        return img.convert("RGB"), warnings

    mask = np.zeros((h, w), np.uint8)
    bgd_model = np.zeros((1, 65), np.float64)
    fgd_model = np.zeros((1, 65), np.float64)
    margin_x = max(2, int(w * 0.08))
    margin_y = max(2, int(h * 0.06))
    rect = (margin_x, margin_y, max(1, w - 2 * margin_x), max(1, h - 2 * margin_y))

    try:
        cv2.grabCut(rgb, mask, rect, bgd_model, fgd_model, 3, cv2.GC_INIT_WITH_RECT)
        fg_mask = np.where((mask == 2) | (mask == 0), 0, 1).astype("float32")
        # Soft feathering along edges for cleaner portrait cutout
        fg_mask = cv2.GaussianBlur(fg_mask, (5, 5), 0)[..., None]
        bg_layer = np.full_like(rgb, bg_rgb, dtype=np.uint8)
        composited = (rgb * fg_mask + bg_layer * (1.0 - fg_mask)).astype(np.uint8)
        return Image.fromarray(composited, mode="RGB"), warnings
    except Exception:
        warnings.append("Automatic segmentation could not separate the subject cleanly; original subject kept.")
        return img.convert("RGB"), warnings


def _apply_dimensions(
    img: Image.Image,
    width: int | None,
    height: int | None,
    fit_mode: str,
    bg_rgb: tuple[int, int, int],
) -> Image.Image:
    if not width and not height:
        return img

    orig_w, orig_h = img.size
    if width and not height:
        height = max(1, round(orig_h * (width / orig_w)))
    elif height and not width:
        width = max(1, round(orig_w * (height / orig_h)))

    assert width is not None and height is not None
    if width <= 0 or height <= 0 or width > 10000 or height > 10000:
        raise ValidationError("Image dimensions must be between 1 and 10,000 pixels.")

    if fit_mode == "stretch":
        return img.resize((width, height), Image.Resampling.LANCZOS)
    if fit_mode == "crop":
        return ImageOps.fit(img, (width, height), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
    if fit_mode == "contain":
        contained = ImageOps.contain(img, (width, height), method=Image.Resampling.LANCZOS)
        mode = "RGBA" if contained.mode == "RGBA" else "RGB"
        fill = (*bg_rgb, 255) if mode == "RGBA" else bg_rgb
        canvas = Image.new(mode, (width, height), fill)
        offset = ((width - contained.width) // 2, (height - contained.height) // 2)
        canvas.paste(contained, offset, contained if mode == "RGBA" else None)
        return canvas
    # keep_aspect: fit inside target box without padding
    return ImageOps.contain(img, (width, height), method=Image.Resampling.LANCZOS)


def _encode_image(img: Image.Image, fmt: str, quality: int) -> bytes:
    buf = io.BytesIO()
    fmt_upper = "JPEG" if fmt in ("jpg", "jpeg") else fmt.upper()
    save_kwargs: dict = {}
    if fmt_upper == "JPEG":
        save_kwargs = {"quality": quality, "optimize": True, "progressive": True}
    elif fmt_upper == "WEBP":
        save_kwargs = {"quality": quality, "method": 4}
    elif fmt_upper == "PNG":
        save_kwargs = {"optimize": True, "compress_level": 9}
    img.save(buf, format=fmt_upper, **save_kwargs)
    return buf.getvalue()


def process_image(
    filename: str,
    raw_bytes: bytes,
    options: ImageProcessOptions,
) -> ImageProcessResult:
    ext = validate_upload(filename, raw_bytes, SUPPORTED_IMAGE_INPUTS)
    out_fmt = options.output_format.lower().lstrip(".")
    if out_fmt not in SUPPORTED_IMAGE_OUTPUTS:
        raise ValidationError(
            f"Unsupported output image format '.{out_fmt}'. Choose JPG, JPEG, PNG, or WEBP."
        )

    img, warnings = _load_image(raw_bytes, ext)
    orig_w, orig_h = img.size
    has_alpha = img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info)
    bg_rgb = _parse_hex_color(options.background_color) if options.background_color else (255, 255, 255)

    # 1. Rotation
    if options.rotation % 360 != 0:
        img = img.rotate(-options.rotation, expand=True, resample=Image.Resampling.BICUBIC)

    # 2. Optional custom crop box (normalized 0..1)
    if options.crop_box is not None:
        cx, cy, cw, ch = options.crop_box
        w, h = img.size
        left = max(0, min(w - 1, int(round(cx * w))))
        top = max(0, min(h - 1, int(round(cy * h))))
        right = max(left + 1, min(w, int(round((cx + cw) * w))))
        bottom = max(top + 1, min(h, int(round((cy + ch) * h))))
        img = img.crop((left, top, right, bottom))

    # 3. Background removal / replacement
    if options.remove_background:
        img, bg_warnings = _replace_background_grabcut(img, bg_rgb)
        warnings.extend(bg_warnings)
    elif options.background_color and has_alpha:
        rgba = img.convert("RGBA")
        bg = Image.new("RGBA", rgba.size, (*bg_rgb, 255))
        bg.paste(rgba, mask=rgba.split()[3])
        img = bg.convert("RGB")

    # 4. Dimensions & aspect-ratio handling
    img = _apply_dimensions(img, options.width, options.height, options.fit_mode, bg_rgb)

    # 5. Transparency handling for JPEG output
    if out_fmt in ("jpg", "jpeg"):
        if has_alpha:
            warnings.append(
                "Transparency is not supported in JPEG format and has been flattened onto the selected background color."
            )
            if img.mode != "RGB":
                rgba = img.convert("RGBA")
                bg = Image.new("RGB", rgba.size, bg_rgb)
                bg.paste(rgba, mask=rgba.split()[3])
                img = bg
        elif img.mode != "RGB":
            img = img.convert("RGB")
    elif out_fmt == "png" and has_alpha:
        img = img.convert("RGBA")

    # 6. Encoding & KB file-size targeting (honest validation — never falsely reports compliance)
    max_bytes = int(options.max_kb * 1024) if options.max_kb else None
    min_bytes = int(options.min_kb * 1024) if options.min_kb else None
    target_bytes = int(options.target_kb * 1024) if options.target_kb else max_bytes

    quality_used: int | None = options.quality if out_fmt in ("jpg", "jpeg", "webp") else None
    encoded = _encode_image(img, out_fmt, options.quality)
    meets_req = True

    if target_bytes is not None and out_fmt in ("jpg", "jpeg", "webp"):
        # Binary search highest visual quality that fits <= target_bytes
        low, high = 15, 96
        best_bytes: bytes | None = None
        best_q: int | None = None
        while low <= high:
            mid = (low + high) // 2
            candidate = _encode_image(img, out_fmt, mid)
            if len(candidate) <= target_bytes:
                best_bytes = candidate
                best_q = mid
                low = mid + 1
            else:
                high = mid - 1

        if best_bytes is not None and best_q is not None:
            encoded = best_bytes
            quality_used = best_q
            if best_q < 45:
                warnings.append(
                    f"Reached target size using lower visual quality (quality={best_q}). "
                    "Consider reducing dimensions slightly if text or facial details look soft."
                )
        else:
            # Even at quality=15 it exceeds target_bytes — be transparent!
            encoded = _encode_image(img, out_fmt, 15)
            quality_used = 15
            meets_req = False
            warnings.append(
                f"Could not compress below {target_bytes / 1024:.1f} KB without severe degradation "
                f"(smallest achievable at current dimensions is {len(encoded) / 1024:.1f} KB). "
                "Try reducing pixel dimensions or switching to JPG/WEBP."
            )
    elif target_bytes is not None and out_fmt == "png" and len(encoded) > target_bytes:
        meets_req = False
        warnings.append(
            f"PNG is lossless and produced {len(encoded) / 1024:.1f} KB, which exceeds your "
            f"{target_bytes / 1024:.1f} KB limit. Convert to JPG or WEBP or reduce dimensions to meet the limit."
        )

    # Validate min_kb and max_kb honestly
    if max_bytes is not None and len(encoded) > max_bytes:
        meets_req = False
        warnings.append(
            f"Final size ({len(encoded) / 1024:.1f} KB) exceeds your maximum limit ({options.max_kb:.1f} KB)."
        )
    if min_bytes is not None and len(encoded) < min_bytes:
        # If lossy format and quality < 98, try bumping quality up to reach min_kb naturally
        if out_fmt in ("jpg", "jpeg", "webp"):
            for q in (92, 96, 98, 100):
                bumped = _encode_image(img, out_fmt, q)
                if len(bumped) >= min_bytes and (max_bytes is None or len(bumped) <= max_bytes):
                    encoded = bumped
                    quality_used = q
                    break
        if len(encoded) < min_bytes:
            meets_req = False
            warnings.append(
                f"Final size ({len(encoded) / 1024:.1f} KB) is below your minimum requirement "
                f"({options.min_kb:.1f} KB). Try increasing dimensions or choosing higher quality."
            )

    out_name = sanitize_filename(options.desired_filename, filename.rsplit(".", 1)[0], out_fmt)
    return ImageProcessResult(
        data=encoded,
        filename=out_name,
        output_format=out_fmt.upper(),
        original_filename=filename,
        original_size_bytes=len(raw_bytes),
        final_size_bytes=len(encoded),
        original_width=orig_w,
        original_height=orig_h,
        final_width=img.width,
        final_height=img.height,
        quality_used=quality_used,
        meets_size_requirement=meets_req,
        warnings=warnings,
    )


def batch_process_images(
    files: list[tuple[str, bytes, str | None]],
    base_options: ImageProcessOptions,
) -> tuple[bytes, list[dict]]:
    """Process multiple images with shared settings and individual filenames; package into ZIP."""
    if len(files) > settings.limits.max_batch_files:
        raise ValidationError(
            f"Batch exceeds the limit of {settings.limits.max_batch_files} files."
        )

    used_names: set[str] = set()
    summaries: list[dict] = []
    zip_buf = io.BytesIO()

    with zipfile.ZipFile(zip_buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for orig_name, raw_bytes, custom_name in files:
            opts = ImageProcessOptions(
                output_format=base_options.output_format,
                width=base_options.width,
                height=base_options.height,
                fit_mode=base_options.fit_mode,
                rotation=base_options.rotation,
                min_kb=base_options.min_kb,
                max_kb=base_options.max_kb,
                target_kb=base_options.target_kb,
                quality=base_options.quality,
                background_color=base_options.background_color,
                remove_background=base_options.remove_background,
                desired_filename=custom_name or orig_name,
            )
            res = process_image(orig_name, raw_bytes, opts)
            safe_name = sanitize_filename(res.filename, orig_name.rsplit(".", 1)[0], base_options.output_format, used_names)
            zf.writestr(safe_name, res.data)
            summaries.append(
                {
                    "original_filename": orig_name,
                    "output_filename": safe_name,
                    "original_size_bytes": res.original_size_bytes,
                    "final_size_bytes": res.final_size_bytes,
                    "final_dimensions": f"{res.final_width}x{res.final_height}",
                    "meets_size_requirement": res.meets_size_requirement,
                    "warnings": res.warnings,
                }
            )

    return zip_buf.getvalue(), summaries
