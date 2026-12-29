#!/usr/bin/env python3
"""Crop a high-resolution detail region from a source slide/image for spotlight-zoom,
and optionally generate a spotlight-dimmed overview image where everything outside
the target region is darkened so the focal area glows cleanly in PowerPoint.

Uses ffprobe/ffmpeg with zero Python package dependencies.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path


def probe_dimensions(image_path: Path) -> tuple[int, int]:
    proc = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height",
            "-of",
            "json",
            str(image_path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    data = json.loads(proc.stdout)
    stream = data["streams"][0]
    return int(stream["width"]), int(stream["height"])


def parse_quad(raw: str) -> tuple[float, float, float, float]:
    parts = [float(p.strip()) for p in raw.split(",")]
    if len(parts) != 4:
        raise ValueError("Expected 4 comma-separated numbers: x,y,w,h")
    return parts[0], parts[1], parts[2], parts[3]


def _render_spotlight_overview(
    src: Path,
    spotlight_out: Path,
    src_w: int,
    src_h: int,
    x: int,
    y: int,
    w: int,
    h: int,
    dim_alpha: float = 0.52,
    border_color: str | None = None,
    border_px: int = 6,
) -> None:
    """Dim the entire source image except the ROI rectangle (x, y, w, h)."""
    spotlight_out.parent.mkdir(parents=True, exist_ok=True)
    # Build 4 non-overlapping dimmed rectangles around the bright ROI window
    boxes: list[str] = []
    if y > 0:
        boxes.append(f"drawbox=x=0:y=0:w={src_w}:h={y}:color=black@{dim_alpha:.2f}:t=fill")
    bottom_y = y + h
    if bottom_y < src_h:
        boxes.append(f"drawbox=x=0:y={bottom_y}:w={src_w}:h={src_h - bottom_y}:color=black@{dim_alpha:.2f}:t=fill")
    if x > 0:
        boxes.append(f"drawbox=x=0:y={y}:w={x}:h={h}:color=black@{dim_alpha:.2f}:t=fill")
    right_x = x + w
    if right_x < src_w:
        boxes.append(f"drawbox=x={right_x}:y={y}:w={src_w - right_x}:h={h}:color=black@{dim_alpha:.2f}:t=fill")
    if border_color:
        clean_col = border_color.strip()
        if clean_col.startswith("#"):
            clean_col = "0x" + clean_col[1:]
        boxes.append(f"drawbox=x={x}:y={y}:w={w}:h={h}:color={clean_col}:t={border_px}")

    vf = ",".join(boxes) if boxes else "null"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(src),
            "-vf",
            vf,
            "-frames:v",
            "1",
            str(spotlight_out),
        ],
        check=True,
    )


def crop_image(
    src: Path,
    out: Path,
    region: tuple[float, float, float, float] | None = None,
    px: tuple[float, float, float, float] | None = None,
    spotlight_out: Path | None = None,
    dim_alpha: float = 0.52,
    border_color: str | None = None,
) -> dict:
    if (region is None) == (px is None):
        raise ValueError("Provide exactly one of region (normalized) or px (pixels)")

    src_w, src_h = probe_dimensions(src)
    if src_w <= 0 or src_h <= 0:
        raise ValueError(f"Invalid image dimensions for {src}")

    if region is not None:
        rx, ry, rw, rh = region
        x = max(0, min(src_w - 2, int(round(rx * src_w))))
        y = max(0, min(src_h - 2, int(round(ry * src_h))))
        w = max(2, min(src_w - x, int(round(rw * src_w))))
        h = max(2, min(src_h - y, int(round(rh * src_h))))
    else:
        px_x, px_y, px_w, px_h = px  # type: ignore[misc]
        x = max(0, min(src_w - 2, int(round(px_x))))
        y = max(0, min(src_h - 2, int(round(px_y))))
        w = max(2, min(src_w - x, int(round(px_w))))
        h = max(2, min(src_h - y, int(round(px_h))))

    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(src),
            "-vf",
            f"crop={w}:{h}:{x}:{y}",
            "-frames:v",
            "1",
            str(out),
        ],
        check=True,
    )

    result: dict = {
        "sourceImage": str(src),
        "cropImage": str(out),
        "sourceWidth": src_w,
        "sourceHeight": src_h,
        "sourceAspect": round(src_w / src_h, 4),
        "cropWidth": w,
        "cropHeight": h,
        "cropAspect": round(w / h, 4),
        "region": {
            "x": round(x / src_w, 4),
            "y": round(y / src_h, 4),
            "w": round(w / src_w, 4),
            "h": round(h / src_h, 4),
        },
    }

    if spotlight_out is not None:
        _render_spotlight_overview(
            src=src,
            spotlight_out=spotlight_out,
            src_w=src_w,
            src_h=src_h,
            x=x,
            y=y,
            w=w,
            h=h,
            dim_alpha=dim_alpha,
            border_color=border_color,
        )
        result["spotlightImage"] = str(spotlight_out)

    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Crop a detail region from an image and optionally generate a dimmed spotlight overview."
    )
    parser.add_argument("input", help="Path to source image (PNG/JPEG/WebP)")
    parser.add_argument("--out", required=True, help="Output cropped detail image path")
    parser.add_argument("--spotlight-out", help="Optional output path for spotlight-dimmed overview image")
    parser.add_argument("--dim-alpha", type=float, default=0.52, help="Darkening opacity outside ROI (default: 0.52)")
    parser.add_argument("--border-color", help="Optional hex accent border drawn around ROI in spotlight image (e.g. #D46233)")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--region", help="Normalized x,y,w,h in 0..1 (e.g. 0.56,0.66,0.42,0.30)")
    group.add_argument("--px", help="Pixel x,y,w,h (e.g. 820,160,640,400)")
    args = parser.parse_args()

    src = Path(args.input)
    if not src.exists():
        raise SystemExit(f"Source image not found: {src}")

    meta = crop_image(
        src=src,
        out=Path(args.out),
        region=parse_quad(args.region) if args.region else None,
        px=parse_quad(args.px) if args.px else None,
        spotlight_out=Path(args.spotlight_out) if args.spotlight_out else None,
        dim_alpha=max(0.0, min(0.9, args.dim_alpha)),
        border_color=args.border_color,
    )
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
